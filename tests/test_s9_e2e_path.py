# -*- coding: utf-8 -*-
"""S9: сквозной путь живого человека «хаб экзамена → посадочная „задание N“ → форма с предзаполнением → отправка»
на 360×800 и на десктопе 1280×800. Пришёл со ссылки сайта-источника (physics/exam/calc/python) с параметрами
source/exam/subject/task, дальше ходит по сайту БЕЗ параметров в адресе. Проверяем, что атрибуция (источник, экзамен,
номер) доезжает до заявки и что счётчик пути даёт ровно: path-arrival → (клик) → path-form + lead-<src>-<exam>-z<N>.
Отправка — в тестовом режиме: POST на exam.podlevskikh.com/lead перехвачен (наружу ничего не уходит), письмо mailto
не открывается (навигация на mailto: гасится). Chromium обязателен (venv ~/.venv/playwright)."""
import json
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

S = P.S
VIEWS = (("mobile", {"width": 360, "height": 800}, True), ("desktop", {"width": 1280, "height": 800}, False))
DESKTOP_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


class TestE2EPath(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def ctx(self, view):
        name, vp, mobile = view
        hits, leads = [], []
        ctx = S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        if not mobile:
            ctx.close()
            ctx = self.browser.new_context(viewport=vp, user_agent=DESKTOP_UA)
            self.addCleanup(ctx.close)
            host = urllib.parse.urlsplit(self.base).hostname

            def route(rt):
                u = urllib.parse.urlsplit(rt.request.url)
                if u.hostname == "stats.podlevskikh.com":
                    if u.path in S.STATIC and rt.request.method == "GET":
                        return rt.fulfill(status=200, content_type="application/javascript", body=S._static(rt.request.url.split("?")[0]))
                    p = urllib.parse.parse_qs(u.query).get("p")
                    hits.append(p[0] if p else u.path)
                    return rt.fulfill(status=200, body="", headers={"Access-Control-Allow-Origin": "*"})
                if u.hostname in (host, "fonts.googleapis.com", "fonts.gstatic.com"):
                    return rt.fallback()   # шрифты — через tools/hermetic_net.py (кэш), не в сеть
                return rt.abort()
            ctx.route("**/*", route)
            ctx.add_init_script(S.STUB)

        def lead(rt):   # тестовый режим: заявка не уходит наружу
            if rt.request.method == "OPTIONS":
                return rt.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                                                       "Access-Control-Allow-Methods": "POST"})
            leads.append(json.loads(rt.request.post_data or "{}"))
            return rt.fulfill(status=200, body='{"ok":true}', content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})
        ctx.route("https://exam.podlevskikh.com/lead", lead)
        return ctx, hits, leads

    def page(self, ctx, path, name):
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("mailto:*", lambda rt: rt.abort())
        pg.goto(self.base + path)
        S.settle(pg)
        self.addCleanup(lambda: self.assertEqual(errs, [], name))
        return pg

    @staticmethod
    def ev(hits, prefix):
        # lead-sent-* (страница /spasibo/) — отдельное семейство событий, его проверяет test_s9_thanks
        return [e for e in (h.split("/cta-", 1)[1] for h in hits if "/cta-" in h)
                if e.startswith(prefix) and not (prefix == "lead-" and e.startswith("lead-sent-"))]

    def no_hscroll(self, pg, vp, where):
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), vp["width"], where)

    def run_task_path(self, view, src, exam, subj, task, entry):
        """хаб экзамена (с параметрами) → плитка «задание N» (без параметров) → форма → письмо."""
        name, vp, _ = view
        ctx, hits, _ = self.ctx(view)
        hub = "/%s-%s/" % (exam, subj)
        pg = self.page(ctx, hub + entry, name)
        self.assertTrue(pg.is_visible("#task-arrival"), (name, src))
        self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-" + src], name)
        self.no_hscroll(pg, vp, (name, "hub"))
        tile = 'a[href="%szadanie-%d/"]' % (hub, task)
        pg.locator(tile).first.scroll_into_view_if_needed()
        pg.click(tile)
        S.settle(pg)
        self.assertTrue(pg.url.endswith(hub + "zadanie-%d/" % task), pg.url)
        self.no_hscroll(pg, vp, (name, "landing"))
        # форма предзаполнена: экзамен и номер задания; скрытые поля несут источник с хаба
        self.assertIn("Репетитор по заданию %d" % task, pg.inner_text("#task-intake h3"))
        self.assertEqual(pg.input_value("#task-number"), str(task))
        self.assertEqual(pg.input_value("#task-exam"), "%s-%s" % (exam, subj))
        hidden = {n: pg.input_value('#task-intake input[name="%s"]' % n) for n in ("lead_src", "lead_exam", "lead_task")}
        self.assertEqual(hidden, {"lead_src": src, "lead_exam": "%s-%s" % (exam, subj), "lead_task": str(task)}, name)
        pg.fill("#task-intake textarea", "Тело брошено под углом 30° со скоростью 10 м/с. Найдите дальность.")
        pg.locator("#task-mail").scroll_into_view_if_needed()
        pg.click("#task-mail")
        pg.wait_for_timeout(600)
        body = urllib.parse.parse_qs(urllib.parse.urlsplit(pg.get_attribute("#task-mail", "href")).query).get("body", [""])[0]
        self.assertIn("№%d" % task, body)
        self.assertIn("Источник: %s.podlevskikh.com" % src, body)
        self.assertEqual(self.ev(hits, "path-form"), ["path-form-" + src], name)
        self.assertEqual(self.ev(hits, "lead-"), ["lead-%s-%s-%s-z%d" % (src, exam, subj, task)], name)
        self.assertEqual(len(self.ev(hits, "book-task-intake-mail")), 1, name)
        return hits

    def test_task_path_physics_both_views(self):
        for view in VIEWS:
            with self.subTest(view=view[0]):
                self.run_task_path(view, "physics", "ege", "physics", 24,
                                   "?utm_source=physics.podlevskikh.com&source=physics&exam=ege&subject=physics&task=24")

    def test_task_path_exam_and_calc_utm_content(self):
        """реальные ссылки источников: номер в utm_content=zadanie-N, а не task="""
        for view in VIEWS:
            with self.subTest(view=view[0], src="exam"):
                self.run_task_path(view, "exam", "oge", "physics", 7,
                                   "?utm_source=exam.podlevskikh.com&source=exam&utm_content=zadanie-7")
            with self.subTest(view=view[0], src="calc"):
                self.run_task_path(view, "calc", "ege", "math", 15,
                                   "?utm_source=calc.podlevskikh.com&source=calc-ege&utm_content=zadanie-15")

    def test_real_exam_plan_link_counts_arrival(self):
        """ссылка с exam.podlevskikh.com как она стоит в коде источника: только utm_source/utm_medium, без source/task"""
        for view in VIEWS:
            with self.subTest(view=view[0]):
                ctx, hits, _ = self.ctx(view)
                pg = self.page(ctx, "/ege-math/?utm_source=exam.podlevskikh.com&utm_medium=plan", view[0])
                self.assertTrue(pg.is_visible("#task-arrival"), view[0])
                self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-exam"], view[0])

    def test_zayavka_direct_without_path_has_no_lead_event(self):
        """без прихода с сайта-источника заявка не приписывается никому (нет lead-*, нет utm)"""
        ctx, hits, leads = self.ctx(VIEWS[0])
        pg = self.page(ctx, "/ege-physics/", "mobile")
        if pg.is_visible("#zayavka-open"):
            pg.click("#zayavka-open")
        pg.fill("#zv-email", "test@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_timeout(800)
        self.assertEqual(len(leads), 1)
        self.assertNotIn("utm_source", leads[0])
        self.assertEqual(leads[0]["source_site"], "tutor/ege-physics")
        self.assertEqual(self.ev(hits, "lead-"), [])

    def test_zayavka_on_hub_keeps_source_after_landing(self):
        """хаб (с параметрами) → посадочная → назад на хаб без параметров → заявка через #zayavka: источник в заявке."""
        for view in VIEWS:
            with self.subTest(view=view[0]):
                name, vp, _ = view
                ctx, hits, leads = self.ctx(view)
                pg = self.page(ctx, "/ege-physics/?source=physics&exam=ege&subject=physics&task=24", name)
                pg.click('a[href="/ege-physics/zadanie-24/"]')
                S.settle(pg)
                pg.goto(self.base + "/ege-physics/")
                S.settle(pg)
                if pg.is_visible("#zayavka-open"):
                    pg.click("#zayavka-open")
                pg.locator("#zv-email").scroll_into_view_if_needed()
                pg.fill("#zv-email", "test@example.com")
                pg.check("#zv-consent")
                pg.click("#zv-send")
                pg.wait_for_timeout(800)
                self.assertEqual(len(leads), 1, name)
                self.assertTrue(pg.is_visible("#zv-done"), name)
                self.assertEqual(leads[0].get("utm_source"), "physics.podlevskikh.com", (name, leads[0]))
                self.assertEqual(leads[0].get("source_site"), "tutor/ege-physics/t24", (name, leads[0]))
                self.assertEqual(self.ev(hits, "zayavka-send"), ["zayavka-send-ege-physics"], name)
                self.assertEqual(self.ev(hits, "lead-"), ["lead-physics-ege-physics-z24"], name)


if __name__ == "__main__":
    unittest.main()
