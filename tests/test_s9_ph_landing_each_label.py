# -*- coding: utf-8 -*-
"""S9 23.12: посадочная tutor по ph-метке КАЖДОГО сайта-источника (exam, physics, python, calc).

Контракт (одна строка на метку, ссылка в том виде, в каком её ставит сайт-источник):
  1) врезка #task-arrival: «Вы с разбора задания N <ЕГЭ|ОГЭ> по <предмету> на <сайт>»;
  2) форма #task-intake: в select #task-exam подставлен предмет из метки, в #task-number — N
     (страница-хаб /exam-prep-online/ своего предмета не имеет: предмет берётся ТОЛЬКО из метки);
  3) событие прихода в GoatCounter: ровно одно cta-path-arrival-<src> (cta30-путь по источнику).
Регресс: метка любого из 4 сайтов, потерявшая врезку, предмет или событие, краснеет отдельно.
Chromium обязателен (venv ~/.venv/playwright); ожидание событий — по условию, без фиксированных пауз."""
import os
import re
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_prefill as P  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

ARRIVAL_RE = re.compile(r"/cta-path-arrival-([a-z]+)$")

# (метка, путь+query как у ссылки сайта-источника, текст врезки, предмет в select, N)
LABELS = (
    ("exam",
     "/exam-prep-online/?exam=ege&subject=informatics&task=5&source=exam"
     "&utm_source=exam.podlevskikh.com&utm_medium=zadanie&utm_content=zadanie-5",
     "Вы с разбора задания 5 ЕГЭ по информатике на exam.podlevskikh.com", "ЕГЭ информатика", 5),
    ("physics",
     "/exam-prep-online/?exam=ege&subject=physics&task=24&source=physics"
     "&utm_source=physics.podlevskikh.com&utm_medium=trainer",
     "Вы с разбора задания 24 ЕГЭ по физике на physics.podlevskikh.com", "ЕГЭ физика", 24),
    ("python",  # python.podlevskikh.com ставит exam=inf (= ЕГЭ информатика) без subject
     "/exam-prep-online/?exam=inf&task=8&source=python&utm_source=python.podlevskikh.com",
     "Вы с разбора задания 8 ЕГЭ по информатике на python.podlevskikh.com", "ЕГЭ информатика", 8),
    ("calc",  # calc ставит source=calc.podlevskikh.com (полный хост)
     "/exam-prep-online/?utm_source=calc.podlevskikh.com&utm_medium=entry&exam=oge&subject=math"
     "&task=15&source=calc.podlevskikh.com",
     "Вы с разбора задания 15 ОГЭ по математике на calc.podlevskikh.com", "ОГЭ математика", 15),
)


class TestPhLandingEachLabel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def arrivals(self, hits):
        return [m.group(1) for m in (ARRIVAL_RE.search(h) for h in hits) if m]

    def wait_arrivals(self, hits, n=1, timeout=8.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end and len(self.arrivals(hits)) < n:
            time.sleep(0.1)
        return self.arrivals(hits)

    def check_label(self, src, path, note, subject, num):
        hits, errs = [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        pg.wait_for_selector("#task-arrival", timeout=15000)
        pg.wait_for_selector("#task-exam", timeout=15000)
        self.assertIn(note, pg.inner_text("#task-arrival"), src)
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), subject, src)
        self.assertEqual(pg.input_value("#task-number"), str(num), src)
        self.assertEqual(self.wait_arrivals(hits), [src], src)
        self.assertEqual(errs, [], src)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, src)

    def test_exam(self):
        self.check_label(*LABELS[0])

    def test_physics(self):
        self.check_label(*LABELS[1])

    def test_python(self):
        self.check_label(*LABELS[2])

    def test_calc(self):
        self.check_label(*LABELS[3])

    def test_labels_cover_all_four_sources(self):
        self.assertEqual(sorted(x[0] for x in LABELS), ["calc", "exam", "physics", "python"])


if __name__ == "__main__":
    unittest.main()
