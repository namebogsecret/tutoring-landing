# -*- coding: utf-8 -*-
"""S9 25.12: 7 источников × exam/subject + мусор — разбор, форма, заголовок и тело POST /lead на посадочных и главной."""
import functools
import http.server
import json
import os
import subprocess
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = ("physics", "exam", "python", "calc", "activities", "praxis", "vuzy")
RU_SOURCES = ("physics", "exam", "python", "calc")
PAGES = ("/physics-tutor-online/", "/repetitor-po-ekzamenu/")
# (параметры, значение списка, заголовок, exam, subject)
VARIANTS = (
    ("exam=ege&subject=physics", "ege-physics", "Заявка: ЕГЭ физика", "ege", "physics"),
    ("exam=oge&subject=math", "oge-math", "Заявка: ОГЭ математика", "oge", "math"),
    ("exam=oge&subject=informatics", "oge-informatics", "Заявка: ОГЭ информатика", "oge", "informatics"),
    ("exam=inf", "ege-informatics", "Заявка: ЕГЭ информатика", "ege", "informatics"),
    ("subject=physics", "", "Заявка: репетитор по физике", None, "physics"),
    ("exam=oge", "", "Заявка: подготовка к ОГЭ", "oge", None),
    ("utm_content=ege-physics", "ege-physics", "Заявка: ЕГЭ физика", "ege", "physics"),
    ("", "", "Заявка репетитору", None, None),
    ("exam=%3Cimg%20src%3Dx%3E&subject=__proto__", "", "Заявка репетитору", None, None),
)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Parse(unittest.TestCase):
    def test_all_source_forms(self):
        cases = {v: s for s in SOURCES for v in (s, s + ".podlevskikh.com")}
        js = ("const P=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map("
              "v=>[P.parsePh('source='+v).source,P.parsePh('utm_source='+v).source])))")
        junk = ["activitiesx", "<vuzy>", "__proto__", "constructor", "evil.com"]
        out = json.loads(subprocess.check_output(
            ["node", "-e", js, os.path.join(ROOT, "assets", "ph-parse.js"), json.dumps(list(cases) + junk)]))
        for (value, want), got in zip(list(cases.items()) + [(j, "") for j in junk], out):
            self.assertEqual(got, [want, want], value)


class Form(unittest.TestCase):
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

    def setUp(self):
        self.ctx = self.br.new_context(viewport={"width": 360, "height": 800})
        self.addCleanup(self.ctx.close)
        self.leads = []
        self.pg = self.ctx.new_page()

        def route(rt):
            u = urllib.parse.urlsplit(rt.request.url)
            if u.hostname == "127.0.0.1":
                return rt.continue_()
            if u.hostname == "exam.podlevskikh.com" and u.path == "/lead":
                head = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}
                if rt.request.method == "POST":
                    self.leads.append(json.loads(rt.request.post_data))
                return rt.fulfill(status=200, content_type="application/json", headers=head, body='{"ok":true}')
            return rt.abort()
        self.ctx.route("**/*", route)

    def open(self, path):
        self.pg.goto("http://127.0.0.1:%d%s" % (self.srv.server_port, path), wait_until="load")
        self.pg.evaluate("localStorage.clear()")

    def send(self, button, contact, consent, done):
        # как в test_s9_thanks: плавная прокрутка и .reveal под нагрузкой уводят кнопку из-под клика
        self.pg.add_style_tag(content="html{scroll-behavior:auto!important}"
                                      ".reveal{opacity:1!important;transform:none!important;transition:none!important}")
        self.pg.fill(contact, "@tester_ph")
        self.pg.check(consent)
        self.pg.click(button)
        self.pg.wait_for_selector(done, state="visible")
        return self.leads[-1]

    def check_body(self, body, src, exam, subject, what):
        self.assertEqual(body.get("utm_source"), src + ".podlevskikh.com", what)
        self.assertEqual((body.get("exam"), body.get("subject")), (exam, subject), what)

    def test_landings_table(self):
        for page in PAGES:
            for src in SOURCES:
                for q, value, title, exam, subject in VARIANTS:
                    what = "%s?%s&source=%s" % (page, q, src)
                    with self.subTest(what):
                        self.open(what)
                        self.assertTrue(self.pg.is_visible("#zayavka-form"), what)
                        self.assertEqual(self.pg.inner_text("#zayavka h2"), title)
                        self.assertEqual(self.pg.input_value("#zv-exam"), value)
                        body = self.send("#zv-send", "#zv-email", "#zv-consent", "#zv-done")
                        self.check_body(body, src, exam, subject, what)
                        self.assertEqual(body["source_site"], "tutor/" + page.strip("/"))

    def test_home_table(self):
        for src in SOURCES:
            for q, _value, title, exam, subject in VARIANTS:
                what = "/?%s&source=%s" % (q, src)
                with self.subTest(what):
                    self.open(what)
                    heading = self.pg.locator("#fs-lead .fs-title")
                    # S17: с physics/exam/calc/python форма русская, без экзамена и предмета — общий заголовок;
                    # остальным источникам без экзамена и предмета форма остаётся прежней, без своего заголовка
                    if exam or subject:
                        self.assertEqual(heading.inner_text(), title)
                    elif src in RU_SOURCES:
                        self.assertEqual(heading.inner_text(), "Заявка репетитору по физике и математике")
                    else:
                        self.assertEqual(heading.count(), 0)
                    body = self.send("#zq-send", "#zq-contact", "#zq-consent", "#zq-done")
                    self.check_body(body, src, exam, subject, what)

    def path_lead(self, query, page=PAGES[0]):
        self.open(page)
        self.pg.evaluate("localStorage.setItem('tpPathSrc', 'physics|'+(Date.now()-60000)+'|ege-physics|24|x')")
        self.pg.goto("http://127.0.0.1:%d%s%s" % (self.srv.server_port, page, query), wait_until="load")
        self.pg.evaluate("window.hits=[];window.pdlCta=n=>window.hits.push(n)")
        body = self.send("#zv-send", "#zv-email", "#zv-consent", "#zv-done")
        return body["source_site"], [h for h in self.pg.evaluate("window.hits") if str(h).startswith("lead-")]

    def test_foreign_path_record_ignored(self):
        """F1: запись пути не про этот заход — ни номера задания, ни её источника."""
        page = "tutor/physics-tutor-online"
        for q in ("?source=vuzy&subject=math", "?source=vuzy", "?subject=math", "?exam=oge"):
            self.assertEqual(self.path_lead(q), (page, []), q)
        self.assertEqual(self.path_lead("?source=physics&exam=ege&subject=physics"),
                         (page + "/t24", ["lead-physics-ege-physics-z24"]))
        self.assertEqual(self.path_lead("", "/ege-physics/"), ("tutor/ege-physics/t24", ["lead-physics-ege-physics-z24"]))

    def test_page_exam_not_replaced_by_guess(self):
        """F3: на странице со своим экзаменом utm_content и выведенная пара его не меняют."""
        for path, exam, subject in (
                ("/oge-physics/?subject=physics&source=physics&utm_content=zadanie-5", "oge", "physics"),
                ("/ege-math/?utm_content=ege-physics", "ege", "math"),
                ("/ib-physics-tutor/?utm_content=ege-physics", "ib", "physics")):
            self.open(path)
            body = self.send("#zq-send", "#zq-contact", "#zq-consent", "#zq-done")
            self.assertEqual((body.get("exam"), body.get("subject")), (exam, subject), path)
            if self.pg.locator("#zv-exam").count():
                self.assertEqual(self.pg.input_value("#zv-exam"), "%s-%s" % (exam, subject), path)
        self.open("/ege-math/?exam=oge&subject=physics")
        self.assertEqual(self.pg.input_value("#zv-exam"), "oge-physics")

    def test_empty_option_label(self):
        """F4: подпись пустой опции согласована с заголовком, value пустой."""
        for q, label in (("exam=oge", "ОГЭ — предмет обсудим"), ("subject=physics", "Физика — экзамен обсудим"),
                         ("", "Экзамен не выбран")):
            self.open(PAGES[0] + "?source=vuzy&" + q)
            self.assertEqual(self.pg.eval_on_selector("#zv-exam", "s => [s.value, s.selectedOptions[0].text]"),
                             ["", label], q)

    def test_ege_table_row_one_line(self):
        self.open("/exam-prep-online/")
        link = 'td a[href="/ege-physics/"]'
        self.assertEqual(self.pg.eval_on_selector(link, "a => a.getClientRects().length"), 1)
        self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 360)

    def test_without_ph_unchanged(self):
        for page in PAGES:
            for q in ("", "?source=evil", "?exam=xx&subject=yy"):
                self.open(page + q)
                self.assertFalse(self.pg.is_visible("#zayavka"), page + q)
        self.open("/")
        self.assertEqual(self.pg.locator(".fs-title").count(), 0)

    def test_manual_choice_wins(self):
        self.open(PAGES[0] + "?exam=ege&subject=physics&source=vuzy")
        self.pg.select_option("#zv-exam", "oge-math")
        body = self.send("#zv-send", "#zv-email", "#zv-consent", "#zv-done")
        self.check_body(body, "vuzy", "oge", "math", "manual")

    def test_real_utm_kept_and_no_horizontal_scroll(self):
        for page in PAGES:
            self.open(page + "?subject=math&utm_source=activities&utm_medium=clubs-block")
            self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 360, page)
            body = self.send("#zv-send", "#zv-email", "#zv-consent", "#zv-done")
            self.assertEqual((body["utm_source"], body["utm_medium"]), ("activities", "clubs-block"))


if __name__ == "__main__":
    unittest.main()
