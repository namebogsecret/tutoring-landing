# -*- coding: utf-8 -*-
"""S9: сквозной счётчик пути «врезка → Программа по неделям → форма» по source (physics/exam/calc/python).
События path-arrival-<src>, path-program-<src>, path-form-<src>: каждое один раз на визит (30 мин, localStorage) (регресс на двойной счёт),
без текста задачи и ПДн в пути события. Chromium обязателен (venv ~/.venv/playwright)."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

PATH_RE = re.compile(r"/cta-path-(arrival|program|link|form)-(physics|exam|calc|python)$")


class TestPathCounter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open_hits(self, path, ctx=None):
        hits = []
        ctx = ctx or P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.goto(self.base + path)
        P.S.settle(pg)
        return pg, hits, ctx

    @staticmethod
    def paths(hits):
        return [h.split("/cta-", 1)[1] for h in hits if PATH_RE.search(h)]

    def test_arrival_counted_once_per_source(self):
        for src in ("physics", "exam", "calc", "python"):
            pg, hits, _ = self.open_hits("/ege-physics/?exam=ege&subject=physics&task=24&source=%s" % src)
            self.assertEqual(self.paths(hits), ["path-arrival-" + src], src)

    def test_no_count_without_note(self):
        for q in ("", "?task=7", "?task=7&source=evil.example", "?source=evil-physics.example"):
            pg, hits, _ = self.open_hits("/ege-physics/" + q)
            self.assertEqual(self.paths(hits), [], q)

    def test_arrival_from_site_home_without_task(self):
        """Реальные ссылки physics (source=physics-home|physics-hub, без task) тоже дают path-arrival-physics и путь дальше."""
        for src in ("physics-home", "physics-hub", "physics"):
            pg, hits, _ = self.open_hits("/ege-physics/?utm_source=physics.podlevskikh.com&exam=ege&source=" + src)
            self.assertEqual(self.paths(hits), ["path-arrival-physics"], src)
            pg.click("#task-arrival-program")
            P.S.settle(pg)
            self.assertEqual(self.paths(hits), ["path-arrival-physics", "path-program-physics"], src)

    def test_form_button_counts_path_link_once(self):
        """24.12: кнопка «Разобрать это задание со мной» → #zayavka даёт path-link-<src> один раз (шаг между приходом и формой)."""
        pg, hits, _ = self.open_hits("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        for _ in range(3):
            pg.click("#task-arrival-form")
            pg.wait_for_timeout(150)
        self.assertEqual(self.paths(hits), ["path-arrival-physics", "path-link-physics"])
        self.assertEqual([h for h in hits if "/cta-" in h and not PATH_RE.search(h)], [])

    def test_reload_does_not_double_count(self):
        pg, hits, _ = self.open_hits("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        pg.reload()
        P.S.settle(pg)
        self.assertEqual(self.paths(hits), ["path-arrival-physics"])

    def test_double_click_program_counts_once_and_site_js_adds_nothing(self):
        pg, hits, _ = self.open_hits("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        for _ in range(3):
            pg.click("#task-arrival-program")
            pg.wait_for_timeout(200)
        pg.click("#task-arrival-program", button="middle")
        pg.wait_for_timeout(300)
        self.assertEqual(self.paths(hits), ["path-arrival-physics", "path-program-physics"])  # средняя кнопка открыла вторую вкладку: врезка там не задвоилась
        # ни одного лишнего cta-* (в т.ч. от общего обработчика site.js) на ссылку врезки
        self.assertEqual([h for h in hits if "/cta-" in h and not PATH_RE.search(h)], [])

    def test_form_mail_and_copy_count_form_once(self):
        pg, hits, _ = self.open_hits("/ege-physics/?exam=ege&subject=physics&task=24&source=calc")
        pg.fill("#task-intake textarea", "условие задачи про маятник")
        pg.evaluate("document.getElementById('task-mail').addEventListener('click', e => e.preventDefault(), true)")
        pg.click("#task-mail")
        pg.click("#task-mail")
        pg.click("#task-copy")
        pg.wait_for_timeout(300)
        self.assertEqual(self.paths(hits), ["path-arrival-calc", "path-form-calc"])
        self.assertTrue(all("маятник" not in h and "условие" not in h for h in hits))

    def test_full_path_across_pages_keeps_source(self):
        """врезка на хабе → клик на лендинг → форма там: источник держится в сессии, каждый шаг один раз."""
        hits = []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.goto(self.base + "/exam-prep-online/?exam=ege&subject=physics&task=24&source=exam")
        P.S.settle(pg)
        pg.click("#task-arrival-program")
        pg.wait_for_url("**/ege-physics/#programma")
        P.S.settle(pg)
        pg.fill("#task-intake textarea", "условие")
        pg.evaluate("document.getElementById('task-mail').addEventListener('click', e => e.preventDefault(), true)")
        pg.click("#task-mail")
        pg.wait_for_timeout(300)
        self.assertEqual(self.paths(hits), ["path-arrival-exam", "path-program-exam", "path-form-exam"])

    def test_form_without_arrival_not_counted(self):
        pg, hits, _ = self.open_hits("/ege-physics/")
        pg.fill("#task-intake textarea", "условие")
        pg.evaluate("document.getElementById('task-mail').addEventListener('click', e => e.preventDefault(), true)")
        pg.click("#task-mail")
        pg.wait_for_timeout(300)
        self.assertEqual(self.paths(hits), [])

    def test_forged_session_source_ignored(self):
        ctx = None
        hits = []
        ctx = P.S.context(self.browser, self.base, hits, init="localStorage.setItem('tpPathSrc','evil<x>|'+Date.now());")
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.goto(self.base + "/ege-physics/")
        P.S.settle(pg)
        pg.fill("#task-intake textarea", "условие")
        pg.evaluate("document.getElementById('task-mail').addEventListener('click', e => e.preventDefault(), true)")
        pg.click("#task-mail")
        pg.wait_for_timeout(300)
        self.assertEqual(self.paths(hits), [])


if __name__ == "__main__":
    unittest.main()
