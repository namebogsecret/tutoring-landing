# -*- coding: utf-8 -*-
"""S17 02.01.2027: форма первого экрана на /en/physics-tutor-online/, /russian-tutor-abroad/, /exam-prep-online/.
Блок physics /en ведёт на английскую страницу с темой в utm_campaign; формы там не было, контакты стояли на 3632px."""
import functools
import http.server
import json
import os
import re
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EN, ABROAD, PREP = "/en/physics-tutor-online/", "/russian-tutor-abroad/", "/exam-prep-online/"
PAGES = (EN, ABROAD, PREP)
SIZES = ((360, 800), (1366, 768))
PH = "?utm_source=physics.podlevskikh.com&utm_medium=header&utm_content=en-physics&utm_campaign="
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
PARTS = ("#zq-exam", "#zq-contact", "#zq-consent", "#zq-send", "#zq-next")
# метка ссылки physics -> (экзамен в списке, заголовок, приветствие)
CAMPAIGNS = {
    "physics-en-a-level-physics-projectile-motion":
        ("alevel", "Request: A-Level Physics, projectile motion", "Hello! A-Level Physics, projectile motion."),
    "physics-en-ap-physics-1-elastic-vs-inelastic-collisions":
        ("ap", "Request: AP Physics, collisions", "Hello! AP Physics, collisions."),
    "physics-en-ib-physics": ("ib", "Request: IB Physics", "Hello! IB Physics."),
    "physics-en-igcse-physics": ("igcse", "Request: IGCSE Physics", "Hello! IGCSE Physics."),
    "physics-en-gcse-physics-half-life": ("gcse", "Request: GCSE Physics, half-life", "Hello! GCSE Physics, half-life."),
    "physics-freefall": ("", "Request: physics, free fall", "Hello! Physics, free fall."),
    "physics-topics-waves": ("", "Request: physics, waves", "Hello! Physics, waves."),
    "physics-home": ("", "Request to the tutor", "Hello! I am looking for a physics tutor."),
    "physics-en-call-evil-number": ("", "Request to the tutor", "Hello! I am looking for a physics tutor."),
}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Markup(unittest.TestCase):
    def test_form_static_and_after_h1(self):
        for page in PAGES:
            with self.subTest(page), open(os.path.join(ROOT, page.strip("/"), "index.html"), encoding="utf-8") as f:
                html = f.read()
                self.assertEqual(html.count('id="fs-lead"'), 1)
                self.assertRegex(html, r'</h1>\s*<div class="fs-lead" id="fs-lead"')
                self.assertRegex(re.search(r'<button[^>]*id="zq-send"[^>]*>', html).group(0), r"\sdisabled\b")
                self.assertEqual(html.count("/assets/zayavka.js"), 1)
                self.assertEqual(html.count("/assets/ph-parse.js"), 1)


class MultiForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def open(self, path, size=SIZES[0], js=True):
        ctx = self.br.new_context(viewport={"width": size[0], "height": size[1]}, java_script_enabled=js)
        self.addCleanup(ctx.close)
        pg, leads, errs = ctx.new_page(), [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))

        def route(rt):
            u = urllib.parse.urlsplit(rt.request.url)
            if u.hostname == "127.0.0.1":
                return rt.continue_()
            if u.path == "/lead":
                if rt.request.method == "POST":
                    leads.append(json.loads(rt.request.post_data))
                return rt.fulfill(status=200, content_type="application/json", headers=CORS, body='{"ok":true}')
            return rt.abort()
        ctx.route("**/*", route)
        pg.goto("http://127.0.0.1:%d%s" % (self.srv.server_port, path), wait_until="load")
        if js:
            pg.wait_for_selector("#zq-send:enabled")
            self.addCleanup(lambda: self.assertEqual(errs, [], path))
        return pg, leads

    def first_screen(self, pg, size):
        self.assertEqual(pg.evaluate("scrollY"), 0)
        for s in PARTS:
            self.assertTrue(pg.is_visible(s), s)
            self.assertLessEqual(pg.eval_on_selector(s, "e => e.getBoundingClientRect().bottom"), size[1], s)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), size[0])

    def send(self, pg):
        pg.fill("#zq-contact", "@tester_multi")
        pg.check("#zq-consent")
        pg.click("#zq-send")
        pg.wait_for_selector("#zq-done", state="visible")

    def hello(self, pg):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(pg.get_attribute("#zq-tg", "href")).query)["text"][0]

    def test_en_campaign(self):
        for size in SIZES:
            for camp, (exam, title, hello) in CAMPAIGNS.items():
                with self.subTest(camp=camp, size=size):
                    pg, leads = self.open(EN + PH + camp, size)
                    self.first_screen(pg, size)
                    self.assertEqual((pg.input_value("#zq-exam"), pg.inner_text("#zq-title"), self.hello(pg)), (exam, title, hello))
                    self.assertIsNone(re.search("[а-яё]", pg.inner_text("#fs-lead"), re.I))
                    self.send(pg)
                    self.assertEqual(pg.inner_text("#zq-done"), "Request received. I will message you on Telegram.")
                    want = {"contact": "@tester_multi", "consent": True, "source_site": "tutor/en-physics-tutor-online",
                            "subject": "physics", "utm_source": "physics.podlevskikh.com", "utm_medium": "header",
                            "utm_campaign": camp}
                    self.assertEqual(leads, [dict(want, exam=exam) if exam else want])

    def test_exam_change_wins(self):
        pg, leads = self.open(EN + PH + "physics-en-ap-physics-1-inclined-plane-friction")
        pg.select_option("#zq-exam", "ib")
        self.assertEqual(pg.inner_text("#zq-title"), "Request: IB Physics, inclined plane with friction")
        self.assertEqual(self.hello(pg), "Hello! IB Physics, inclined plane with friction.")
        self.send(pg)
        self.assertEqual(leads[0]["exam"], "ib")

    def test_en_from_russian_page_keeps_params(self):
        """«English version» переносит параметры: русский экзамен подписан латиницей."""
        pg, leads = self.open(EN + "?exam=ege&subject=physics&source=physics")
        self.assertEqual(pg.inner_text("#zq-title"), "Request: EGE physics")
        self.assertEqual(self.hello(pg), "Hello! EGE physics.")
        self.send(pg)
        self.assertEqual((leads[0]["exam"], leads[0]["subject"]), ("ege", "physics"))

    def test_russian_pages(self):
        for page in (ABROAD, PREP):
            for size in SIZES:
                for q, exam, title, body in (
                        ("", "", "Заявка репетитору", (None, None)),
                        ("?exam=ib&utm_source=vuzy", "ib", "Заявка: подготовка к IB", ("ib", None)),
                        ("?exam=ege&subject=math&source=calc", "ege-math", "Заявка: ЕГЭ математика (профиль)", ("ege", "math")),
                        ("?utm_source=answers&utm_campaign=x", "", "Заявка репетитору", (None, None))):
                    with self.subTest(page=page, q=q, size=size):
                        pg, leads = self.open(page + q, size)
                        self.first_screen(pg, size)
                        self.assertEqual((pg.input_value("#zq-exam"), pg.inner_text("#zq-title")), (exam, title))
                        self.send(pg)
                        self.assertEqual(pg.inner_text("#zq-done"), "Заявка принята. Я напишу вам в Telegram.")
                        self.assertEqual(len(leads), 1)
                        self.assertEqual(leads[0]["source_site"], "tutor/" + page.strip("/"))
                        self.assertEqual((leads[0].get("exam"), leads[0].get("subject")), body)

    def test_manual_choice_and_hello(self):
        pg, leads = self.open(ABROAD)
        self.assertEqual(self.hello(pg), "Здравствуйте! Ищу репетитора.")
        pg.select_option("#zq-exam", "alevel")
        self.assertEqual(self.hello(pg), "Здравствуйте! Подготовка к A-Level.")
        self.send(pg)
        self.assertEqual(leads[0]["exam"], "alevel")

    def test_without_js(self):
        for page in PAGES:
            pg, _ = self.open(page, js=False)
            self.assertTrue(pg.is_visible("#zq-tg") and pg.is_visible("#zq-wa"), page)
            self.assertTrue(pg.is_disabled("#zq-send"), page)

    def test_form_does_not_jump(self):
        look = "e => Math.round(e.getBoundingClientRect().bottom + scrollY)"
        for page in PAGES:
            a, b = (self.open(page, js=js)[0].eval_on_selector("#fs-lead", look) for js in (False, True))
            self.assertAlmostEqual(a, b, delta=2, msg=page)


if __name__ == "__main__":
    unittest.main()
