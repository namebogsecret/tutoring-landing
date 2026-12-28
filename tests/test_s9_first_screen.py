# -*- coding: utf-8 -*-
"""S9, раздел F: заявка с первого экрана (#fs-lead) — Telegram/телефон/email. Тесты написаны ИЗ ТЗ, не из реализации.
Статика, геометрия 360×800, тело POST (перехвачен, наружу ничего не уходит), валидация, события.
Запуск: ~/.venv/playwright/bin/python -m pytest tests/test_s9_first_screen.py"""
import functools
import html.parser
import http.server
import importlib
import inspect
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
try:
    import hermetic_net  # noqa: E402
    import task_intake_smoke as S  # noqa: E402
except ImportError:
    # deploy.sh гонит tests/test_*.py системным python3 без playwright: там честный SKIP
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise
hermetic_net.install()

RU_EXAMS = ("ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics")
EN_EXAMS = ("ib-physics-tutor", "ap-physics-tutor", "igcse-physics-0625", "a-level-physics-tutor")
PAGES = ("home",) + RU_EXAMS + EN_EXAMS
TG_URL = "https://t.me/VladimirPodlevskikh"
WA_URL = "https://wa.me/37455873402"
LEAD_URL = "https://exam.podlevskikh.com/lead"
PARAMS = "?exam=ege&subject=physics&task=23&source=physics"
TEXTS = {
    "ru": ("Telegram, телефон или email", "Оставить заявку",
           "Согласен(на), чтобы мой контакт хранился для ответа по заявке; рассылок нет", "Или напишите сразу:"),
    "en": ("Telegram, phone or email", "Send request",
           "I agree that my contact is stored to reply to this request; no mailings", "Or message me now:"),
}
DONE_TG = "Заявка принята. Я напишу вам в Telegram."
DONE_TEL = "Заявка принята. Я напишу или позвоню по этому номеру."
DONE_MAIL = "Заявка принята. Я напишу на этот email."
BAD_RU = "Укажите @имя в Telegram, телефон с кодом страны (+7…) или email."
STOP_WORDS = ("кипр", "лимассол", "cyprus", "limassol", "школ", "20+ years", "без обязательств", "записаться")
NO_POPUP = ("window.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');"
            "if(a&&/^https:\\/\\/(wa\\.me|t\\.me)\\//.test(a.href))e.preventDefault();},false);")


def url_of(page):
    return "/" if page == "home" else "/%s/" % page


def lang_of(page):
    return "ru" if page in RU_EXAMS else "en"


def read(page):
    rel = "index.html" if page == "home" else os.path.join(page, "index.html")
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def block_of(src, where):
    """Вырезает <div ... id="fs-lead" ...>...</div> с учётом вложенных div."""
    m = re.search(r'<div\b[^>]*\bid="fs-lead"[^>]*>', src)
    if not m:
        raise AssertionError("%s: нет блока #fs-lead" % where)
    depth = 0
    for t in re.compile(r"<div\b[^>]*>|</div\s*>").finditer(src, m.start()):
        depth += -1 if t.group().startswith("</") else 1
        if depth == 0:
            return src[m.start():t.end()]
    raise AssertionError("%s: блок #fs-lead не закрыт" % where)


class Tags(html.parser.HTMLParser):
    def __init__(self, src):
        super().__init__()
        self.tags, self.text = [], []
        self.feed(src)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: (v if v is not None else "") for k, v in attrs}))

    def handle_data(self, data):
        self.text.append(data)

    def by_id(self, i):
        found = [(t, a) for t, a in self.tags if a.get("id") == i]
        if len(found) != 1:
            raise AssertionError("id=%s встречается %d раз" % (i, len(found)))
        return found[0]


class TestStatic(unittest.TestCase):
    def test_block_immediately_after_h1(self):
        for page in PAGES:
            with self.subTest(page=page):
                src = read(page)
                self.assertEqual(src.count('id="fs-lead"'), 1)
                tail = re.sub(r"<!--.*?-->", "", src[src.index("</h1>") + 5:], flags=re.S).lstrip()
                self.assertRegex(tail[:200], r'^<div\b[^>]*\bid="fs-lead"')
                head = Tags(block_of(src, page)).tags[0][1]
                self.assertEqual(head.get("class"), "fs-lead")
                self.assertEqual(head.get("data-page"), page)

    def test_markup_contract(self):
        for page in PAGES:
            with self.subTest(page=page):
                t = Tags(block_of(read(page), page))
                names = [tag for tag, _ in t.tags]
                self.assertNotIn("p", names, "первый <p> после h1 принадлежит lead")
                for tag, a in t.tags:
                    if tag in ("input", "button", "select", "textarea"):
                        self.assertNotIn("name", a, (tag, a))
                tag, form = t.by_id("zq-form")
                self.assertEqual(tag, "form")
                self.assertIn("novalidate", form)
                _, c = t.by_id("zq-contact")
                self.assertEqual((c.get("type"), c.get("autocomplete"), c.get("autocapitalize"), c.get("maxlength")),
                                 ("text", "off", "none", "100"))
                self.assertTrue(any(n == "label" and a.get("for") == "zq-contact" for n, a in t.tags)
                                or re.search(r"<label\b[^>]*>(?:(?!</label>).)*id=\"zq-contact\"", block_of(read(page), page), re.S),
                                "нет label у поля")
                _, cons = t.by_id("zq-consent")
                self.assertEqual(cons.get("type"), "checkbox")
                self.assertNotIn("checked", cons)
                tag, send = t.by_id("zq-send")
                self.assertEqual((tag, send.get("type", "submit")), ("button", "submit"))
                self.assertIn("disabled", send)
                for i in ("zq-msg", "zq-done"):
                    _, a = t.by_id(i)
                    self.assertEqual(a.get("role"), "status", i)
                    self.assertIn("hidden", a, i)
                self.assertIn("aria-live", t.by_id("zq-msg")[1])
                for i, href in (("zq-tg", TG_URL), ("zq-wa", WA_URL)):
                    tag, a = t.by_id(i)
                    self.assertEqual((tag, a.get("href"), a.get("target")), ("a", href, "_blank"), i)
                    self.assertLessEqual({"noopener"}, set(a.get("rel", "").split()), i)

    def test_texts_and_stop_words(self):
        for page in PAGES:
            with self.subTest(page=page):
                block = block_of(read(page), page)
                text = " ".join(" ".join(Tags(block).text).split())
                for phrase in TEXTS[lang_of(page)]:
                    self.assertIn(phrase, text)
                for word in STOP_WORDS:
                    self.assertNotIn(word, block.lower())
                self.assertNotRegex(text, r"(?i)[₽$€£]|\d\s*(руб|amd|usd|eur|р\.)", "в блоке не должно быть цен")

    def test_home_block_equals_generator(self):
        mod = importlib.import_module("first_screen")
        outputs = []
        # ТЗ: «функция по slug и языку» — имя не задано, ищем среди публичных функций модуля
        for name, fn in inspect.getmembers(mod, inspect.isfunction):
            if name.startswith("_") or fn.__module__ != mod.__name__:
                continue
            for args in (("home", "en"), ("home",)):
                try:
                    out = fn(*args)
                except Exception:
                    continue
                if isinstance(out, str) and 'id="fs-lead"' in out:
                    outputs.append(out)
                    break
        self.assertTrue(outputs, "в first_screen.py нет функции (slug, lang) -> HTML блока")

        def norm(s):
            return [ln.strip() for ln in s.strip().splitlines() if ln.strip()]
        self.assertEqual(norm(block_of(read("home"), "index.html")), norm(block_of(outputs[0], "генератор")))

    def test_sources_use_placeholder(self):
        for page in RU_EXAMS + EN_EXAMS:
            with open(os.path.join(ROOT, "src", page + ".html"), encoding="utf-8") as f:
                src = f.read()
            self.assertEqual(src.count("{{FIRST_SCREEN}}"), 1, page)
            self.assertNotIn("{{FIRST_SCREEN}}", read(page), page)

    def test_old_form_accepts_contact(self):
        for page in RU_EXAMS:
            with self.subTest(page=page):
                t = Tags(read(page))
                self.assertEqual(t.by_id("zv-email")[1].get("type"), "text")
                self.assertRegex(read(page), r'<label\b[^>]*for="zv-email"[^>]*>\s*Telegram, телефон или email')

    def test_build_is_clean_and_home_lastmod(self):
        """повторный build.py (на копии дерева) не меняет ни одного html/xml/txt/js/css."""
        def snapshot(base):
            out = {}
            for d, dirs, files in os.walk(base):
                dirs[:] = [x for x in dirs if x not in (".git", "__pycache__", ".pytest_cache", ".ruff_cache", "tests")]
                for n in files:
                    if n.endswith((".html", ".xml", ".txt", ".js", ".css")):
                        with open(os.path.join(d, n), "rb") as f:
                            out[os.path.relpath(os.path.join(d, n), base)] = f.read()
            return out
        with tempfile.TemporaryDirectory() as tmp:
            copy = os.path.join(tmp, "site")
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
            before = snapshot(copy)
            r = subprocess.run([sys.executable, "build.py"], cwd=copy, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            after = snapshot(copy)
            self.assertEqual(sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k)), [])
        with open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8") as f:
            self.assertRegex(f.read(), r"<loc>https://tutor\.podlevskikh\.com/</loc>\s*<lastmod>2026-12-29</lastmod>")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Browser(unittest.TestCase):
    """один сервер и один браузер на класс, без networkidle."""

    @classmethod
    def setUpClass(cls):
        socketserver.TCPServer.allow_reuse_address = True
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        cls.httpd.daemon_threads = True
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

    def open(self, path, status=200, hold=False, until="domcontentloaded"):
        """-> (page, hits, leads, held). held: при hold=True ответы /lead не отдаются, пока тест не отдаст."""
        hits, leads, held, errs, urls = [], [], [], [], []
        ctx = S.context(self.browser, self.base, hits, init=NO_POPUP)
        self.addCleanup(ctx.close)
        cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                "Access-Control-Allow-Methods": "POST"}
        state = {"status": status}

        def lead(rt):
            if rt.request.method == "OPTIONS":
                return rt.fulfill(status=204, headers=cors)
            leads.append(json.loads(rt.request.post_data or "{}"))
            if hold:
                held.append(rt)
                return None
            return rt.fulfill(status=state["status"], body='{"ok":true}', content_type="application/json", headers=cors)
        ctx.route(LEAD_URL, lead)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("request", lambda r: urls.append(r.url))
        pg.set_default_timeout(5000)
        pg.set_default_navigation_timeout(30000)  # под нагрузкой гейта goto не укладывается в 5 с
        pg.state, pg.urls = state, urls
        # domcontentloaded: defer-скрипты уже выполнены; полный load нужен только геометрии (картинки, шрифты)
        pg.goto(self.base + path, wait_until=until)
        pg.wait_for_function("(()=>{var b=document.getElementById('zq-send');return b&&!b.disabled})()")
        pg.wait_for_timeout(100)
        self.addCleanup(lambda: self.assertEqual(errs, [], path))
        return pg, hits, leads, held

    @staticmethod
    def events(hits, start=0):
        out = []
        for h in hits[start:]:
            m = re.search(r"/(cta-|out-)(.*)$", h)
            if m:
                out.append(m.group(2) if m.group(1) == "cta-" else "out-" + m.group(2))
        return out

    def send(self, pg, contact, consent=True, wait=300):
        pg.fill("#zq-contact", contact)
        if consent:
            pg.check("#zq-consent")
        pg.click("#zq-send")
        pg.wait_for_timeout(wait)


class TestGeometry(Browser):
    CONTROLS = ("#zq-contact", "#zq-send", "#zq-tg", "#zq-wa")
    MEASURE = """sel=>{const e=document.querySelector(sel),r=e.getBoundingClientRect();
      const h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
      return {bottom:r.bottom+scrollY,h:r.height,w:r.width,left:r.left,right:r.right,hit:!!h&&(h===e||e.contains(h))}}"""

    def check(self, pg, whole_block):
        pg.evaluate("document.fonts.ready.then(()=>1)")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, "горизонтальный скролл")
        if whole_block:
            self.assertLessEqual(pg.evaluate(self.MEASURE, "#fs-lead")["bottom"], 800, "блок ниже первого экрана")
        for sel in self.CONTROLS:
            v = pg.evaluate(self.MEASURE, sel)
            self.assertLessEqual(v["bottom"], 800, (sel, v))
            self.assertGreaterEqual(v["h"], 44, (sel, v))
            self.assertTrue(v["left"] >= 0 and v["right"] <= 360 and v["hit"], (sel, "перекрыт или за краем", v))
        h = pg.evaluate("""(()=>{const c=document.getElementById('zq-consent');
          const l=c.closest('label')||document.querySelector('label[for="zq-consent"]');
          return (l||c).getBoundingClientRect().height})()""")
        self.assertGreaterEqual(h, 44, "цель касания согласия")

    def test_all_ten_pages_first_screen(self):
        for page in PAGES:
            with self.subTest(page=page):
                pg = self.open(url_of(page), until="load")[0]
                self.check(pg, whole_block=True)
                pg.context.close()

    def test_with_arrival_params(self):
        pg = self.open("/ege-physics/" + PARAMS, until="load")[0]
        self.assertTrue(pg.is_visible("#task-arrival"))
        self.check(pg, whole_block=False)
        self.assertTrue(pg.evaluate("!!(document.getElementById('fs-lead').previousElementSibling.matches('h1,#task-arrival'))"))

    def test_block_height_stable_without_and_with_js(self):
        """CLS блока 0: высота до инициализации JS равна высоте после."""
        for page in ("home", "ege-physics", "ib-physics-tutor"):
            with self.subTest(page=page):
                ctx = self.browser.new_context(viewport={"width": 360, "height": 800}, user_agent=S.UA, is_mobile=True,
                                               has_touch=True, java_script_enabled=False)
                self.addCleanup(ctx.close)
                pg = ctx.new_page()
                pg.goto(self.base + url_of(page), wait_until="load")
                before = pg.locator("#fs-lead").bounding_box()["height"]
                after = self.open(url_of(page), until="load")[0]
                after.evaluate("document.fonts.ready.then(()=>1)")
                self.assertAlmostEqual(after.locator("#fs-lead").bounding_box()["height"], before, delta=1)


class TestSubmit(Browser):
    CASES = (("@Ivan_Petrov", "contact", DONE_TG), ("  +7 (999) 123-45-67 ", "contact", DONE_TEL),
             ("test@example.com", "email", DONE_MAIL))

    def check_done(self, pg, lang, text):
        self.assertTrue(pg.is_visible("#zq-done"))
        self.assertFalse(pg.is_visible("#zq-form"))
        got = pg.inner_text("#zq-done").strip()
        if lang == "ru":
            self.assertEqual(got, text)
        else:
            self.assertTrue(got and not re.search("[а-яё]", got, re.I), got)

    def run_page(self, page, extra):
        for raw, key, done in self.CASES:
            with self.subTest(page=page, contact=raw):
                pg, hits, leads, _ = self.open(url_of(page))
                n = len(hits)
                self.send(pg, raw)
                want = {key: raw.strip(), "consent": True, "source_site": "tutor/" + page}
                want.update(extra)
                self.assertEqual(leads, [want])
                self.check_done(pg, lang_of(page), done)
                self.assertEqual(self.events(hits, n), ["quick-send-" + page])

    def test_exam_page_body(self):
        self.run_page("ege-physics", {"exam": "ege", "subject": "physics"})

    def test_home_body_has_no_exam(self):
        self.run_page("home", {})

    def test_ib_body(self):
        self.run_page("ib-physics-tutor", {"exam": "ib", "subject": "physics"})

    def test_other_pages_exam_codes(self):
        for page, exam, subj in (("oge-math", "oge", "math"), ("ege-informatics", "ege", "informatics"),
                                 ("ap-physics-tutor", "ap", "physics"), ("igcse-physics-0625", "igcse", "physics"),
                                 ("a-level-physics-tutor", "alevel", "physics")):
            with self.subTest(page=page):
                pg, _, leads, _ = self.open(url_of(page))
                self.send(pg, "@ivan_petrov")
                self.assertEqual(leads, [{"contact": "@ivan_petrov", "consent": True, "source_site": "tutor/" + page,
                                          "exam": exam, "subject": subj}])

    def test_home_exam_param(self):
        pg, _, leads, _ = self.open("/?exam=oge-math")
        self.send(pg, "@ivan_petrov")
        self.assertEqual(len(leads), 1)
        self.assertEqual((leads[0].get("exam"), leads[0].get("subject"), leads[0].get("source_site")),
                         ("oge", "math", "tutor/home"))

    def test_attributed_path_and_contact_never_leaks(self):
        for raw, marks in (("@Ivan_Petrov", ("ivan_petrov",)), ("+7 999 123-45-67", ("9991234567", "999 123", "999%20123"))):
            with self.subTest(contact=raw):
                pg, hits, leads, _ = self.open("/ege-physics/" + PARAMS)
                n = len(hits)
                self.send(pg, raw)
                self.assertEqual(len(leads), 1)
                body = leads[0]
                self.assertEqual((body.get("contact"), body.get("source_site"), body.get("exam"), body.get("subject"),
                                  body.get("utm_source")),
                                 (raw, "tutor/ege-physics/t23", "ege", "physics", "physics.podlevskikh.com"))
                self.assertNotIn("role", body)
                self.assertNotIn("email", body)
                self.assertEqual(sorted(self.events(hits, n)),
                                 ["lead-physics-ege-physics-z23", "quick-send-ege-physics"])
                stored = pg.evaluate("JSON.stringify([Object.assign({},localStorage),Object.assign({},sessionStorage),"
                                     "document.cookie,location.href])")
                seen = " ".join([stored] + hits + pg.urls).lower()
                for mark in marks:
                    self.assertNotIn(mark, seen)

    def test_invalid_input_no_request(self):
        for page in ("ege-physics", "home"):
            pg, hits, leads, _ = self.open(url_of(page))
            pg.check("#zq-consent")
            n = len(hits)
            for raw in ("", "   ", "Иван", "ivan petrov", "@ab", "9991234567", "12345", "t.me/+AbCdEf12345",
                        "t.me/joinchat/AbCdEf", "a@b", "+0123456789012"):
                with self.subTest(page=page, raw=raw):
                    pg.evaluate("document.getElementById('zq-msg').hidden=true")
                    self.send(pg, raw, wait=80)
                    self.assertEqual(leads, [])
                    pg.wait_for_selector("#zq-msg", state="visible", timeout=5000)  # жёсткая пауза 80 мс флейкала под нагрузкой
                    msg = pg.inner_text("#zq-msg").strip()
                    if page == "home":
                        self.assertTrue(msg and not re.search("[а-яё]", msg, re.I), msg)
                    else:
                        self.assertIn(BAD_RU, msg)
                    self.assertTrue(pg.is_enabled("#zq-send"))
            self.assertEqual([e for e in self.events(hits, n) if e.startswith(("quick-send", "lead-"))], [])

    def test_valid_forms_accepted(self):
        for raw in ("https://telegram.me/Ivan_Petrov/", "8 999 123-45-67", "00 374\u00a055.87.34.02"):
            with self.subTest(raw=raw):
                pg, _, leads, _ = self.open("/oge-physics/")
                self.send(pg, raw)
                self.assertEqual([b.get("contact") for b in leads], [raw.strip()])
                pg.context.close()

    def test_no_consent_no_request(self):
        for page in ("ege-physics", "home"):
            with self.subTest(page=page):
                pg, _, leads, _ = self.open(url_of(page))
                self.send(pg, "@ivan_petrov", consent=False)
                self.assertEqual(leads, [])
                self.assertTrue(pg.is_visible("#zq-msg"))
                self.assertFalse(pg.is_visible("#zq-done"))

    def test_double_click_single_post(self):
        pg, hits, leads, held = self.open("/ege-physics/", hold=True)
        pg.fill("#zq-contact", "@ivan_petrov")
        pg.check("#zq-consent")
        n = len(hits)
        pg.dblclick("#zq-send")
        pg.press("#zq-contact", "Enter")
        pg.evaluate("document.getElementById('zq-form').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))")
        pg.wait_for_timeout(500)
        self.assertEqual(len(leads), 1)
        held[0].fulfill(status=200, body='{"ok":true}', content_type="application/json",
                        headers={"Access-Control-Allow-Origin": "*"})
        pg.wait_for_selector("#zq-done", state="visible")
        pg.wait_for_timeout(300)
        self.assertEqual(self.events(hits, n), ["quick-send-ege-physics"])

    def test_server_error_then_retry(self):
        for page in ("ege-physics", "home"):
            with self.subTest(page=page):
                pg, hits, leads, _ = self.open(url_of(page), status=500)
                n = len(hits)
                self.send(pg, "@ivan_petrov")
                pg.wait_for_selector("#zq-msg", state="visible")  # под нагрузкой ответ идёт дольше паузы send()
                self.assertEqual(len(leads), 1)
                msg = pg.inner_text("#zq-msg")
                self.assertIn("Telegram", msg)
                self.assertIn("WhatsApp", msg)
                self.assertTrue(pg.is_visible("#zq-form") and pg.is_enabled("#zq-send"))
                self.assertFalse(pg.is_visible("#zq-done"))
                self.assertEqual(self.events(hits, n), ["quick-error-" + page])
                pg.state["status"] = 200
                pg.click("#zq-send")
                pg.wait_for_selector("#zq-done", state="visible")
                self.assertEqual(len(leads), 2)


class TestOldForm(Browser):
    def old(self, contact):
        pg, hits, leads, _ = self.open("/ege-physics/")
        if pg.is_visible("#zayavka-open"):
            pg.click("#zayavka-open")
        pg.fill("#zv-email", contact)
        pg.check("#zv-consent")
        n = len(hits)
        pg.click("#zv-send")
        pg.wait_for_timeout(400)
        return pg, hits, leads, n

    def test_telegram(self):
        pg, _, leads, _ = self.old("@Ivan_Petrov")
        self.assertEqual(leads, [{"contact": "@Ivan_Petrov", "consent": True, "source_site": "tutor/ege-physics",
                                  "exam": "ege", "subject": "physics", "role": "ученик"}])
        self.assertEqual(pg.inner_text("#zv-done").strip(), DONE_TG)

    def test_email_body_unchanged(self):
        _, _, leads, _ = self.old("test@example.com")
        self.assertEqual(leads, [{"email": "test@example.com", "consent": True, "source_site": "tutor/ege-physics",
                                  "exam": "ege", "subject": "physics", "role": "ученик"}])

    def test_invalid_no_request(self):
        pg, _, leads, _ = self.old("9991234567")
        self.assertEqual(leads, [])
        self.assertIn(BAD_RU, pg.inner_text("#zv-msg"))


class TestMessengerEvents(Browser):
    def click(self, pg, hits, sel):
        n = len(hits)
        pg.click(sel)
        pg.wait_for_timeout(400)
        return self.events(hits, n)

    def test_exactly_one_event_per_click(self):
        for page in ("home", "ege-physics", "ib-physics-tutor"):
            with self.subTest(page=page):
                pg, hits, _, _ = self.open(url_of(page))
                self.assertEqual(self.click(pg, hits, "#zq-tg"), ["messenger-telegram-" + page])
                self.assertEqual(self.click(pg, hits, "#zq-wa"), ["messenger-whatsapp-" + page])

    def test_attribution_suffix(self):
        for query, tail in ((PARAMS, "-from-physics-z23"), ("?exam=ege&source=physics", "-from-physics")):
            with self.subTest(query=query):
                pg, hits, _, _ = self.open("/ege-physics/" + query)
                self.assertEqual(self.click(pg, hits, "#zq-tg"), ["messenger-telegram-ege-physics" + tail])
                self.assertEqual(self.click(pg, hits, "#zq-wa"), ["messenger-whatsapp-ege-physics" + tail])

    def test_messenger_href_takes_nothing_arbitrary_from_url(self):
        pg = self.open("/ege-physics/?exam=EVILMARK&subject=EVILMARK&task=EVILMARK&source=EVILMARK&text=EVILMARK")[0]
        for sel, base in (("#zq-tg", TG_URL), ("#zq-wa", WA_URL)):
            href = pg.get_attribute(sel, "href")
            self.assertTrue(href == base or href.startswith(base + "?text="), href)
            self.assertNotIn("EVILMARK", href)


if __name__ == "__main__":
    unittest.main()
