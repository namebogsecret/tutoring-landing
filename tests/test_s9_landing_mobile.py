# -*- coding: utf-8 -*-
"""S9 19.12: мобильный первый рендер посадочных «репетитор по экзамену» (360×800).
Статика: шрифты не блокируют рендер (preload css + woff2, swap), site.js defer,
.reveal видим сразу; страницы вне посадочных не тронуты. E2E: заполнение и отправка формы по ссылкам
с source=physics|exam|calc, событие cta-book-task-intake-mail-* уходит один раз, без JS-ошибок и без горизонтального скролла."""
import glob
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREFIX = ("ege-physics", "oge-physics", "ege-math", "oge-math", "ege-informatics", "exam-prep-online")


def landings():
    fs = []
    for p in PREFIX:
        fs += glob.glob(os.path.join(HERE, p, "**", "index.html"), recursive=True)
    return [(f, open(f, encoding="utf-8").read()) for f in sorted(fs)]


class TestStatic(unittest.TestCase):
    def test_landings_fast_first_render(self):
        pages = landings()
        self.assertGreaterEqual(len(pages), 40)
        for f, h in pages:
            self.assertIn('rel="preload" as="style"', h, f)
            self.assertIn("display=swap", h, f)
            self.assertEqual(h.count('rel="preload" as="font"'), 3, f)   # woff2 параллельно CSS → без CLS от поздней подмены
            self.assertEqual(h.count('<script src="/assets/site.js" defer></script>'), 1, f)
            # site.js (window.pdlCta) раньше ai-task-paste.js / zayavka.js: иначе path-* события теряются
            i = h.index('<script src="/assets/site.js" defer>')
            for js in ("ai-task-paste.js", "zayavka.js"):
                if js in h:
                    self.assertLess(i, h.index("/assets/" + js), f)
            self.assertIn(".reveal{opacity:1;transform:none;transition:none}", h, f)
            self.assertNotIn("top-cta", h, f)   # шапочная CTA — только answers

    def test_other_pages_untouched(self):
        h = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
        self.assertNotIn('rel="preload" as="style"', h)


try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    P = None


@unittest.skipIf(P is None, "playwright не установлен")
class TestE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def run_case(self, path, source):
        hits, errs = [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        P.S.settle(pg)
        self.assertEqual(pg.evaluate("getComputedStyle(document.querySelector('.lead')).opacity"), "1")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)
        pg.fill("#task-intake textarea", "условие задачи")
        href0 = pg.get_attribute("#task-mail", "href")
        self.assertIn("Источник: " + source, __import__("urllib.parse").parse.unquote(href0))
        del hits[:]
        pg.click("#task-mail")
        pg.wait_for_timeout(400)
        book = [h for h in hits if "/cta-book-" in h]
        self.assertEqual(len(book), 1, hits)
        self.assertRegex(book[0], r"/cta-book-task-intake-mail-")
        self.assertEqual(errs, [], path)

    def test_ege_physics_from_physics(self):
        self.run_case("/ege-physics/?exam=ege&subject=physics&task=24&source=physics", "physics")

    def test_oge_math_from_calc(self):
        self.run_case("/oge-math/?exam=oge&subject=math&task=15&source=calc", "calc")

    def test_ege_informatics_from_exam(self):
        self.run_case("/ege-informatics/?exam=ege&subject=informatics&task=7&source=exam", "exam")


if __name__ == "__main__":
    unittest.main()
