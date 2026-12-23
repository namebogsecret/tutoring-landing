# -*- coding: utf-8 -*-
"""Регресс S9 23.12: браузерные тесты не ходят в интернет (tools/hermetic_net.py + tests/conftest.py).

Дефекты, которые ловит:
  1. S.context() пропускал шрифты Google в сеть (route.continue_) — ширина вёрстки зависела от того, успел ли шрифт
     (test_six_choices_no_overflow: 804.8 > 800), а загрузка страниц — от сети (Page.goto Timeout 30000);
  2. контексты, созданные прямо через browser.new_context(), ходили в сеть за всем внешним;
  3. статика stats.* скачивалась заново в каждом процессе — теперь один раз на URL в дисковый кэш.
"""
import functools
import http.server
import os
import socketserver
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import hermetic_net as H  # noqa: E402

try:
    import task_intake_smoke as S  # noqa: E402
except Exception:           # pragma: no cover  (нет playwright)
    S = None

FONT_CSS = "https://fonts.googleapis.com/css2?family=Inter:wght@400;700&display=swap"


class FakeReq:
    def __init__(self, url, method="GET", nav=False):
        self.url, self.method, self._nav = url, method, nav

    def is_navigation_request(self):
        return self._nav


class FakeRoute:
    def __init__(self, *a, **k):
        self.request = FakeReq(*a, **k)
        self.action, self.kw = None, {}

    def fallback(self):
        self.action = "fallback"

    def fulfill(self, **kw):
        self.action, self.kw = "fulfill", kw


def no_network(*a, **k):
    raise AssertionError("тест полез в сеть: %r" % (a[:1],))


class TestHandlerUnit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = mock.patch.dict(os.environ, {"TUTOR_E2E_NET_CACHE": self.tmp.name})
        p.start()
        self.addCleanup(p.stop)
        H.MISSES.clear()

    def run_route(self, *a, **k):
        r = FakeRoute(*a, **k)
        with mock.patch("urllib.request.urlopen", side_effect=no_network):
            H.handler(r)
        return r

    def test_local_goes_through(self):
        for url in ("http://127.0.0.1:8123/ege-physics/", "http://localhost:9/x.js"):
            self.assertEqual(self.run_route(url).action, "fallback", url)

    def test_stats_hit_never_leaves(self):
        r = self.run_route("https://stats.podlevskikh.com/count?p=/cta-exam-hub-ege-physics", nav=False)
        self.assertEqual((r.action, r.kw["status"], r.kw["headers"]["X-Hermetic"]), ("fulfill", 204, "blocked"))

    def test_foreign_navigation_is_stub(self):
        r = self.run_route("https://exam.podlevskikh.com/zadanie/ege-physics/3/?ph=x", nav=True)
        self.assertEqual((r.action, r.kw["headers"]["X-Hermetic"]), ("fulfill", "stub"))
        self.assertIn("text/html", r.kw["content_type"])

    def test_font_from_cache_without_network(self):
        body_p, meta_p = H._paths(FONT_CSS)
        os.makedirs(os.path.dirname(body_p), exist_ok=True)
        open(body_p, "wb").write(b"@font-face{}")
        open(meta_p, "w").write('{"content_type": "text/css"}')
        r = self.run_route(FONT_CSS)
        self.assertEqual((r.kw["body"], r.kw["content_type"], r.kw["headers"]["X-Hermetic"]), (b"@font-face{}", "text/css", "cache"))

    def test_offline_miss_is_empty_and_recorded(self):
        with mock.patch.dict(os.environ, {"TUTOR_E2E_OFFLINE": "1"}):
            r = self.run_route("https://fonts.gstatic.com/s/inter/v1/x.woff2")
        self.assertEqual((r.kw["body"], r.kw["content_type"], r.kw["headers"]["X-Hermetic"]), (b"", "font/woff2", "miss"))
        self.assertEqual(H.MISSES, ["https://fonts.gstatic.com/s/inter/v1/x.woff2"])

    def test_network_once_per_url(self):
        class Resp:
            headers = {"Content-Type": "application/javascript; charset=utf-8"}

            def read(self):
                return b"/*gc*/"

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        url = "https://stats.podlevskikh.com/count.js"
        with mock.patch("urllib.request.urlopen", return_value=Resp()) as m:
            self.assertEqual(H.cached(url), (b"/*gc*/", "application/javascript"))
            self.assertEqual(H.cached(url), (b"/*gc*/", "application/javascript"))
        self.assertEqual(m.call_count, 1)

    def test_fetch_failure_gives_none_not_exception(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("сеть упала")):
            self.assertIsNone(H.cached(FONT_CSS))


@unittest.skipIf(S is None, "playwright не установлен")
class TestHermeticBrowser(unittest.TestCase):
    """Под pytest conftest уже поставил перехват; страница с шрифтами грузится, ни один запрос не уходит в сеть."""

    @classmethod
    def setUpClass(cls):
        H.install()
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
        handler.log_message = lambda *a, **k: None
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.pw = S.sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def external(self, ctx, path="/ege-physics/"):
        seen = []
        pg = ctx.new_page()
        pg.on("response", lambda r: seen.append((r.url, r.headers.get("x-hermetic"))) if "127.0.0.1" not in r.url else None)
        pg.goto(self.base + path, timeout=15000)
        pg.wait_for_load_state("load", timeout=15000)
        return seen

    def assert_no_live(self, seen, only_fonts=False):
        fonts = [u for u, _ in seen if "fonts.g" in u]
        self.assertTrue(fonts, "страница перестала грузить шрифты — тест ничего не проверяет")
        live = [u for u, h in seen if not h and (not only_fonts or "fonts.g" in u)]
        self.assertEqual(live, [], "ответы пришли из сети, а не от hermetic_net")

    def test_plain_context_is_hermetic(self):
        ctx = self.browser.new_context()
        self.addCleanup(ctx.close)
        self.assert_no_live(self.external(ctx))

    def test_browser_new_page_is_hermetic(self):
        pg = self.browser.new_page()
        self.addCleanup(pg.close)
        seen = []
        pg.on("response", lambda r: seen.append((r.url, r.headers.get("x-hermetic"))) if "127.0.0.1" not in r.url else None)
        pg.goto(self.base + "/", timeout=15000)
        self.assert_no_live(seen)

    def test_intake_context_fonts_not_live(self):
        """Дефект 1: S.context делал route.continue_() для шрифтов — мимо перехвата, прямо в интернет."""
        ctx = S.context(self.browser, self.base, [])   # статику stats.* S.context отдаёт сам (из кэша _static)
        self.addCleanup(ctx.close)
        self.assert_no_live(self.external(ctx), only_fonts=True)

    def test_layout_width_stable_between_runs(self):
        """Шрифт всегда один и тот же (кэш или резервный) — ширина хаба не прыгает между прогонами."""
        widths = []
        for _ in range(2):
            ctx = S.context(self.browser, self.base, [])
            pg = ctx.new_page()
            pg.goto(self.base + "/repetitor-po-ekzamenu/", timeout=15000)
            pg.wait_for_load_state("load", timeout=15000)
            pg.evaluate("document.fonts.ready")
            widths.append(pg.evaluate("document.documentElement.scrollWidth"))
            ctx.close()
        self.assertEqual(widths[0], widths[1])
        self.assertLessEqual(widths[0], 360)


class TestGateContract(unittest.TestCase):
    """Дефект 23.12: последовательный сьют 30-48 мин не влезал в бюджет задачи — гейт обязан идти параллельно и герметично."""

    def test_dev_gate_runs_parallel_by_file(self):
        import json
        cmd = json.load(open(os.path.join(ROOT, ".dev-gate.json")))["gates"]["tests"][0]["cmd"]
        self.assertRegex(cmd, r"-n \d+")
        self.assertIn("--dist loadfile", cmd)

    def test_conftest_installs_hermetic_net(self):
        src = open(os.path.join(ROOT, "tests", "conftest.py"), encoding="utf-8").read()
        self.assertIn("hermetic_net.install()", src)


if __name__ == "__main__":
    unittest.main()
