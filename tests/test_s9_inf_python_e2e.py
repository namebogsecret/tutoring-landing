# -*- coding: utf-8 -*-
"""S9 19.12: «Репетитор по информатике (Python)» в браузере 360×800.
Вход на главной виден в первом экране и шлёт cta-inf-python-entry-home; входы на /ege-informatics/ и /hub/ работают;
посадочная /ege-informatics/python/ без горизонтального скролла и JS-ошибок; ?exam=inf&source=python&task=25 даёт
ege-informatics/№25/«Источник: python» и врезку «Вы с python.podlevskikh.com (ЕГЭ информатика)»; отправка формы шлёт
book-task-intake-<канал>-inf-python (внутренний вход) или …-inf-python-from-python (внешняя ссылка).
Наружу ничего не уходит: stats и mailto перехватываются. Chromium обязателен; под системным python3 — SKIP, код 0."""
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

URL = "/ege-informatics/python/"
ENTRY = URL + "?exam=inf"
EXT = ("?exam=inf&source=python&task=25&utm_source=python.podlevskikh.com&utm_medium=ege-stuck&utm_campaign=ege-stuck-25")
SHOTS = os.environ.get("INF_PYTHON_SHOTS", "")   # каталог для скриншотов (ручная проверка глазами)


class TestInfPython(unittest.TestCase):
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

    def events(self, hits, key="/cta-"):
        return [h for h in hits if key in h]

    def test_home_entry_visible_and_click_event(self):
        pg, hits = self.open("/")
        sel = 'a[data-inf-entry="home"]'
        self.assertTrue(pg.is_visible(sel))
        box = pg.eval_on_selector(sel, "e=>{const r=e.getBoundingClientRect();return {t:r.top,b:r.bottom,h:r.height,w:r.width}}")
        self.assertGreaterEqual(box["h"], 44)
        self.assertLessEqual(box["b"], 800, box)   # в первом экране телефона
        self.assertLessEqual(box["w"], 360, box)
        self.assertIn("cta-inf-python-entry", pg.get_attribute(sel, "class"))
        self.assertEqual(self.events(hits), [])
        if SHOTS:
            pg.screenshot(path=os.path.join(SHOTS, "home-360.png"))
        with pg.expect_navigation():
            pg.click(sel)
        ev = self.events(hits)
        self.assertEqual(len(ev), 1, hits)
        self.assertTrue(ev[0].endswith("/cta-inf-python-entry-home"), ev)
        self.assertTrue(pg.url.endswith(ENTRY), pg.url)

    def test_ege_informatics_and_hub_entries(self):
        for path, place, sel in (("/ege-informatics/", "ege-inf", 'a[data-inf-entry="ege-inf"]'),
                                 ("/hub/", "hub", 'a[data-inf-entry="hub"]')):
            pg, hits = self.open(path)
            self.assertTrue(pg.is_visible(sel), path)
            self.assertGreaterEqual(pg.eval_on_selector(sel, "e=>e.getBoundingClientRect().height"), 44, path)
            if path == "/ege-informatics/":
                self.assertLessEqual(pg.eval_on_selector(sel, "e=>e.getBoundingClientRect().bottom"), 800)   # вверху страницы
            if SHOTS:
                pg.screenshot(path=os.path.join(SHOTS, "%s-360.png" % place))
            with pg.expect_navigation():
                pg.click(sel)
            ev = self.events(hits)
            self.assertEqual(len(ev), 1, (path, hits))
            self.assertTrue(ev[0].endswith("/cta-inf-python-entry-" + place), ev)
            self.assertTrue(pg.url.endswith(ENTRY), pg.url)

    def test_landing_mobile_internal_entry(self):
        pg, hits = self.open(ENTRY)
        self.assertEqual(pg.inner_text("h1"), "Репетитор по информатике (Python) для ЕГЭ: задания 2–27")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Ваша задача")
        # выбор номера 2–27 и экзамен «ЕГЭ информатика» без task в ссылке
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), "ЕГЭ информатика")
        self.assertEqual(pg.eval_on_selector_all("#task-number option", "o=>o.map(x=>x.value)"), [""] + [str(i) for i in range(2, 28)])
        self.assertEqual(pg.input_value("#task-number"), "")
        self.assertIsNone(pg.query_selector("#task-arrival"))   # без source врезки нет
        self.assertNotIn("Источник:", self.body(pg))
        self.assertEqual(self.events(hits), [])
        if SHOTS:
            pg.screenshot(path=os.path.join(SHOTS, "landing-360.png"))
        pg.select_option("#task-number", "24")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию 24 ЕГЭ по информатике")
        pg.fill("#task-intake textarea", "условие и мой код")
        self.assertIn("Задание: ЕГЭ информатика, №24", self.body(pg))
        del hits[:]
        pg.click("#task-mail")
        pg.wait_for_timeout(400)
        book = self.events(hits, "/cta-book-")
        self.assertEqual(len(book), 1, hits)
        self.assertTrue(book[0].endswith("/cta-book-task-intake-mail-inf-python"), book)

    def test_copy_event_names_inf_python(self):
        pg, hits = self.open(ENTRY)
        pg.fill("#task-intake textarea", "условие")
        del hits[:]
        pg.click("#task-copy")
        pg.wait_for_timeout(500)
        book = self.events(hits, "/cta-book-")
        self.assertEqual(len(book), 1, hits)
        self.assertTrue(book[0].endswith("/cta-book-task-intake-copy-inf-python"), book)

    def test_external_link_with_task(self):
        pg, hits = self.open(URL + EXT)
        body = self.body(pg)
        self.assertIn("Источник: python", body)
        self.assertIn("Задание: ЕГЭ информатика, №25", body)
        self.assertEqual(pg.input_value("#task-number"), "25")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), "ЕГЭ информатика")
        note = pg.inner_text("#task-arrival")
        self.assertIn("Вы с python.podlevskikh.com (ЕГЭ информатика)", note)
        self.assertEqual(pg.get_attribute("#task-arrival-program", "href"), "/ege-informatics/#programma")
        arr = [h for h in hits if "/cta-path-arrival-python" in h]
        self.assertEqual(len(arr), 1, hits)
        pg.fill("#task-intake textarea", "условие")
        del hits[:]
        pg.click("#task-mail")
        pg.wait_for_timeout(400)
        book = self.events(hits, "/cta-book-")
        self.assertEqual(len(book), 1, hits)
        self.assertTrue(book[0].endswith("/cta-book-task-intake-mail-inf-python-from-python"), book)
        self.assertEqual(len([h for h in hits if "/cta-path-form-python" in h]), 1, hits)

    def test_external_link_without_task_keeps_old_behaviour(self):
        pg, hits = self.open(URL + "?exam=inf&source=python&utm_source=python.podlevskikh.com")
        note = pg.inner_text("#task-arrival")
        self.assertTrue(note.startswith("Вы с python.podlevskikh.com (ЕГЭ информатика)"), note)
        self.assertIn("Источник: python.podlevskikh.com", self.body(pg))   # S9 lead-атрибуция: источник в письме и без task
        self.assertEqual(len([h for h in hits if "/cta-path-arrival-python" in h]), 1, hits)

    def test_old_links_still_work(self):
        pg, _ = self.open("/ege-informatics/?exam=ege&subject=informatics&task=25&source=python")
        self.assertEqual(pg.input_value("#task-number"), "25")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), "ЕГЭ информатика")
        self.assertIn("Источник: python", self.body(pg))
        self.assertIn("Вы с разбора задания 25 ЕГЭ по информатике на python.podlevskikh.com", pg.inner_text("#task-arrival"))
        pg, _ = self.open("/ege-informatics/zadanie-25/?exam=inf&task=25&source=python")
        self.assertEqual(pg.input_value("#task-number"), "25")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), "ЕГЭ информатика")

    def test_garbage_params_safe(self):
        for q in ("?exam=inf&task=abc", "?exam=inf&task=99", "?exam=INF&source=%3Cimg%20src%3Dx%20onerror%3Dwindow.__x%3D1%3E"):
            pg, _ = self.open(URL + q)
            self.assertIsNone(pg.evaluate("window.__x"), q)

    def test_zayavka_exam_inf(self):
        pg, _ = self.open("/ege-informatics/?exam=inf")
        pg.evaluate("document.getElementById('zayavka-form').hidden=false")
        self.assertEqual(pg.input_value("#zv-exam"), "ege-informatics")
        pg, _ = self.open("/ege-physics/?exam=inf")
        pg.evaluate("document.getElementById('zayavka-form').hidden=false")
        self.assertEqual(pg.input_value("#zv-exam"), "ege-informatics")


if __name__ == "__main__":
    unittest.main()
