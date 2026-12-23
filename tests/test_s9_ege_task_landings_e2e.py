# -*- coding: utf-8 -*-
"""S9 17.12: посадочные «Репетитор по заданию N ЕГЭ» (22 страницы) в браузере 360×800: scrollWidth ≤ 360,
0 JS-ошибок, prefill формы по умолчанию (номер страницы) и по ?exam=&task=&source=, клик «Записаться» =
cta-to-tutor-task-<экзамен>-<N>. Chromium обязателен (venv ~/.venv/playwright); под системным python3 — SKIP с кодом 0."""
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
from task_pages import EGE_TASKS, url_of  # noqa: E402

PAGES = [(s, r["number"]) for s in EGE_TASKS for r in EGE_TASKS[s]]
LABEL = {"ege-physics": ("ЕГЭ физика", "ЕГЭ по физике"), "ege-math": ("ЕГЭ математика", "ЕГЭ по математике"),
         "ege-informatics": ("ЕГЭ информатика", "ЕГЭ по информатике")}


class TestEgeTaskLandings(unittest.TestCase):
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

    def test_every_page_mobile_default_task(self):
        for subj, n in PAGES:
            pg, hits = self.open(url_of(subj, n))
            self.assertEqual(pg.input_value("#task-number"), str(n), (subj, n))
            self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию %d %s" % (n, LABEL[subj][1]), (subj, n))
            self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), LABEL[subj][0])
            self.assertIn("Задание: %s, №%d" % (LABEL[subj][0], n), self.body(pg))
            self.assertTrue(pg.is_visible("a.cta-task"), (subj, n))
            self.assertEqual([h for h in hits if "/cta-" in h], [], (subj, n))

    def test_every_page_prefill_from_url(self):
        for subj, n in PAGES:
            other = n + 1 if n < 39 else 1
            pg, _ = self.open(url_of(subj, n) + "?exam=ege&task=%d&source=exam" % other)
            self.assertEqual(pg.input_value("#task-number"), str(other), (subj, n))
            body = self.body(pg)
            self.assertIn("Источник: exam", body)
            self.assertIn("Задание: %s, №%d" % (LABEL[subj][0], other), body)
            self.assertIn("Вы с разбора задания %d %s" % (other, LABEL[subj][1]), pg.inner_text("#task-arrival"))

    def test_garbage_task_falls_back_to_page_number(self):
        for q in ("?task=abc", "?task=0", "?task=99", "?task=%3Cimg%20src%3Dx%20onerror%3Dwindow.__x%3D1%3E"):
            pg, _ = self.open(url_of("ege-math", 18) + q)
            self.assertEqual(pg.input_value("#task-number"), "18", q)
            self.assertIsNone(pg.evaluate("window.__x"))

    def test_body_becomes_visible_on_scroll(self):
        for subj, n in (("ege-physics", 26), ("ege-informatics", 27), ("ege-math", 13)):
            pg, _ = self.open(url_of(subj, n))
            h = pg.evaluate("document.body.scrollHeight")
            for y in list(range(0, h, 500)) + [h]:
                pg.evaluate("window.scrollTo({top: %d, behavior: 'instant'})" % y)
                pg.wait_for_timeout(80)
            # IntersectionObserver под нагрузкой (-n 4, load 18) не успевал за фикс. 500 мс (gate3 23.12) — ждём по условию
            try:
                pg.wait_for_function("[...document.querySelectorAll('.reveal')].every(e=>e.classList.contains('in'))", timeout=8000)
            except Exception:
                pass  # ассерт ниже покажет, какие блоки не раскрылись
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('.reveal')].filter(e=>!e.classList.contains('in')).map(e=>e.className)"), [])

    def test_book_click_event(self):
        for subj, n in (("ege-physics", 21), ("ege-math", 16), ("ege-informatics", 27)):
            pg, hits = self.open(url_of(subj, n))
            pg.click("a.cta-task")
            pg.wait_for_timeout(1200)
            ev = [h for h in hits if "/cta-" in h]
            self.assertEqual(len(ev), 1, (subj, n, ev))
            self.assertTrue(ev[0].endswith("/cta-to-tutor-task-%s-%d" % (subj, n)), ev)
            self.assertTrue(pg.url.endswith("#task-intake"))

    def test_form_submit_event_names_page(self):
        pg, hits = self.open(url_of("ege-informatics", 24) + "?source=exam")
        pg.fill("#task-intake textarea", "условие задачи")
        del hits[:]
        pg.click("#task-mail")
        pg.wait_for_timeout(400)
        book = [h for h in hits if "/cta-book-" in h]
        self.assertEqual(len(book), 1, hits)
        self.assertTrue(book[0].endswith("/cta-book-task-intake-mail-ege-informatics-zadanie-24"), book)


if __name__ == "__main__":
    unittest.main()
