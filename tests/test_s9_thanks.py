# -*- coding: utf-8 -*-
"""S9 17.12: путь после лида — страница /spasibo/ и событие lead-sent-<exam>-<source>.
Статика (без браузера): noindex, вне sitemap/llms, блоки по пяти экзаменам, ссылки на «Программу по неделям», стоп-слова.
Браузер (Chromium, venv с playwright; без него на системном python3 — SKIP): передача exam/source/task из врезки в
событие и в ссылку «что дальше», показ нужного блока на /spasibo/, мусор в параметрах, 360×800."""
import os
import re
import sys
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import thanks_page as T  # noqa: E402

STOP = re.compile(r"без обязательств|бесплатн|гарантир|100 ?%|20\+|кипр|лимассол|nyberg|i can|\$|₽|оплат|отзыв", re.I)


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class TestStatic(unittest.TestCase):
    def test_noindex_and_not_listed(self):
        html = rd("spasibo", "index.html")
        self.assertIn('content="noindex, follow"', html)
        self.assertNotIn('content="index', html)
        self.assertNotIn("/spasibo/", rd("sitemap.xml"))
        self.assertNotIn("/spasibo/", rd("llms.txt"))
        self.assertIn('content="index, follow', rd("ege-physics", "index.html"))   # остальные страницы не затронуты

    def test_exam_blocks_and_programs(self):
        html = rd("spasibo", "index.html")
        for key, (name, n, page, fipi) in T.EXAMS.items():
            self.assertEqual(html.count('data-exam="%s"' % key), 1, key)
            self.assertIn('href="%s#programma"' % page, html)
            self.assertIn('id="programma"', rd(page.strip("/"), "index.html"), page)   # якорь существует на странице
            self.assertIn("из %d" % n, html)
        self.assertEqual(html.count("data-exam="), 5)

    def test_facts_and_stopwords(self):
        html = rd("spasibo", "index.html")
        self.assertIn("в течение 24 часов", html)
        self.assertIn('data-cta="calendly"', html)
        body = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
        body = re.sub(r"<[^>]+>", " ", body)
        self.assertIsNone(STOP.search(body), STOP.search(body))

    def test_script_safe(self):
        for f in ("assets/thanks.js", "assets/ai-task-paste.js"):
            s = rd(f)
            for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
                self.assertNotIn(bad, s, f)


try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    P = None
    if __name__ == "__main__":
        print("SKIP: playwright не установлен (статические проверки выполнены)")
        unittest.main(argv=[sys.argv[0], "TestStatic"], exit=False)
        sys.exit(0)
    raise

LEAD = re.compile(r"/cta-lead-sent-([a-z-]+)$")


class TestLead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path):
        hits = []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        P.S.settle(pg)
        self.assertEqual(errs, [], path)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
        return pg, hits

    @staticmethod
    def leads(hits):
        return [LEAD.search(h).group(1) for h in hits if LEAD.search(h)]

    def send(self, pg, how="mail"):
        pg.fill("#task-intake textarea", "условие задачи про маятник")
        pg.evaluate("document.getElementById('task-mail').addEventListener('click', e => e.preventDefault(), true)")
        pg.click("#task-mail" if how == "mail" else "#task-copy")
        pg.wait_for_timeout(300)

    def test_exam_and_source_reach_event_and_link(self):
        for src in ("physics", "exam", "calc", "python"):
            pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=%s" % src)
            self.send(pg)
            self.assertEqual(self.leads(hits), ["ege-physics-" + src], src)
            href = pg.get_attribute("#task-next a", "href")
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
            self.assertEqual((q["exam"], q["task"], q["source"]), (["ege-physics"], ["24"], [src]), src)
            self.assertTrue(href.startswith("/spasibo/?"))

    def test_changed_exam_in_form_wins(self):
        pg, hits = self.open("/oge-math/?exam=oge&subject=math&task=15&source=calc")
        pg.select_option("#task-exam", "ege-informatics")
        self.send(pg)
        self.assertEqual(self.leads(hits), ["ege-informatics-calc"])
        self.assertIn("exam=ege-informatics", pg.get_attribute("#task-next a", "href"))

    def test_without_note_exam_from_page_source_site(self):
        pg, hits = self.open("/ege-physics/")
        self.send(pg)
        self.assertEqual(self.leads(hits), ["ege-physics-site"])
        self.assertNotIn("source=", pg.get_attribute("#task-next a", "href"))
        pg2, hits2 = self.open("/exam-prep-online/")
        self.send(pg2)
        self.assertEqual(self.leads(hits2), ["any-site"])

    def test_once_per_load_copy_and_mail_no_text_leak(self):
        pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=calc")
        self.send(pg, "mail")
        pg.click("#task-copy")
        pg.click("#task-mail")
        pg.wait_for_timeout(300)
        self.assertEqual(self.leads(hits), ["ege-physics-calc"])
        self.assertEqual(pg.locator("#task-next").count(), 1)
        self.assertTrue(all("маятник" not in urllib.parse.unquote(h) for h in hits))

    def test_empty_text_no_lead(self):
        pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=calc")
        pg.click("#task-mail")
        pg.wait_for_timeout(200)
        self.assertEqual(self.leads(hits), [])
        self.assertEqual(pg.locator("#task-next").count(), 0)

    def test_garbage_source_is_site(self):
        pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=evil.example")
        self.send(pg)
        self.assertEqual(self.leads(hits), ["ege-physics-site"])

    def test_thanks_page_shows_exam_block(self):
        for key, (name, n, page, fipi) in T.EXAMS.items():
            pg, hits = self.open("/spasibo/?exam=%s&task=7&source=calc" % key)
            vis = pg.eval_on_selector_all(".thanks-exam", "els=>els.filter(e=>!e.hidden).map(e=>e.dataset.exam||'generic')")
            self.assertEqual(vis, [key], key)
            self.assertEqual(pg.get_attribute(".thanks-exam:not([hidden]) .thanks-program", "href"), page + "#programma")
            self.assertEqual(self.leads(hits), [])   # страница сама лидов не считает

    def test_thanks_page_garbage_and_default(self):
        for q in ("", "?exam=any", "?exam=<script>", "?exam=ege-physics%22%3E", "?exam=constructor"):
            pg, _ = self.open("/spasibo/" + q)
            vis = pg.eval_on_selector_all(".thanks-exam", "els=>els.filter(e=>!e.hidden).map(e=>e.dataset.exam||'generic')")
            self.assertEqual(vis, ["generic"], q)
            self.assertEqual(pg.locator("#thanks-generic .thanks-programs a").count(), 5)

    def test_end_to_end_click_to_thanks(self):
        pg, hits = self.open("/oge-physics/?exam=oge&subject=physics&task=21&source=physics")
        self.send(pg)
        pg.click("#task-next a")
        pg.wait_for_load_state()
        P.S.settle(pg)
        self.assertIn("/spasibo/", pg.url)
        self.assertEqual(pg.eval_on_selector_all(".thanks-exam", "els=>els.filter(e=>!e.hidden).map(e=>e.dataset.exam)"), ["oge-physics"])
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)


if __name__ == "__main__":
    unittest.main()
