# -*- coding: utf-8 -*-
"""S9 16.12: посадочные «Репетитор по заданию N ОГЭ» в браузере 360×800.
Номер задания по умолчанию = N страницы (без task в ссылке), source=physics|exam|calc доходит до тела письма,
явный task в ссылке главнее номера страницы, клик «Записаться» шлёт cta-to-tutor-task-<экзамен>-<N> один раз,
отправка формы — cta-book-task-intake-mail-<экзамен>-zadanie-<N>, без горизонтального скролла и JS-ошибок.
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

PAGES = [(subj, t["n"]) for subj in TASKS for t in TASKS[subj]]
LABEL = {"oge-physics": ("ОГЭ физика", "ОГЭ по физике"), "oge-math": ("ОГЭ математика", "ОГЭ по математике"),
         "oge-informatics": ("ОГЭ информатика", "ОГЭ по информатике")}


class TestTaskLandings(unittest.TestCase):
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
            self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию %d %s" % (n, LABEL[subj][1]))
            self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), LABEL[subj][0])
            self.assertIn("Задание: %s, №%d" % (LABEL[subj][0], n), self.body(pg))
            self.assertNotIn("Источник:", self.body(pg))
            self.assertIsNone(pg.query_selector("#task-arrival"))   # без source врезки нет
            self.assertTrue(pg.is_visible("a.cta-task"), (subj, n))
            # «Записаться» в первом экране телефона 360×800
            self.assertLessEqual(pg.evaluate("document.querySelector('a.cta-task').getBoundingClientRect().bottom"), 800, (subj, n))
            self.assertEqual([h for h in hits if "/cta-" in h], [], (subj, n))   # загрузка событий не шлёт

    def test_body_becomes_visible_on_scroll(self):
        for subj, n in (("oge-physics", 19), ("oge-math", 25)):
            pg, _ = self.open(url_of(subj, n))
            h = pg.evaluate("document.body.scrollHeight")
            for y in list(range(0, h, 500)) + [h]:   # мгновенно: у html scroll-behavior smooth
                pg.evaluate("window.scrollTo({top: %d, behavior: 'instant'})" % y)
                pg.wait_for_timeout(80)
            pg.wait_for_timeout(500)
            self.assertEqual(pg.evaluate("[...document.querySelectorAll('.reveal')].filter(e=>!e.classList.contains('in')).map(e=>e.className)"), [])

    def test_source_reaches_form(self):
        for subj, n in (("oge-physics", 21), ("oge-math", 22)):
            for src in ("physics", "exam", "calc"):
                pg, hits = self.open(url_of(subj, n) + "?exam=oge&task=%d&source=%s&utm_source=x&utm_medium=y" % (n, src))
                body = self.body(pg)
                self.assertIn("Источник: " + src, body)
                self.assertIn("Задание: %s, №%d" % (LABEL[subj][0], n), body)
                note = pg.inner_text("#task-arrival")
                self.assertIn("Вы с разбора задания %d %s" % (n, LABEL[subj][1]), note)
                self.assertEqual(pg.get_attribute("#task-arrival-program", "href"), "/%s/#programma" % subj)

    def test_source_without_task_param_uses_page_number(self):
        pg, _ = self.open(url_of("oge-physics", 20) + "?source=physics")
        self.assertEqual(pg.input_value("#task-number"), "20")
        self.assertIn("Источник: physics", self.body(pg))
        pg, _ = self.open(url_of("oge-math", 23) + "?utm_source=calc.podlevskikh.com")
        self.assertIn("Источник: calc", self.body(pg))

    def test_explicit_task_param_beats_page_number(self):
        pg, _ = self.open(url_of("oge-physics", 21) + "?task=9&source=exam")
        self.assertEqual(pg.input_value("#task-number"), "9")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию 9 ОГЭ по физике")

    def test_garbage_task_falls_back_to_page_number(self):
        for q in ("?task=abc", "?task=0", "?task=99", "?task=%3Cimg%20src%3Dx%20onerror%3Dwindow.__x%3D1%3E", "?task="):
            pg, _ = self.open(url_of("oge-math", 25) + q)
            self.assertEqual(pg.input_value("#task-number"), "25", q)
            self.assertIsNone(pg.evaluate("window.__x"))

    def test_book_click_event(self):
        for subj, n in (("oge-physics", 17), ("oge-math", 24)):
            pg, hits = self.open(url_of(subj, n))
            pg.click("a.cta-task")
            pg.wait_for_timeout(1500)   # html { scroll-behavior: smooth }
            ev = [h for h in hits if "/cta-" in h]
            self.assertEqual(len(ev), 1, ev)
            self.assertTrue(ev[0].endswith("/cta-to-tutor-task-%s-%d" % (subj, n)), ev)
            self.assertTrue(pg.url.endswith("#task-intake"))
            top = pg.evaluate("document.getElementById('task-intake').getBoundingClientRect().top")
            self.assertTrue(0 <= top < 400, top)   # форма в первом экране после перехода

    def test_form_submit_event_names_page(self):
        pg, hits = self.open(url_of("oge-physics", 22) + "?source=physics&task=22")
        pg.fill("#task-intake textarea", "условие задачи")
        del hits[:]
        pg.click("#task-mail")
        pg.wait_for_timeout(400)
        book = [h for h in hits if "/cta-book-" in h]
        self.assertEqual(len(book), 1, hits)
        self.assertTrue(book[0].endswith("/cta-book-task-intake-mail-oge-physics-zadanie-22"), book)


if __name__ == "__main__":
    unittest.main()
