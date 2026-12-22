# -*- coding: utf-8 -*-
"""S9 22.12: посадочные /ege-math-baza/ и /ege-russian/ + плитки хаба (контракт ТЗ, тесты написаны без чтения реализации).
A: страницы/sitemap/разметка; B: плитки и форма на хабе; C: предзаполнение #zv-exam; D: тело заявки;
E: CTA-события; F: мобилка 360x800. Chromium обязателен (запуск: ~/.venv/playwright/bin/python -m pytest)."""
import json
import os
import re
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

S = P.S
ROOT = P.ROOT
HUB = "/repetitor-po-ekzamenu/"
BASE_PAGE = "/ege-math-baza/"
RU_PAGE = "/ege-russian/"
NEW = (("ege-math-baza", "ege-math-base", "базовой математике"), ("ege-russian", "ege-russian", "русскому языку"))


def rd(*p):
    path = os.path.join(ROOT, *p)
    with open(path, encoding="utf-8") as f:
        return f.read()


class TestStatic(unittest.TestCase):
    """A + B: собранная разметка."""

    def test_pages_exist_and_markup(self):
        for slug, exam, h1txt in NEW:
            s = rd(slug, "index.html")
            h1 = re.findall(r"<h1[\s>].*?</h1>", s, re.S)
            self.assertEqual(len(h1), 1, slug)
            self.assertIn(h1txt, h1[0], slug)
            self.assertEqual(s.count('id="zayavka"'), 1, slug)
            self.assertEqual(len(re.findall(r'<form\b', s[s.index('id="zayavka"'):s.index('id="zayavka"') + 8000].split("</section>")[0])), 1, slug)
            self.assertIn('data-exam="%s"' % exam, s, slug)
            self.assertNotIn('id="task-intake"', s, slug)
            self.assertIn('/assets/zayavka.js', s, slug)

    def test_sitemap(self):
        sm = rd("sitemap.xml")
        for slug, _, _ in NEW:
            self.assertRegex(sm, r"<loc>[^<]*/%s/</loc>" % slug, slug)

    def test_hub_tiles_and_single_form(self):
        s = rd("repetitor-po-ekzamenu", "index.html")
        for key, href in (("ege-math-base", "/ege-math-baza/"), ("ege-russian", "/ege-russian/")):
            m = re.search(r'<a\b[^>]*data-exam-hub="%s"[^>]*>' % key, s)
            self.assertIsNotNone(m, key)
            self.assertRegex(m.group(0), r'href="%s"' % re.escape(href), key)
        self.assertEqual(s.count('id="zayavka"'), 1)
        sec = s[s.index('id="zayavka"'):]
        sec = sec[:sec.index("</section>")]
        self.assertEqual(len(re.findall(r"<form\b", sec)), 1)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path, view_errs=True):
        hits, leads, errs = [], [], []
        ctx = S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)

        def lead(rt):
            if rt.request.method == "OPTIONS":
                return rt.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                                                       "Access-Control-Allow-Methods": "POST"})
            leads.append(json.loads(rt.request.post_data or "{}"))
            return rt.fulfill(status=200, body='{"ok":true}', content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})
        ctx.route("https://exam.podlevskikh.com/lead", lead)
        pg = ctx.new_page()
        pg.set_default_timeout(5000)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("mailto:*", lambda rt: rt.abort())
        pg.goto(self.base + path)
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(500)
        if view_errs:
            self.addCleanup(lambda: self.assertEqual(errs, [], path))
        return pg, hits, leads, errs

    def open_form(self, pg):
        if pg.is_visible("#zayavka-open"):
            pg.locator("#zayavka-open").scroll_into_view_if_needed()
            pg.click("#zayavka-open")
        pg.locator("#zv-email").scroll_into_view_if_needed()

    def submit(self, pg):
        pg.fill("#zv-email", "test@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_timeout(800)

    def exam_value(self, pg):
        return pg.eval_on_selector("#zv-exam", "e=>e.value")


class TestPrefill(Base):
    """C"""

    def check(self, path, want):
        pg, _, _, _ = self.open(path)
        self.open_form(pg)
        self.assertEqual(self.exam_value(pg), want, path)

    def test_russian_page(self):
        self.check(RU_PAGE + "?exam=ege&subject=russian&task=8&source=exam", "ege-russian")

    def test_math_base_page(self):
        self.check(BASE_PAGE + "?exam=ege&subject=math&level=base&task=5&source=calc", "ege-math-base")

    def test_hub_ege_russian(self):
        self.check(HUB + "?exam=ege&subject=russian", "ege-russian")

    def test_hub_oge_math(self):
        self.check(HUB + "?exam=oge&subject=math", "oge-math")

    def test_garbage_falls_back_to_page_default(self):
        pg, _, _, errs = self.open(RU_PAGE + "?subject=" + urllib.parse.quote("<script>"))
        self.open_form(pg)
        self.assertEqual(self.exam_value(pg), "ege-russian")
        self.assertEqual(errs, [])

    def test_page_defaults_without_params(self):
        for path, want in ((RU_PAGE, "ege-russian"), (BASE_PAGE, "ege-math-base")):
            pg, _, _, _ = self.open(path)
            self.open_form(pg)
            self.assertEqual(self.exam_value(pg), want, path)


class TestSend(Base):
    """D"""

    def test_russian_body(self):
        pg, _, leads, _ = self.open(RU_PAGE + "?exam=ege&subject=russian&task=8&source=exam")
        self.open_form(pg)
        self.submit(pg)
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0].get("subject"), "russian")
        self.assertEqual(leads[0].get("exam"), "ege")
        self.assertEqual(leads[0].get("source_site"), "tutor/ege-russian/t8")
        self.assertTrue(pg.is_visible("#zv-done"))

    def test_math_base_body(self):
        pg, _, leads, _ = self.open(BASE_PAGE)
        self.open_form(pg)
        self.submit(pg)
        self.assertEqual(len(leads), 1)
        self.assertEqual(leads[0].get("subject"), "math-base")
        self.assertEqual(leads[0].get("exam"), "ege")
        self.assertEqual(leads[0].get("source_site"), "tutor/ege-math-base")


class TestEvents(Base):
    """E"""

    def suffix(self, hits, suf):
        return [h for h in hits if suf in h]

    def test_open_and_send_events(self):
        pg, hits, leads, _ = self.open(RU_PAGE + "?exam=ege&subject=russian&task=8&source=exam")
        self.assertTrue(pg.is_visible("#zayavka-open"))
        pg.locator("#zayavka-open").scroll_into_view_if_needed()
        pg.click("#zayavka-open")
        pg.wait_for_timeout(500)
        ev = [h for h in hits if h.endswith("/cta-zayavka-open-ege-russian")]
        self.assertEqual(len(ev), 1, hits)
        self.assertTrue(ev[0].startswith("127.0.0.1"), ev[0])
        self.submit(pg)
        self.assertEqual(len(leads), 1)
        sent = [h for h in hits if "/cta-zayavka-send-ege-russian" in h]
        self.assertGreaterEqual(len(sent), 1, hits)

    def test_hub_tile_event(self):
        pg, hits, _, _ = self.open(HUB)
        sel = 'a[data-exam-hub="ege-russian"]'
        pg.eval_on_selector(sel, "e=>e.scrollIntoView({block:'center'})")
        with pg.expect_navigation():
            pg.click(sel)
        S.settle(pg)
        self.assertEqual(urllib.parse.urlsplit(pg.url).path, RU_PAGE)
        ev = [h for h in hits if h.endswith("/cta-exam-hub-ege-russian")]
        self.assertEqual(len(ev), 1, hits)


class TestMobile(Base):
    """F"""

    def test_no_overflow_button_visible_no_errors(self):
        for path in (BASE_PAGE, RU_PAGE, HUB):
            pg, _, _, errs = self.open(path)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
            self.open_form(pg)
            pg.locator("#zv-send").scroll_into_view_if_needed()
            self.assertTrue(pg.is_visible("#zv-send"), path)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
            self.assertEqual(errs, [], path)


if __name__ == "__main__":
    unittest.main()


class TestLeadPh(Base):
    """G (регресс 22.12): метка пути ?source=exam|calc со справочника доходит до заявки на новых посадочных
    (там нет формы #task-intake, которая запоминает путь) — utm_source заявки = хост справочника, а не пусто
    (иначе funnel_report считает её «direct» и cta/заявка пути теряется). Реферер в тесте пустой (noreferrer)."""

    def test_source_param_reaches_lead(self):
        cases = (
            (RU_PAGE + "?exam=ege&subject=russian&task=8&source=exam", "exam.podlevskikh.com"),
            (RU_PAGE + "?source=exam", "exam.podlevskikh.com"),
            (BASE_PAGE + "?exam=ege&subject=math&level=base&task=5&source=calc", "calc.podlevskikh.com"),
            (HUB + "?source=physics", "physics.podlevskikh.com"),
        )
        for path, host in cases:
            pg, _, leads, _ = self.open(path)
            self.open_form(pg)
            self.submit(pg)
            self.assertEqual(len(leads), 1, path)
            self.assertEqual((leads[0].get("utm_source"), leads[0].get("utm_medium")), (host, "path"), path)

    def test_explicit_utm_wins_and_junk_ignored(self):
        pg, _, leads, _ = self.open(RU_PAGE + "?source=exam&utm_source=tg&utm_medium=post")
        self.open_form(pg)
        self.submit(pg)
        self.assertEqual((leads[0].get("utm_source"), leads[0].get("utm_medium")), ("tg", "post"))
        pg, _, leads, _ = self.open(RU_PAGE + "?source=evil.example")
        self.open_form(pg)
        self.submit(pg)
        self.assertNotIn("evil", json.dumps(leads[0]))
