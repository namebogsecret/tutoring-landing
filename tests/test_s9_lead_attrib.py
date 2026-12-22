# -*- coding: utf-8 -*-
"""S9: атрибуция заявки из формы #task-intake: скрытые поля lead_src/lead_exam/lead_task/lead_from, строка «Источник:» в
письме, событие lead-<src>-<exam>[-zN] один раз на загрузку, «первое касание на 30 минут» между страницами tutor.
Ссылки — в реальном формате четырёх сайтов-источников. Chromium обязателен (запуск: ~/.venv/playwright/bin/python -m pytest)."""
import functools
import http.server
import os
import socketserver
import sys
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import task_intake_smoke as S  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

PHYS = "/ege-physics/?exam=ege&subject=physics&task=24&source=physics-common-mistake&utm_source=physics.podlevskikh.com"
EXAM = "/ege-math/?utm_source=exam.podlevskikh.com&utm_medium=header&utm_campaign=exam-home&utm_content=zadanie-15"
CALC = "/oge-math/?utm_source=calculators&utm_medium=netband"
CALC2 = "/oge-math/?utm_source=calc.podlevskikh.com&utm_medium=netband"
PY = "/ege-informatics/?source=python&exam=ege&subject=informatics&task=7"

CASES = [
    (PHYS, "physics", "ege-physics", "24", "physics-common-mistake", "lead-physics-ege-physics-z24",
     "Источник: physics.podlevskikh.com · ЕГЭ физика · задание 24 · physics-common-mistake"),
    (EXAM, "exam", "ege-math", "15", "exam-home", "lead-exam-ege-math-z15",
     "Источник: exam.podlevskikh.com · ЕГЭ математика · задание 15 · exam-home"),
    (CALC, "calc", "oge-math", "", "", "lead-calc-oge-math", "Источник: calc.podlevskikh.com · ОГЭ математика"),
    (CALC2, "calc", "oge-math", "", "", "lead-calc-oge-math", "Источник: calc.podlevskikh.com · ОГЭ математика"),
    (PY, "python", "ege-informatics", "7", "python", "lead-python-ege-informatics-z7",
     "Источник: python.podlevskikh.com · ЕГЭ информатика · задание 7 · python"),
]


class TestLeadAttrib(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
        handler.log_message = lambda *a, **k: None
        socketserver.TCPServer.allow_reuse_address = True
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        for p in S.STATIC:
            S._cache["https://stats.podlevskikh.com" + p] = b""
        cls.pw = S.sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def ctx(self):
        hits = []
        ctx = S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        return ctx, hits

    def open(self, ctx, path):
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        S.settle(pg)
        self.assertEqual(errs, [], path)
        return pg, errs

    def fields(self, pg):
        return {k: pg.input_value('#task-intake input[name="%s"]' % k) for k in ("lead_src", "lead_exam", "lead_task", "lead_from")}

    def body(self, pg):
        href = pg.get_attribute("#task-mail", "href")
        return urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]

    def leads(self, hits):
        return [h.split("/cta-", 1)[1] for h in hits if "/cta-lead-" in h and "/cta-lead-sent-" not in h]   # lead-sent-* — отдельное семейство (test_s9_thanks)

    def send(self, pg):
        pg.fill("#task-intake textarea", "условие задачи")
        pg.click("#task-mail")
        pg.wait_for_timeout(400)

    def wait_lead(self, pg, hits, timeout_ms=3000):
        # маяк асинхронный: под нагрузкой (LA~10) 400 мс не хватало → флак гейта 22.12 (lead приходил позже проверки)
        waited = 0
        while not self.leads(hits) and waited < timeout_ms:
            pg.wait_for_timeout(100)
            waited += 100

    def test_each_source_site(self):
        for path, src, exam, task, frm, event, line in CASES:
            ctx, hits = self.ctx()
            pg, _ = self.open(ctx, path)
            self.assertEqual(self.fields(pg), {"lead_src": src, "lead_exam": exam, "lead_task": task, "lead_from": frm}, path)
            self.send(pg)
            self.wait_lead(pg, hits)
            self.assertEqual(self.leads(hits), [event], path)
            self.assertIn(line, self.body(pg), path)
            ext = pg.evaluate("window.__ext")
            self.assertEqual(len(ext), 1, path)
            self.assertTrue(ext[0]["href"].startswith("mailto:"), path)
            self.send(pg)   # повторный клик: второго lead-события нет
            self.assertEqual(self.leads(hits), [event], path)
            # старые события на месте
            self.assertTrue(any("/cta-book-task-intake-mail-" in h for h in hits), path)

    def test_copy_channel_fires_lead_once(self):
        ctx, hits = self.ctx()
        pg, _ = self.open(ctx, PHYS)
        pg.fill("#task-intake textarea", "условие")
        pg.click("#task-copy")
        pg.wait_for_timeout(500)
        self.wait_lead(pg, hits)
        self.assertEqual(self.leads(hits), ["lead-physics-ege-physics-z24"])
        self.assertTrue(any("/cta-book-task-intake-copy-" in h for h in hits))
        self.assertIn("physics.podlevskikh.com", pg.evaluate("navigator.clipboard.readText()"))
        self.send(pg)
        self.assertEqual(len(self.leads(hits)), 1)

    def test_first_touch_survives_other_tutor_page(self):
        ctx, hits = self.ctx()
        self.open(ctx, PHYS)
        pg, _ = self.open(ctx, "/ege-math/")
        self.assertEqual(self.fields(pg), {"lead_src": "physics", "lead_exam": "ege-physics", "lead_task": "24",
                                           "lead_from": "physics-common-mistake"})
        self.send(pg)
        self.wait_lead(pg, hits)
        self.assertEqual(self.leads(hits), ["lead-physics-ege-physics-z24"])
        self.assertIn("Источник: physics.podlevskikh.com", self.body(pg))

    def test_fresh_params_beat_stored(self):
        ctx, hits = self.ctx()
        self.open(ctx, PHYS)
        pg, _ = self.open(ctx, PY)
        self.assertEqual(self.fields(pg)["lead_src"], "python")
        self.assertEqual(self.fields(pg)["lead_exam"], "ege-informatics")
        self.assertEqual(self.fields(pg)["lead_task"], "7")

    def test_expired_record_means_site(self):
        ctx, hits = self.ctx()
        pg, _ = self.open(ctx, PHYS)
        pg.evaluate("localStorage.setItem('tpPathSrc','physics|'+(Date.now()-31*60*1000)+'|ege-physics|24|x')")
        pg, _ = self.open(ctx, "/ege-math/")
        self.assertEqual(self.fields(pg), {"lead_src": "site", "lead_exam": "ege-math", "lead_task": "", "lead_from": ""})
        self.send(pg)
        self.wait_lead(pg, hits)
        self.assertEqual(self.leads(hits), ["lead-site-ege-math"])
        self.assertNotIn("Источник", self.body(pg))

    def test_no_source_is_site(self):
        ctx, hits = self.ctx()
        pg, _ = self.open(ctx, "/exam-prep-online/")
        self.assertEqual(self.fields(pg), {"lead_src": "site", "lead_exam": "any", "lead_task": "", "lead_from": ""})
        self.send(pg)
        self.wait_lead(pg, hits)
        self.assertEqual(self.leads(hits), ["lead-site-any"])

    def test_garbage_is_cut(self):
        bad = "%3Cscript%3Ewindow.__z%3D1%3C%2Fscript%3E"
        for q in ("?source=" + bad + "&task=999&exam=%3Cimg%3E",
                  "?source=physics&task=999&utm_campaign=" + "a" * 61 + "&utm_content=%3Cb%3E",
                  "?utm_source=physics&utm_campaign=UPPER_case.x&task=-5"):
            ctx, hits = self.ctx()
            pg, errs = self.open(ctx, "/ege-physics/" + q)
            f = self.fields(pg)
            self.assertEqual(f["lead_task"], "", q)
            self.assertIn(f["lead_from"], ("", "physics"), q)   # «physics» — валидная метка source; мусор и >60 символов — пусто
            self.assertIn(f["lead_src"], ("site", "physics"), q)
            self.assertEqual(f["lead_exam"], "ege-physics", q)
            self.assertIsNone(pg.evaluate("window.__z"), q)
            self.send(pg)
            self.wait_lead(pg, hits)
            ev = self.leads(hits)
            self.assertEqual(len(ev), 1, q)
            self.assertRegex(ev[0], r"^lead-[a-z0-9-]+$")
            self.assertEqual(errs, [], q)
        ctx, hits = self.ctx()
        pg, _ = self.open(ctx, "/ege-physics/?source=" + bad + "&task=999")
        self.assertEqual(self.fields(pg)["lead_src"], "site")

    def test_mobile_no_horizontal_scroll(self):
        ctx, _ = self.ctx()
        pg, _ = self.open(ctx, PHYS)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)


if __name__ == "__main__":
    unittest.main()
