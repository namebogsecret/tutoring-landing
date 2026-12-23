# -*- coding: utf-8 -*-
"""S9 19.12: ОГЭ по информатике в браузере 360×800 — хаб /oge-informatics/ и посадочные zadanie-13..16.
Без горизонтального скролла и JS-ошибок, форма видна; на посадочной номер задания по умолчанию = N страницы,
экзамен «ОГЭ информатика»; source доходит до письма; клик «Записаться» шлёт cta-to-tutor-task-oge-informatics-N;
заявка (#zayavka) на хабе предвыбирает «ОГЭ информатика».
Chromium обязателен (venv ~/.venv/playwright); под системным python3 (deploy.sh) — SKIP с кодом 0."""
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise
sys.path.insert(0, P.ROOT)
from task_pages import TASKS, url_of  # noqa: E402

SUBJ = "oge-informatics"
NUMS = [t["n"] for t in TASKS[SUBJ]]


class TestOgeInformatics(unittest.TestCase):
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

    def body(self, pg):
        href = pg.get_attribute("#task-mail", "href")
        return urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]

    def test_hub_mobile(self):
        pg, hits = self.open("/oge-informatics/")
        self.assertTrue(pg.is_visible("#zayavka-form"))
        self.assertEqual(pg.input_value("#zv-exam"), "oge-informatics")
        pg.evaluate("document.getElementById('task-intake').scrollIntoView({behavior: 'instant'})")
        pg.wait_for_timeout(300)
        self.assertTrue(pg.is_visible("#task-intake"))
        self.assertEqual(pg.eval_on_selector_all("#po-zadaniyam ~ ul a.task-tile", "a=>a.length"), 4)
        self.assertEqual([h for h in hits if "/cta-" in h], [])

    def test_every_task_page_mobile_default_task(self):
        for n in NUMS:
            pg, hits = self.open(url_of(SUBJ, n))
            self.assertTrue(pg.is_visible("#task-intake"), n)
            self.assertEqual(pg.input_value("#task-number"), str(n))
            self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию %d ОГЭ по информатике" % n)
            self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), "ОГЭ информатика")
            self.assertIn("Задание: ОГЭ информатика, №%d" % n, self.body(pg))
            self.assertTrue(pg.is_visible("a.cta-task"), n)
            self.assertLessEqual(pg.evaluate("document.querySelector('a.cta-task').getBoundingClientRect().bottom"), 800, n)
            self.assertEqual([h for h in hits if "/cta-" in h], [], n)

    def test_source_reaches_form_and_arrival_note(self):
        pg, _ = self.open(url_of(SUBJ, 16) + "?exam=oge&task=16&source=python")
        self.assertIn("Источник: python", self.body(pg))
        self.assertIn("Задание: ОГЭ информатика, №16", self.body(pg))
        self.assertIn("Вы с разбора задания 16 ОГЭ по информатике", pg.inner_text("#task-arrival"))
        self.assertEqual(pg.get_attribute("#task-arrival-program", "href"), "/oge-informatics/#programma")

    def test_book_click_event(self):
        pg, hits = self.open(url_of(SUBJ, 14))
        pg.click("a.cta-task")
        pg.wait_for_timeout(1500)   # html { scroll-behavior: smooth }
        ev = [h for h in hits if "/cta-" in h]
        self.assertEqual(len(ev), 1, ev)
        self.assertTrue(ev[0].endswith("/cta-to-tutor-task-oge-informatics-14"), ev)
        self.assertTrue(pg.url.endswith("#task-intake"))


if __name__ == "__main__":
    unittest.main()
