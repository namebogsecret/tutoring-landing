# -*- coding: utf-8 -*-
"""S9: путь «разбор (exam.podlevskikh.com/zadanie/<exam>/<N>) -> посадочная -> заявка» с подсветкой недели программы.
Разбор подделан (route), ссылка на посадочную скопирована с прода (живой формат utm_*+exam/subject/task/source=exam).
КОНТРАКТ подсветки (assets/ph-highlight.js): li.ph-hit в #programma для недели, покрывающей N (первый имеет id=ph-week и
span.ph-badge с N); плитка a.task-tile[data-hub-tile=<exam>-<subject>-<N>] получает ph-hit; #task-arrival a.cta-arrival
ведёт на #ph-week и содержит N. Негативы: нет параметров / task=99 / чужой экзамен -> ни одного .ph-hit, без JS-ошибок.
Заявка уходит в тестовом режиме (POST на exam.podlevskikh.com/lead перехвачен). Chromium обязателен."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_e2e_path as E  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

S = E.S
MOBILE, DESKTOP = E.VIEWS
QS = {
    "ege-physics": ("?utm_source=exam.podlevskikh.com&utm_medium=zadanie&utm_campaign=zadanie-physics&utm_content=zadanie-%d"
                    "&exam=ege&subject=physics&task=%d&source=exam"),
    "oge-math": ("?utm_source=exam.podlevskikh.com&utm_medium=zadanie&utm_campaign=zadanie-oge-math&utm_content=oge-zadanie-%d"
                 "&exam=oge&subject=math&task=%d&source=exam"),
    "ege-informatics": ("?utm_source=exam.podlevskikh.com&utm_medium=zadanie&utm_campaign=zadanie-informatics&utm_content=zadanie-%d"
                        "&exam=ege&subject=informatics&task=%d&source=exam"),
}
# (посадочная, N, шаблон «№a–b» недели, есть ли плитка)
CASES = (("ege-physics", 23, r"№\s*23\s*[–-]\s*24", True),
         ("oge-math", 15, r"№\s*15\s*[–-]\s*19", False),
         ("ege-informatics", 7, r"№\s*4\s*[–-]\s*8", False))
HIT_LI = "#programma li.ph-hit, #programma ~ * li.ph-hit, ol.program-weeks li.ph-hit"


class TestPhHighlightE2E(unittest.TestCase):
    # харнесс берём у test_s9_e2e_path без наследования его тестов
    setUpClass = classmethod(lambda cls: E.TestE2EPath.setUpClass.__func__(cls))
    tearDownClass = classmethod(lambda cls: E.TestE2EPath.tearDownClass.__func__(cls))
    ctx = E.TestE2EPath.ctx
    page = E.TestE2EPath.page
    ev = staticmethod(E.TestE2EPath.ev)
    no_hscroll = E.TestE2EPath.no_hscroll

    def razbor(self, ctx, hits, page, n, name):
        """поддельный разбор: одна живая ссылка на посадочную; клик по ней, ожидание загрузки."""
        slug = page
        href = self.base + "/" + slug + "/" + QS[slug] % (n, n)
        html = '<!doctype html><meta charset="utf-8"><title>Разбор</title><p><a id="go" href="%s">Репетитор</a></p>' % href.replace("&", "&amp;")
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("mailto:*", lambda rt: rt.abort())
        pg.route("https://exam.podlevskikh.com/zadanie/**",
                 lambda rt: rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
        pg.goto("https://exam.podlevskikh.com/zadanie/%s/%d" % (slug, n))
        pg.click("#go")
        pg.wait_for_url(re.compile(r"/%s/\?" % slug))
        S.settle(pg)
        self.addCleanup(lambda: self.assertEqual(errs, [], name))
        return pg

    def check_landing(self, pg, vp, slug, n, rx, has_tile, name):
        hit = pg.locator(HIT_LI)
        self.assertGreaterEqual(hit.count(), 1, (name, slug, "нет li.ph-hit"))
        self.assertEqual(pg.locator("ol.program-weeks li.ph-hit").count(), 1, (name, slug, "ровно одна неделя"))
        first = hit.first
        self.assertRegex(first.inner_text(), rx, (name, slug))
        self.assertEqual(first.get_attribute("id"), "ph-week", (name, slug))
        badge = first.locator("span.ph-badge")
        self.assertEqual(badge.count(), 1, (name, slug))
        self.assertIn(str(n), badge.first.inner_text(), (name, slug))
        tiles = pg.locator("a.task-tile.ph-hit")
        if has_tile:
            tile = pg.locator('a.task-tile[data-hub-tile="%s-%d"]' % (slug, n))
            self.assertEqual(tile.count(), 1, (name, slug))
            self.assertIn("ph-hit", tile.get_attribute("class"), (name, slug))
            self.assertEqual(tiles.count(), 1, (name, slug, "подсвечена только плитка N"))
        else:
            self.assertEqual(tiles.count(), 0, (name, slug))
        # первой во врезке стоит кнопка к форме (cta14), второй — ссылка на неделю программы
        self.assertEqual(pg.locator("#task-arrival a.cta-arrival").first.get_attribute("href"), "#zayavka", (name, slug))
        cta = pg.locator("#task-arrival-program")
        self.assertEqual(cta.count(), 1, (name, slug))
        self.assertTrue(cta.first.get_attribute("href").endswith("#ph-week"), (name, cta.first.get_attribute("href")))
        self.assertIn(str(n), cta.first.inner_text(), (name, slug))
        self.no_hscroll(pg, vp, (name, slug))

    def submit_lead(self, pg, leads, name):
        if pg.is_visible("#zayavka-open"):
            pg.click("#zayavka-open")
        pg.locator("#zv-email").scroll_into_view_if_needed()
        pg.fill("#zv-email", "test@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_timeout(800)
        self.assertEqual(len(leads), 1, name)
        self.assertTrue(pg.is_visible("#zv-done"), name)
        return leads[0]

    def run_case(self, view, slug, n, rx, has_tile):
        name, vp, _ = view
        ctx, hits, leads = self.ctx(view)
        pg = self.razbor(ctx, hits, slug, n, name)
        self.check_landing(pg, vp, slug, n, rx, has_tile, name)
        lead = self.submit_lead(pg, leads, (name, slug))
        exam, subj = slug.split("-")
        self.assertEqual(lead.get("exam"), exam, (name, lead))
        self.assertEqual(lead.get("subject"), subj, (name, lead))
        self.assertEqual(lead.get("source_site"), "tutor/%s/t%d" % (slug, n), (name, lead))
        self.assertEqual(lead.get("utm_source"), "exam.podlevskikh.com", (name, lead))
        self.assertEqual(self.ev(hits, "lead-"), ["lead-exam-%s-z%d" % (slug, n)], (name, hits))

    def test_razbor_to_lead_mobile_all_exams(self):
        for slug, n, rx, tile in CASES:
            with self.subTest(slug=slug):
                self.run_case(MOBILE, slug, n, rx, tile)

    def test_razbor_to_lead_desktop_physics(self):
        slug, n, rx, tile = CASES[0]
        self.run_case(DESKTOP, slug, n, rx, tile)

    def test_ph_week_link_scrolls_to_highlighted_week(self):
        ctx, hits, _ = self.ctx(MOBILE)
        pg = self.razbor(ctx, hits, "ege-physics", 23, "mobile")
        pg.click("#task-arrival-program")
        pg.wait_for_timeout(500)
        self.assertTrue(pg.url.endswith("#ph-week"), pg.url)
        # прокрутка плавная: ждём результат по условию, а не паузой
        pg.wait_for_function("(function(){var r=document.getElementById('ph-week').getBoundingClientRect();"
                             "return r.bottom>0&&r.top<innerHeight})()", timeout=10000)

    def neg(self, path, name):
        ctx, hits, _ = self.ctx(MOBILE)
        pg = self.page(ctx, path, name)   # pageerror проверяется в cleanup
        self.assertEqual(pg.locator(".ph-hit").count(), 0, (path, "ложная подсветка"))
        self.assertEqual(pg.locator("#ph-week").count(), 0, path)
        self.no_hscroll(pg, MOBILE[1], path)
        return pg

    def test_no_params_no_highlight(self):
        for slug, *_ in CASES:
            self.neg("/%s/" % slug, "noparams-" + slug)

    def test_task_out_of_range_no_highlight(self):
        for slug, *_ in CASES:
            exam, subj = slug.split("-")
            self.neg("/%s/?utm_source=exam.podlevskikh.com&exam=%s&subject=%s&task=99&source=exam" % (slug, exam, subj),
                     "task99-" + slug)

    def test_foreign_exam_no_highlight(self):
        """ссылка про ОГЭ математику №15 на странице ЕГЭ физики: подсвечивать нечего"""
        self.neg("/ege-physics/" + QS["oge-math"] % (15, 15), "foreign")


if __name__ == "__main__":
    unittest.main()
