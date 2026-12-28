# -*- coding: utf-8 -*-
"""S17: форма из двух полей (экзамен + контакт) и «Что дальше» по реальным ссылкам calc/physics. Написано ИЗ контракта.
POST /lead только перехватывается, наружу ничего не уходит.
Запуск: ~/.venv/playwright/bin/python -m pytest tests/test_s17_source_form2_e2e.py -q"""
import functools
import http.server
import json
import os
import re
import sys
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import first_screen  # noqa: E402
try:
    import hermetic_net  # noqa: E402
    from playwright.sync_api import sync_playwright  # noqa: E402
except ImportError:
    # deploy.sh гонит tests/test_*.py системным python3 без playwright: там честный SKIP
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise unittest.SkipTest("playwright не установлен")
hermetic_net.install()

EXAMS = (("ege-physics", "ЕГЭ физика"), ("ege-math", "ЕГЭ математика (профиль)"),
         ("ege-informatics", "ЕГЭ информатика"), ("oge-physics", "ОГЭ физика"),
         ("oge-math", "ОГЭ математика"), ("oge-informatics", "ОГЭ информатика"))
EN_PAGES = ("/ib-physics-tutor/", "/ap-physics-tutor/", "/igcse-physics-0625/", "/a-level-physics-tutor/")
PH_PAGES = ("/physics-tutor-online/", "/repetitor-po-ekzamenu/")
NEXT_RU = ("Что дальше: я сам напишу вам по этому контакту, спрошу про класс и цель и предложу время бесплатной "
           "20-минутной диагностики.")
NEXT_EN = ("What happens next: I will message you myself, ask about your goal and exam date, and suggest a time "
           "for a free 20-min diagnostic.")
TEXT_RU = ("Telegram, телефон или email", "Оставить заявку",
           "Согласен(на), чтобы мой контакт хранился для ответа по заявке; рассылок нет", "Или напишите сразу:")
TEXT_EN = ("Telegram, phone or email", "Send request",
           "I agree that my contact is stored to reply to this request; no mailings", "Or message me now:")
TITLE_DEFAULT = "Заявка репетитору по физике и математике"
CONTACT = "@tester_s17"
VIEWPORTS = ((360, 800), (1366, 768))
NO_POPUP = ("window.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');"
            "if(a&&/^https:\\/\\/(wa\\.me|t\\.me)\\//.test(a.href))e.preventDefault();},false);")


def _calc(page, exam, subject):
    return ("/%s/?utm_source=calc.podlevskikh.com&utm_medium=header&utm_campaign=calc-%s-%s&utm_content=main"
            "&exam=%s&subject=%s&source=calc.podlevskikh.com" % (page, exam, subject, exam, subject))


CALC = "calc.podlevskikh.com"
PHYS = "physics.podlevskikh.com"
# (имя, адрес, referrer, выбранный экзамен, exam, subject, source_site, utm_source)
SOURCES = (
    ("calc-ege-math", _calc("ege-math", "ege", "math"), None, "ege-math", "ege", "math", "tutor/ege-math", CALC),
    ("calc-ege-physics", _calc("ege-physics", "ege", "physics"), None, "ege-physics", "ege", "physics",
     "tutor/ege-physics", CALC),
    ("calc-ege-inf", _calc("ege-informatics", "ege", "informatics"), None, "ege-informatics", "ege", "informatics",
     "tutor/ege-informatics", CALC),
    ("calc-oge-math", _calc("oge-math", "oge", "math"), None, "oge-math", "oge", "math", "tutor/oge-math", CALC),
    ("calc-oge-physics", _calc("oge-physics", "oge", "physics"), None, "oge-physics", "oge", "physics",
     "tutor/oge-physics", CALC),
    ("calc-oge-inf-on-ege-page", _calc("ege-informatics", "oge", "informatics"), None, "oge-informatics", "oge",
     "informatics", "tutor/ege-informatics", CALC),
    ("calc-postuplenie-math", "/ege-math/?utm_source=calc.podlevskikh.com&utm_medium=next-step"
     "&utm_campaign=calc-postuplenie&utm_content=postuplenie-top", None, "ege-math", "ege", "math",
     "tutor/ege-math", CALC),
    ("calc-min-bally-home", "/?utm_source=calc.podlevskikh.com&utm_medium=next-step"
     "&utm_campaign=calc-minimalnye-bally", None, "", None, None, "tutor/home", CALC),
    ("physics-header-ege", "/ege-physics/?utm_source=physics.podlevskikh.com&utm_medium=header"
     "&utm_campaign=physics-plan-podgotovki&utm_content=plan-podgotovki", None, "ege-physics", "ege", "physics",
     "tutor/ege-physics", PHYS),
    ("physics-mini-trainer", "/oge-physics/?exam=oge&subject=physics&task=2&source=physics&trainer=mini"
     "&utm_source=physics.podlevskikh.com&utm_medium=mini-trainer"
     "&utm_campaign=physics-answer-zadanie-2-oge-po-fizike&utm_content=oge-zadanie-2", None, "oge-physics",
     "oge", "physics", "tutor/oge-physics/t2", PHYS),
    ("physics-prep-plan", "/physics-tutor-online/?utm_source=physics.podlevskikh.com&utm_medium=prep-plan"
     "&utm_campaign=physics-answer-zadanie-1-oge-po-fizike&utm_content=oge-physics", None, "oge-physics",
     "oge", "physics", "tutor/physics-tutor-online", PHYS),
    ("physics-home-entry", "/?subject=physics&exam=ege-oge&source=physics-home&utm_source=physics.podlevskikh.com"
     "&utm_medium=exam-entry&utm_campaign=physics-home&utm_content=exam-entry-home", None, "", None, "physics",
     "tutor/home", PHYS),
    ("physics-referrer-home", "/", "https://physics.podlevskikh.com/", "", None, None, "tutor/home", PHYS),
)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        cls.srv.daemon_threads = True
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = "http://127.0.0.1:%d" % cls.srv.server_port
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def open(self, path, size=(360, 800), locale="ru-RU", referer=None, js=True):
        """-> (page, leads, hits); контекст закрывается в конце теста."""
        mobile = size[0] < 700
        ctx = self.br.new_context(viewport={"width": size[0], "height": size[1]}, locale=locale, is_mobile=mobile,
                                  has_touch=mobile, java_script_enabled=js)
        self.addCleanup(ctx.close)
        leads, hits, errs = [], [], []

        def route(rt):
            req = rt.request
            u = urllib.parse.urlsplit(req.url)
            if u.hostname == "exam.podlevskikh.com" and u.path == "/lead":
                head = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                        "Access-Control-Allow-Methods": "POST"}
                if req.method != "POST":
                    return rt.fulfill(status=204, headers=head)
                leads.append(json.loads(req.post_data or "{}"))
                return rt.fulfill(status=200, content_type="application/json", headers=head, body='{"ok":true}')
            if u.hostname == "stats.podlevskikh.com" and u.path not in hermetic_net.STATS_STATIC:
                hits.extend(urllib.parse.parse_qs(u.query).get("p", []))
            return rt.fallback()        # свой сервер и заглушки внешнего — tools/hermetic_net.py
        ctx.route("**/*", route)
        ctx.add_init_script(NO_POPUP)
        pg = ctx.new_page()
        pg.set_default_timeout(10000)
        pg.set_default_navigation_timeout(30000)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path, wait_until="load", **({"referer": referer} if referer else {}))
        if js:
            ph_only = urllib.parse.urlsplit(path).path in PH_PAGES
            pg.wait_for_selector("#zayavka-form" if ph_only else "#zq-send:not([disabled])", state="visible")
            pg.evaluate("document.fonts.ready.then(()=>1)")
        self.addCleanup(lambda: self.assertEqual(errs, [], path))
        return pg, leads, hits

    def send(self, pg, ph_only=False):
        p = "zv" if ph_only else "zq"
        # плавная прокрутка и .reveal под нагрузкой уводят кнопку из-под клика (ГРАБЛИ 26.12)
        pg.add_style_tag(content="html{scroll-behavior:auto!important}"
                                 ".reveal{opacity:1!important;transform:none!important;transition:none!important}")
        pg.fill("#zv-email" if ph_only else "#zq-contact", CONTACT)
        pg.check("#%s-consent" % p)
        pg.click("#%s-send" % p)
        pg.wait_for_selector("#%s-done" % p, state="visible")

    def fields(self, pg, form):
        return pg.eval_on_selector(form, """f => [...f.querySelectorAll('input,select,textarea')]
            .filter(e => e.type !== 'checkbox' && e.type !== 'hidden' && e.checkVisibility()).map(e => e.id)""")

    def exists(self, pg, sel):
        self.assertEqual(pg.locator(sel).count(), 1, "нет " + sel)

    def squash(self, text):
        return " ".join(text.split())


class TestSources(Base):
    def test_source_table(self):
        for name, path, ref, value, exam, subject, site, utm in SOURCES:
            for size in VIEWPORTS:
                with self.subTest(source=name, viewport=size):
                    self.run_source(path, ref, value, exam, subject, site, utm, size)

    def run_source(self, path, ref, value, exam, subject, site, utm, size):
        ph_only = urllib.parse.urlsplit(path).path in PH_PAGES
        pg, leads, _ = self.open(path, size=size, referer=ref)
        if ref:
            self.assertEqual(pg.evaluate("document.referrer"), ref)
        p = "zv" if ph_only else "zq"
        sel, contact = "#%s-exam" % p, "#zv-email" if ph_only else "#zq-contact"
        form = "#zayavka-form" if ph_only else "#zq-form"

        self.exists(pg, sel)
        self.assertTrue(pg.is_visible(sel), sel)
        self.assertEqual(pg.input_value(sel), value)
        self.assertEqual(self.fields(pg, form), [sel[1:], contact[1:]])
        self.assertFalse(pg.is_checked("#%s-consent" % p), "согласие предвыбрано")

        nxt = "#%s-next" % p
        self.exists(pg, nxt)
        self.assertTrue(pg.is_visible(nxt))
        self.assertEqual(self.squash(pg.inner_text(nxt)), NEXT_RU)

        self.assertEqual(pg.evaluate("scrollY"), 0)
        ids = [sel, contact, "#%s-consent" % p, "#%s-send" % p, nxt]
        if size[0] > 700:
            ids = ["#%s-send" % p, nxt]
        elif ph_only:
            ids.remove("#zv-consent")   # контракт F не называет согласие для ph-only
        for i in ids:
            bottom = pg.eval_on_selector(i, "e => e.getBoundingClientRect().bottom")
            self.assertLessEqual(bottom, size[1], "%s ниже первого экрана" % i)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), size[0])

        self.send(pg, ph_only)
        self.assertEqual(len(leads), 1, leads)
        body = leads[0]
        self.assertEqual((body.get("exam"), body.get("subject")), (exam, subject), body)
        self.assertEqual((body.get("contact"), body.get("consent"), body.get("source_site"), body.get("utm_source")),
                         (CONTACT, True, site, utm), body)
        if ph_only:
            self.assertNotIn("role", body)
        self.assertFalse(pg.is_visible(form), "форма осталась после отправки")
        self.assertFalse(pg.is_visible(nxt), "«Что дальше» осталось после отправки")


class TestSelectChange(Base):
    def hrefs(self, pg):
        return [urllib.parse.unquote(pg.get_attribute(i, "href")) for i in ("#zq-tg", "#zq-wa")]

    def test_change_updates_post_messengers_events(self):
        pg, leads, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        self.exists(pg, "#zq-exam")
        for href in self.hrefs(pg):
            self.assertIn("ЕГЭ физика, задание 24", href)
        pg.select_option("#zq-exam", "oge-math")
        for href in self.hrefs(pg):
            self.assertIn("ОГЭ математика", href)
            self.assertNotIn("задание", href)
            self.assertNotIn("24", href.split("?text=")[1])
        pg.select_option("#zq-exam", "ege-physics")
        for href in self.hrefs(pg):
            self.assertIn("задание 24", href)
        pg.select_option("#zq-exam", "oge-math")
        self.send(pg)
        self.assertEqual(len(leads), 1)
        self.assertEqual((leads[0].get("exam"), leads[0].get("subject"), leads[0].get("source_site")),
                         ("oge", "math", "tutor/ege-physics/t24"))
        pg.wait_for_timeout(500)
        self.assertTrue([h for h in hits if "/tutor-quiz-form-sent-oge-math" in h], hits)
        self.assertTrue([h for h in hits if h.endswith("cta-quick-send-ege-physics")], hits)

    def test_value_restored_without_change_event(self):
        """«Назад» восстанавливает select без change: перед кликом текст мессенджера сверяется с выбором."""
        pg = self.open("/ege-physics/?task=24&source=physics")[0]
        self.exists(pg, "#zq-exam")
        pg.add_style_tag(content="html{scroll-behavior:auto!important}")
        for link in ("#zq-tg", "#zq-wa"):
            value, label = ("oge-math", "ОГЭ математика") if link == "#zq-tg" else ("ege-math", "ЕГЭ математика")
            pg.eval_on_selector("#zq-exam", "(s,v) => { s.value = v }", value)
            pg.click(link)
            href = urllib.parse.unquote(pg.get_attribute(link, "href"))
            self.assertIn(label, href)
            self.assertNotIn("задание", href)


class TestHomeLanguage(Base):
    def test_english_visitor_keeps_english_form(self):
        for size in VIEWPORTS:
            with self.subTest(viewport=size):
                pg, leads, _ = self.open("/", size=size, locale="en-US")
                self.assertEqual(pg.evaluate("document.referrer"), "")
                self.assertFalse(pg.is_visible("#zq-exam"))
                self.assertEqual(self.fields(pg, "#zq-form"), ["zq-contact"])
                block = self.squash(pg.inner_text("#fs-lead"))
                for phrase in TEXT_EN:
                    self.assertIn(phrase, block)
                self.assertNotRegex(block, "[а-яА-ЯёЁ]")
                self.exists(pg, "#zq-next")
                self.assertTrue(pg.is_visible("#zq-next"))
                self.assertEqual(self.squash(pg.inner_text("#zq-next")), NEXT_EN)
                self.assertEqual(pg.locator(".fs-title").count(), 0)
                self.assertFalse(pg.is_visible("#ru-bridge"))
                self.send(pg)
                self.assertEqual(len(leads), 1)
                self.assertNotIn("exam", leads[0])
                self.assertNotIn("subject", leads[0])
                self.assertFalse(pg.is_visible("#zq-next"))

    def test_en_pages(self):
        for path in EN_PAGES:
            with self.subTest(path=path):
                pg = self.open(path, locale="en-US")[0]
                self.assertFalse(pg.is_visible("#zq-exam"))
                self.exists(pg, "#zq-next")
                self.assertTrue(pg.is_visible("#zq-next"))
                self.assertEqual(self.squash(pg.inner_text("#zq-next")), NEXT_EN)
                self.assertTrue(pg.evaluate("document.getElementById('zq-next').previousElementSibling.id==='zq-send'"))

    def test_russian_source_translates_whole_block(self):
        """en-US: русский язык формы включается только источником (source или referrer)."""
        cases = [("/?source=calc", None)] + [("/", "https://%s.podlevskikh.com/" % s)
                                             for s in ("physics", "exam", "calc", "python")]
        for path, ref in cases:
            with self.subTest(path=path, referer=ref):
                pg = self.open(path, locale="en-US", referer=ref)[0]
                self.exists(pg, "#zq-exam")
                self.assertTrue(pg.is_visible("#zq-exam"))
                block = self.squash(pg.inner_text("#fs-lead"))
                for phrase in TEXT_RU + (NEXT_RU, TITLE_DEFAULT, "Экзамен"):
                    self.assertIn(phrase, block)
                for phrase in TEXT_EN:
                    self.assertNotIn(phrase, block)
                self.assertEqual(pg.evaluate("document.getElementById('zq-form').closest('[lang]').lang"), "ru")
                if ref and ref.split("//")[1].split(".")[0] in ("physics", "exam", "python"):
                    self.assertTrue(pg.is_visible("#ru-bridge"))
                pg.click("#zq-send")
                self.assertRegex(pg.inner_text("#zq-msg"), "[а-яё]")

    def test_empty_option_label(self):
        for query, ref, label in (
                ("?source=calc", None, "Экзамен обсудим"),
                ("?source=calc&subject=physics", None, "Физика — экзамен обсудим"),
                ("?source=calc&subject=math", None, "Математика — экзамен обсудим"),
                ("?source=calc&exam=ege", None, "ЕГЭ — предмет обсудим"),
                ("?source=physics", None, "Физика — экзамен обсудим"),
                ("", "https://physics.podlevskikh.com/", "Физика — экзамен обсудим")):
            with self.subTest(query=query, referer=ref):
                pg = self.open("/" + query, referer=ref)[0]
                self.exists(pg, "#zq-exam")
                self.assertEqual(pg.eval_on_selector(
                    "#zq-exam", "s => [s.value, s.selectedIndex, s.selectedOptions[0].text]"), ["", 0, label])


    def test_other_sites_keep_english_form(self):
        """praxis и activities тоже есть в списке источников, но аудитория там англоязычная."""
        for src in ("praxis", "activities"):
            with self.subTest(source=src):
                pg = self.open("/?utm_source=%s.podlevskikh.com" % src, locale="en-US")[0]
                self.assertFalse(pg.is_visible("#zq-exam"))
                self.assertIn(NEXT_EN, self.squash(pg.inner_text("#fs-lead")))


class TestMarkup(Base):
    def test_js_texts_equal_first_screen_py(self):
        with open(os.path.join(ROOT, "assets", "zayavka.js"), encoding="utf-8") as f:
            block = re.search(r"var RU_FORM = \{(.*?)\n  \};", f.read(), re.S).group(1)
        self.assertEqual(dict(re.findall(r'(\w+): "([^"]*)"', block)), first_screen.TEXT["ru"])

    def test_no_js_select_preselected(self):
        for slug, _ in EXAMS:
            with self.subTest(page=slug):
                pg = self.open("/%s/" % slug, js=False)[0]
                self.exists(pg, "#zq-exam")
                self.assertTrue(pg.is_visible("#zq-exam"))
                info = pg.eval_on_selector("#zq-exam", """s => ({
                  options: [...s.options].map(o => [o.value, o.text]),
                  selected: [...s.options].filter(o => o.defaultSelected).map(o => o.value),
                  named: s.hasAttribute('name'),
                  before: !!(s.compareDocumentPosition(document.getElementById('zq-contact')) & 4),
                  inForm: !!s.closest('#zq-form')})""")
                self.assertEqual(info, {"options": [list(e) for e in EXAMS], "selected": [slug], "named": False,
                                        "before": True, "inForm": True})
                self.assertTrue(pg.is_visible("label[for=zq-exam]"))
                self.assertEqual(pg.inner_text("label[for=zq-exam]").strip(), "Экзамен")
                self.exists(pg, "#zq-next")
                self.assertEqual(self.squash(pg.inner_text("#zq-next")), NEXT_RU)

    def test_no_js_english_pages_have_no_visible_select(self):
        for path in ("/",) + EN_PAGES:
            with self.subTest(path=path):
                pg = self.open(path, locale="en-US", js=False)[0]
                self.assertFalse(pg.is_visible("#zq-exam"))
                self.exists(pg, "#zq-next")
                self.assertEqual(self.squash(pg.inner_text("#zq-next")), NEXT_EN)

    def test_compact_row_and_touch_targets(self):
        for width in (320, 360):
            for slug, _ in EXAMS:
                with self.subTest(page=slug, width=width):
                    pg = self.open("/%s/" % slug, size=(width, 800))[0]
                    self.exists(pg, "#zq-exam")
                    m = pg.evaluate("""(() => {const s=document.getElementById('zq-exam'),
                      a=s.getBoundingClientRect(), l=document.querySelector('label[for=zq-exam]').getBoundingClientRect(),
                      font=e=>parseFloat(getComputedStyle(document.getElementById(e)).fontSize);
                      return {h:a.height, row:l.top<a.bottom && l.bottom>a.top && l.right<=a.left+1,
                        fonts:Math.min(font('zq-exam'),font('zq-contact')),
                        sw:document.documentElement.scrollWidth}})()""")
                    self.assertGreaterEqual(m["h"], 44, m)
                    self.assertTrue(m["row"], ("label и select не в одну строку", m))
                    self.assertGreaterEqual(m["fonts"], 16, m)
                    self.assertLessEqual(m["sw"], width, m)

    def test_role_field_only_on_exam_pages(self):
        for path in PH_PAGES:
            with self.subTest(path=path):
                pg, leads, _ = self.open(path + "?exam=ege&subject=physics&source=physics")
                self.assertEqual(pg.locator("#zv-role").count(), 0)
                self.exists(pg, "#zv-next")
                self.assertEqual(self.squash(pg.inner_text("#zv-next")), NEXT_RU)
                for i in ("#zv-exam", "#zv-email", "#zv-send", "#zv-next"):
                    self.assertLessEqual(pg.eval_on_selector(i, "e => e.getBoundingClientRect().bottom"), 800, i)
                self.send(pg, ph_only=True)
                self.assertEqual(len(leads), 1)
                self.assertNotIn("role", leads[0])
        for slug, _ in EXAMS:
            with self.subTest(page=slug):
                self.assertEqual(self.open("/%s/" % slug)[0].locator("#zv-role").count(), 1)


if __name__ == "__main__":
    unittest.main()
