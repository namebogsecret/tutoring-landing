# -*- coding: utf-8 -*-
"""S9: предзаполнение формы #task-intake по параметрам ссылки (exam, subject, task, utm_source, utm_content).
Разметка страниц без параметров не меняется (поля и заголовок строит assets/ai-task-paste.js только при корректном task).
Chromium обязателен: нет playwright или браузера = тест падает, а не пропускается (запуск: ~/.venv/playwright/bin/python -m pytest)."""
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
    # deploy.sh гонит каждый tests/test_*.py системным python3 без playwright: там честный SKIP;
    # под pytest (venv с playwright) отсутствие playwright = красный тест, не пропуск
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

PAGES = ("exam-prep-online", "ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math")
JS = open(os.path.join(ROOT, "assets", "ai-task-paste.js"), encoding="utf-8").read()


class TestMarkup(unittest.TestCase):
    def test_pages_keep_static_form_and_title(self):
        for slug in PAGES:
            html = open(os.path.join(ROOT, slug, "index.html"), encoding="utf-8").read()
            self.assertEqual(html.count('id="task-intake"'), 1, slug)
            self.assertIn("<h3>Ваша задача</h3>", html, slug)
            self.assertIn("/assets/ai-task-paste.js", html, slug)
            self.assertNotIn("Репетитор по заданию", html, slug)

    def test_script_builds_from_params_safely(self):
        self.assertNotIn("innerHTML", JS)
        self.assertNotIn("outerHTML", JS)
        self.assertNotIn("insertAdjacentHTML", JS)
        self.assertIn("Репетитор по заданию", JS)
        self.assertIn("Источник: ", JS)


class TestPrefill(unittest.TestCase):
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

    def open(self, path):
        hits = []
        ctx = S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        S.settle(pg)
        self.assertEqual(errs, [], path)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
        return pg

    def body(self, pg):
        href = pg.get_attribute("#task-mail", "href")
        return urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]

    def check(self, path, title, exam, num, source):
        pg = self.open(path)
        self.assertEqual(pg.inner_text("#task-intake h3"), title)
        self.assertEqual(pg.input_value("#task-number"), str(num))
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), exam)
        body = self.body(pg)
        self.assertIn("Источник: " + source, body)
        self.assertIn(exam + ", №%d" % num, body)
        return pg

    def test_a_ege_physics_from_physics(self):
        self.check("/ege-physics/?exam=ege&subject=physics&task=24&utm_source=physics.podlevskikh.com",
                   "Репетитор по заданию 24 ЕГЭ по физике", "ЕГЭ физика", 24, "physics")

    def test_b_oge_math_from_calc(self):
        self.check("/oge-math/?exam=oge&subject=math&task=15&utm_source=calc",
                   "Репетитор по заданию 15 ОГЭ по математике", "ОГЭ математика", 15, "calc")

    def test_c_exam_prep_informatics(self):
        pg = self.check("/exam-prep-online/?exam=ege&subject=informatics&task=7&utm_source=exam",
                        "Репетитор по заданию 7 ЕГЭ по информатике", "ЕГЭ информатика", 7, "exam")
        pg.fill("#task-intake textarea", "условие")
        self.assertTrue(self.body(pg).startswith("условие\n\n"))

    def test_d_exam_prep_russian_from_exam(self):
        """S9 22.12: ссылка из справочника «задание N» ЕГЭ по русскому (subject=russian) раньше теряла предмет."""
        pg = self.check("/exam-prep-online/?exam=ege&subject=russian&task=8&source=exam",
                        "Репетитор по заданию 8 ЕГЭ по русскому языку", "ЕГЭ русский язык", 8, "exam")
        pg.fill("#task-intake textarea", "условие")
        self.assertTrue(self.body(pg).startswith("условие\n\n"))

    def test_e_four_exams_from_ph_label(self):
        """S9 23.12: метка ph по каждому из 4 экзаменов (ЕГЭ информатика, ОГЭ математика, ОГЭ физика, ОГЭ русский)
        подставляет экзамен и номер в форму заявки и в письмо (источник сохраняется)."""
        cases = [
            ("exam=ege&subject=informatics&task=12&source=python", "Репетитор по заданию 12 ЕГЭ по информатике", "ЕГЭ информатика", 12, "python"),
            ("exam=oge&subject=math&task=21&source=calc", "Репетитор по заданию 21 ОГЭ по математике", "ОГЭ математика", 21, "calc"),
            ("exam=oge&subject=physics&task=9&source=physics", "Репетитор по заданию 9 ОГЭ по физике", "ОГЭ физика", 9, "physics"),
            ("exam=oge&subject=russian&task=13&source=exam", "Репетитор по заданию 13 ОГЭ по русскому языку", "ОГЭ русский язык", 13, "exam"),
        ]
        for q, title, exam, num, source in cases:
            with self.subTest(q=q):
                self.check("/exam-prep-online/?" + q, title, exam, num, source)

    def test_utm_content_zadanie(self):
        self.check("/ege-physics/?utm_content=zadanie-9&utm_source=physics", "Репетитор по заданию 9 ЕГЭ по физике",
                   "ЕГЭ физика", 9, "physics")
        self.check("/oge-physics/?utm_content=oge-zadanie-3&utm_source=calculators.podlevskikh.com",
                   "Репетитор по заданию 3 ОГЭ по физике", "ОГЭ физика", 3, "calc")

    def test_page_exam_beats_utm_content(self):
        pg = self.open("/ege-physics/?utm_content=oge-zadanie-3&utm_source=physics")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию 3 ЕГЭ по физике")

    def test_explicit_exam_param_beats_page(self):
        pg = self.open("/oge-physics/?exam=ege&task=4&utm_source=physics")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию 4 ЕГЭ по физике")

    def test_exam_without_subject_is_kept(self):
        pg = self.open("/exam-prep-online/?exam=ege&task=5&utm_source=exam")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Репетитор по заданию 5 ЕГЭ")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.value"), "ege")
        self.assertIn("Задание: ЕГЭ, №5", self.body(pg))
        pg = self.open("/exam-prep-online/?utm_content=oge-zadanie-3")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.value"), "oge")

    def test_source_only_with_valid_task(self):
        pg = self.open("/exam-prep-online/?utm_source=answers")
        self.assertNotIn("Источник", self.body(pg))
        pg = self.open("/exam-prep-online/?lang=en&task=5&utm_source=physics")
        self.assertNotIn("Источник", self.body(pg))
        self.assertEqual(pg.locator("#task-number").count(), 0)

    def test_surrogate_cut_does_not_kill_form(self):
        for q in ("?task=5&utm_source=" + "a" * 39 + "%F0%9F%98%80", "?utm_source=" + "a" * 39 + "%F0%9F%98%80",
                  "?task=5&utm_source=%E2%80%AEabc%E2%80%8F"):
            pg = self.open("/ege-physics/" + q)
            self.assertTrue(pg.get_attribute("#task-mail", "href").startswith("mailto:"), q)
            if "task=5" in q:
                self.assertNotIn("\u202e", self.body(pg).lower())
                self.assertIn("Источник: ", self.body(pg))

    def test_unknown_source_trimmed(self):
        pg = self.open("/ege-math/?task=5&utm_source=" + "x" * 80)
        self.assertIn("Источник: " + "x" * 40 + "\n", self.body(pg) + "\n")
        self.assertNotIn("x" * 41, self.body(pg))

    def test_d_no_params_and_garbage(self):
        for q in ("", "?task=abc", "?task=<script>alert(1)</script>", "?task=0", "?task=41", "?task=1.5",
                  "?task=-3&exam=<img src=x onerror=alert(1)>&subject=%00", "?exam=zzz&subject=qqq"):
            pg = self.open("/ege-physics/" + q)
            self.assertEqual(pg.inner_text("#task-intake h3"), "Ваша задача", q)
            self.assertEqual(pg.locator("#task-number").count(), 0, q)
            self.assertEqual(pg.locator("#task-exam").count(), 0, q)
            self.assertNotIn("Задание", self.body(pg), q)
            self.assertNotIn("Источник", self.body(pg), q)
        pg = self.open("/exam-prep-online/?task=abc")
        self.assertEqual(pg.inner_text("#task-intake h3"), "Ваша задача")

    def test_garbage_does_not_inject_markup(self):
        pg = self.open("/ege-physics/?task=7&exam=ege&subject=physics&utm_source=%3Cimg%20src%3Dx%20onerror%3Dwindow.__x%3D1%3E")
        self.assertEqual(pg.evaluate("window.__x"), None)
        self.assertEqual(pg.locator("#task-intake img").count(), 0)
        self.assertIn("Источник: <img src=x onerror=window.__x=1>", self.body(pg))

    def test_source_param_oge_physics(self):
        self.check("/oge-physics/?exam=oge&subject=physics&task=7&source=physics",
                   "Репетитор по заданию 7 ОГЭ по физике", "ОГЭ физика", 7, "physics")

    def test_source_param_oge_math_calc(self):
        self.check("/oge-math/?exam=oge&subject=math&task=15&source=calc",
                   "Репетитор по заданию 15 ОГЭ по математике", "ОГЭ математика", 15, "calc")

    def test_source_param_ege_informatics_exam(self):
        self.check("/ege-informatics/?exam=ege&subject=informatics&task=7&source=exam",
                   "Репетитор по заданию 7 ЕГЭ по информатике", "ЕГЭ информатика", 7, "exam")

    def test_source_beats_utm_source(self):
        pg = self.check("/oge-physics/?exam=oge&subject=physics&task=7&source=calc&utm_source=physics",
                        "Репетитор по заданию 7 ОГЭ по физике", "ОГЭ физика", 7, "calc")
        self.assertNotIn("Источник: physics", self.body(pg))

    def test_garbage_source_does_not_break_or_inject(self):
        pg = self.open("/oge-physics/?exam=oge&subject=physics&task=7&source=%3Cscript%3Ewindow.__y%3D1%3C%2Fscript%3E")
        self.assertEqual(pg.evaluate("window.__y"), None)
        self.assertEqual(pg.locator("#task-intake script").count(), 0)
        self.assertEqual(pg.input_value("#task-number"), "7")
        self.assertIn("Источник: <script>window.__y=1</script>", self.body(pg))
        pg = self.open("/oge-physics/?exam=oge&subject=physics&task=7&source=" + "z" * 500)
        self.assertEqual(pg.input_value("#task-number"), "7")
        self.assertIn("Источник: " + "z" * 40 + "\n", self.body(pg) + "\n")
        self.assertNotIn("z" * 41, self.body(pg))


class TestArrivalNote(TestPrefill):
    """Врезка «вы с разбора задания N»: показ, ссылка на «Программу по неделям», XSS и пустые параметры."""

    def note(self, pg):
        return pg.query_selector("#task-arrival")

    def test_note_on_landing_links_to_own_program(self):
        pg = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        self.assertIn("Вы с разбора задания 24 ЕГЭ по физике на physics.podlevskikh.com", pg.inner_text("#task-arrival"))
        self.assertEqual(pg.get_attribute("#task-arrival a", "href"), "#programma")
        self.assertEqual(pg.inner_text("#task-arrival a"), "Программа подготовки по неделям")

    def test_note_on_hub_links_to_right_landing(self):
        pg = self.open("/exam-prep-online/?exam=oge&subject=math&task=15&source=calc")
        self.assertEqual(pg.get_attribute("#task-arrival a", "href"), "/oge-math/#programma")
        self.assertIn("calc.podlevskikh.com", pg.inner_text("#task-arrival"))

    def test_note_from_python_and_cta_class(self):
        pg = self.open("/ege-informatics/?exam=ege&subject=informatics&task=8&source=python.podlevskikh.com")
        self.assertIn("Вы с разбора задания 8 ЕГЭ по информатике на python.podlevskikh.com", pg.inner_text("#task-arrival"))
        # cta30:tutor считает сессии с кликом по селектору с «cta» (rr-funnel cta_selectors): ссылка обязана нести класс
        self.assertEqual(pg.get_attribute("#task-arrival a", "class"), "cta-arrival")
        self.assertEqual(pg.get_attribute("#task-arrival a", "href"), "#programma")

    def test_note_without_program_for_unknown_pair(self):
        # 19.12: у пары oge-informatics появилась программа (/oge-informatics/#programma), поэтому «пара без программы»
        # теперь — экзамен без предмета: врезка есть, ссылки на программу нет
        pg = self.open("/exam-prep-online/?exam=oge&task=3&source=exam")
        self.assertIsNotNone(self.note(pg))
        self.assertIsNone(pg.query_selector("#task-arrival a"))
        pg = self.open("/exam-prep-online/?exam=oge&subject=informatics&task=3&source=exam")
        self.assertIsNotNone(self.note(pg))
        self.assertEqual(pg.get_attribute("#task-arrival a", "href"), "/oge-informatics/#programma")

    def test_empty_and_partial_params_no_note(self):
        for q in ("", "?exam=&task=&source=", "?task=7", "?source=evil.example", "?exam=ege&source=physicsx",
                  "?task=7&source=evil.example", "?source=evil-physics.example"):
            pg = self.open("/exam-prep-online/" + q)
            self.assertIsNone(self.note(pg), q)

    def test_prefixed_source_labels_map_to_site(self):
        """Метки мест physics-home/physics-hub/calc-postuplenie (реальные ссылки сайтов) = тот же сайт: врезка есть."""
        for src, host in (("physics-home", "physics.podlevskikh.com"), ("physics-hub", "physics.podlevskikh.com"),
                          ("calc-postuplenie", "calc.podlevskikh.com"), ("exam_hub", "exam.podlevskikh.com")):
            pg = self.open("/ege-physics/?utm_source=%s&exam=ege&task=24&source=%s" % (host, src))
            self.assertIn(host, pg.inner_text("#task-arrival"), src)

    def test_note_without_task_from_site_home(self):
        """Ссылка с главной physics (exam=ege&source=physics-home, без task): короткая врезка + Программа, форма без номера."""
        pg = self.open("/ege-physics/?utm_source=physics.podlevskikh.com&exam=ege&source=physics-home")
        t = pg.inner_text("#task-arrival")
        self.assertIn("Вы с physics.podlevskikh.com (ЕГЭ физика)", t)
        self.assertEqual(pg.get_attribute("#task-arrival a", "href"), "#programma")
        self.assertEqual(pg.locator("#task-number").count(), 0)

    def test_xss_payloads_inert(self):
        bad = "%3Cimg%20src%3Dx%20onerror%3Dwindow.__x%3D1%3E"
        for q in ("?exam=" + bad + "&subject=" + bad + "&task=7&source=exam",
                  "?exam=ege&subject=physics&task=" + bad + "&source=physics",
                  "?exam=ege&subject=physics&task=7&source=" + bad,
                  "?exam=%22%3E%3Cscript%3Ewindow.__x%3D1%3C%2Fscript%3E&task=7&source=exam&utm_source=%27%3E%3Csvg%20onload%3Dwindow.__x%3D1%3E"):
            pg = self.open("/exam-prep-online/" + q)
            self.assertIsNone(pg.evaluate("window.__x"), q)
            self.assertEqual(pg.evaluate("document.querySelectorAll('#task-arrival img, #task-arrival svg, #task-arrival script').length"), 0, q)
            for a in pg.query_selector_all("#task-arrival a"):
                self.assertRegex(a.get_attribute("href"), r"^(/(ege|oge)-(physics|math|informatics)/)?#programma$")


if __name__ == "__main__":
    unittest.main()
