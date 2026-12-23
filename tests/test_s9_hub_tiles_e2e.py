# -*- coding: utf-8 -*-
"""S9 17.12: плитки заданий на хабах ЕГЭ/ОГЭ в браузере 360×800: плиток столько же, сколько посадочных,
нет горизонтального скролла и JS-ошибок, клик шлёт cta-hub-tile-<экзамен>-<предмет>-<N> и ведёт на посадочную.
Chromium обязателен (venv ~/.venv/playwright); под системным python3 (deploy.sh) — SKIP с кодом 0."""
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise
sys.path.insert(0, P.ROOT)
from task_pages import TASKS, EGE_TASKS, url_of  # noqa: E402

HUBS = {s: [t["n"] for t in v] for s, v in TASKS.items()}
HUBS.update({s: [r["number"] for r in v] for s, v in EGE_TASKS.items()})


class TestHubTiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path):
        hits, errs = [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        P.S.settle(pg)
        self.assertEqual(errs, [], path)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
        return pg, hits

    def test_tiles_count_links_and_no_overflow(self):
        for subj, nums in HUBS.items():
            pg, _ = self.open("/%s/" % subj)
            tiles = pg.query_selector_all("a.task-tile")
            self.assertEqual([t.get_attribute("href") for t in tiles], [url_of(subj, n) for n in nums], subj)
            self.assertEqual([t.get_attribute("data-hub-tile") for t in tiles], ["%s-%d" % (subj, n) for n in nums])
            for t in tiles:
                self.assertGreaterEqual(t.bounding_box()["height"], 44, subj)

    def test_click_sends_event_once_and_navigates(self):
        for subj, nums in HUBS.items():
            n = nums[0]
            pg, hits = self.open("/%s/" % subj)
            pg.eval_on_selector('a.task-tile[data-hub-tile="%s-%d"]' % (subj, n), "e=>e.scrollIntoView({block:'center'})")
            # переход проверяем по commit, не по load: под нагрузкой гейта (LA 20+) load целевой страницы > 30 с (флак 23.12)
            with pg.expect_navigation(wait_until="commit", timeout=60000):
                pg.click('a.task-tile[data-hub-tile="%s-%d"]' % (subj, n))
            self.assertTrue(pg.url.endswith(url_of(subj, n)), pg.url)
            end = time.monotonic() + 8
            while time.monotonic() < end and not [h for h in hits if "/cta-hub-tile-" in h]:
                pg.wait_for_timeout(100)
            ev = [h for h in hits if "/cta-hub-tile-" in h]
            self.assertEqual(len(ev), 1, (subj, hits))
            self.assertIn("cta-hub-tile-%s-%d" % (subj, n), ev[0])


if __name__ == "__main__":
    unittest.main()
