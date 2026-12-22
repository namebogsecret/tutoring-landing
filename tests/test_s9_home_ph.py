# -*- coding: utf-8 -*-
"""S9 22.12 регресс (найден живым смоуком test_s9_funnel_smoke_live): кнопка «к репетитору» с хаба ошибок physics
ведёт на ГЛАВНУЮ tutor (/?subject=physics&exam=ege-oge&source=physics-mistakes-hub). Главная ведётся руками и не
подключала ai-task-paste.js → метка пути tpPathSrc не записывалась → человек уходил с главной на посадочную, и заявка
становилась «без источника». Теперь главная пишет tpPathSrc в том же формате «src|время|exam|task|from» и через те же
закрытые списки, что leadAttrib() в assets/ai-task-paste.js. Локальный сервер, наружу ничего не уходит."""
import os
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

HUB = "/?subject=physics&exam=ege-oge&source=physics-mistakes-hub&utm_source=physics.podlevskikh.com&utm_medium=exam-entry"


class TestHomePh(E.TestE2EPath):
    def tp(self, pg):
        return pg.evaluate("() => localStorage.getItem('tpPathSrc') || ''").split("|")

    def test_home_records_source_mark(self):
        for view in E.VIEWS:
            with self.subTest(view=view[0]):
                ctx, hits, leads = self.ctx(view)
                pg = self.page(ctx, HUB, "home-" + view[0])
                tp = self.tp(pg)
                self.assertEqual(tp[0], "physics", tp)
                self.assertEqual(tp[2:4], ["", ""], tp)          # exam=ege-oge — не из закрытого списка, номера нет
                self.assertEqual(tp[4], "physics-mistakes-hub", tp)
                self.no_hscroll(pg, view[1], view[0])

    def test_home_then_landing_lead_keeps_source(self):
        """Главная с меткой → посадочная без параметров → скрытые поля формы несут источник с главной."""
        ctx, hits, leads = self.ctx(E.VIEWS[0])
        self.page(ctx, HUB, "home")
        pg = self.page(ctx, "/ege-physics/", "landing")
        pg.locator("#task-intake").scroll_into_view_if_needed()
        self.assertEqual(pg.input_value('#task-intake input[name="lead_src"]'), "physics")
        self.assertEqual(pg.input_value('#task-intake input[name="lead_exam"]'), "ege-physics")

    def test_home_exam_task_from_link(self):
        ctx, hits, leads = self.ctx(E.VIEWS[0])
        pg = self.page(ctx, "/?exam=oge&subject=math&task=20&source=calc-home", "home-calc")
        self.assertEqual(self.tp(pg)[:1] + self.tp(pg)[2:], ["calc", "oge-math", "20", "calc-home"])

    def test_home_garbage_or_no_mark_writes_nothing(self):
        for q in ("/", "/?source=evil.example", "/?source=%3Cscript%3E&task=999&exam=x", "/?utm_source=google"):
            with self.subTest(q=q):
                ctx, hits, leads = self.ctx(E.VIEWS[0])
                pg = self.page(ctx, q, "home-garbage")
                self.assertEqual(self.tp(pg), [""], q)


# родительские e2e-тесты уже гоняются в test_s9_e2e_path — здесь не дублируем
for _n in [n for n in dir(E.TestE2EPath) if n.startswith("test_")]:
    if _n not in TestHomePh.__dict__:
        setattr(TestHomePh, _n, None)

if __name__ == "__main__":
    unittest.main()
