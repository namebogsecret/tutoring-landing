# -*- coding: utf-8 -*-
"""/en/praxis/: форма заявки с уже выбранным экзаменом из ?exam=5266|5165 (ссылки praxis.podlevskikh.com)."""
import functools
import json
import os
import re
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class EnPraxis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_port
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def send(self, query):
        sent = []

        def route(r):
            url = r.request.url
            if url.startswith(self.base):
                return r.continue_()
            if url == "https://exam.podlevskikh.com/lead":
                if r.request.method == "POST":
                    sent.append(json.loads(r.request.post_data))
                return r.fulfill(status=200, body='{"ok":true}', content_type="application/json",
                                 headers={"Access-Control-Allow-Origin": "*",
                                          "Access-Control-Allow-Headers": "content-type"})
            return r.abort()

        ctx = self.browser.new_context(viewport={"width": 360, "height": 800})
        try:
            ctx.route("**/*", route)
            pg = ctx.new_page()
            pg.goto(self.base + "/en/praxis/" + query)
            pg.wait_for_selector("#zq-send:not([disabled])")
            h1 = pg.inner_text("h1")
            wide = pg.evaluate("document.documentElement.scrollWidth")
            pg.fill("#zq-contact", "teacher@example.com")
            pg.check("#zq-consent")
            pg.click("#zq-send")
            pg.wait_for_selector("#zq-done:not([hidden])")
            return h1, wide, sent
        finally:
            ctx.close()

    def check(self, query, exam, subject, label):
        h1, wide, sent = self.send(query)
        self.assertIn(label, h1)
        self.assertLessEqual(wide, 360)
        self.assertEqual(len(sent), 1)
        body = sent[0]
        self.assertEqual((body["exam"], body["subject"], body["source_site"]), (exam, subject, "tutor/en-praxis"))
        self.assertIs(body["consent"], True)
        if "utm_source" in query:
            self.assertEqual(body["utm_source"], "praxis")

    def test_exams(self):
        tail = "&ph=tp-praxis-x&utm_source=praxis&utm_medium=site"
        for code, subject, name in (("5266", "physics", "Physics"), ("5165", "math", "Mathematics")):
            with self.subTest(code):
                self.check("?exam=%s&subject=%s%s" % (code, subject, tail), "praxis-" + code, subject,
                           "Praxis %s (%s)" % (name, code))

    def test_default_is_5266(self):
        self.check("", "praxis-5266", "physics", "Praxis Physics (5266)")

    def test_static_page(self):
        with open(os.path.join(ROOT, "en/praxis/index.html"), encoding="utf-8") as f:
            s = f.read()
        self.assertIn('<html lang="en"', s)
        self.assertIn('data-page="en-praxis"', s)
        main = re.sub(r"<[^>]+>", " ", s.split("<main>")[1].split("</main>")[0])
        # S17: «free» допустимо только в утверждённой строке «What happens next» у кнопки формы
        approved = "suggest a time for a free 20-min diagnostic."
        self.assertEqual(main.count(approved), 1)
        main = main.replace(approved, " ")
        self.assertIsNone(re.search(r"\$|\bprices?\b|no obligation|guarantee|\bfree\b", main, re.I))
        with open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8") as f:
            self.assertIn("https://tutor.podlevskikh.com/en/praxis/", f.read())


if __name__ == "__main__":
    unittest.main()
