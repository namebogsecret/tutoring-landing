# -*- coding: utf-8 -*-
"""S9 21.12: путь «справочник exam „задание N“ (ЕГЭ информатика 1–27, ОГЭ математика 1–25) → tutor → форма» на 360×800.
Вход — ровно та ссылка, которую ставит кнопка «Репетитор по заданию N» на exam.podlevskikh.com/zadanie/<экзамен>/<N>
(server/zadanie.py::_tutor_line, регресс там: tests/test_zadanie_tutor_all.py): utm канона + exam/subject/task/source=exam.
Проверяем: врезка прихода и событие path-arrival-exam; форма #task-intake предзаполнена экзаменом и номером; скрытые
поля несут ph пути (lead_src=exam, lead_exam=ege-informatics|oge-math, lead_task=N) — это то, что воронка режет как
exam-inf / oge-math; отправка (mailto, перехвачено) даёт lead-exam-<экзамен>-zN и path-form-exam ровно по разу.
Наружу ничего не уходит (POST /lead и mailto перехвачены). Chromium обязателен (venv ~/.venv/playwright)."""
import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_e2e_path as E  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

MOBILE = E.VIEWS[0]
assert MOBILE[1] == {"width": 360, "height": 800}


def exam_link(exam_id, n):
    """Ссылка кнопки exam (копия контракта _tutor_line: utm_campaign/utm_content + _tutor_contract)."""
    e, s = exam_id.split("-")
    camp = {"ege-informatics": "zadanie-informatics", "oge-math": "zadanie-oge-math"}[exam_id]
    q = [("utm_source", "exam.podlevskikh.com"), ("utm_medium", "zadanie"), ("utm_campaign", camp),
         ("utm_content", ("oge-" if e == "oge" else "") + "zadanie-%d" % n),
         ("exam", e), ("subject", s), ("task", str(n)), ("source", "exam")]
    return "/%s/?%s" % (exam_id, urllib.parse.urlencode(q))


CASES = [("ege-informatics", n) for n in (1, 13, 27)] + [("oge-math", n) for n in (1, 20, 25)]


class TestExamInfOgeMathPath(E.TestE2EPath):
    def run_exam_path(self, exam_id, n):
        name, vp, _ = MOBILE
        ctx, hits, _ = self.ctx(MOBILE)
        pg = self.page(ctx, exam_link(exam_id, n), name)
        where = (exam_id, n)
        self.assertTrue(pg.is_visible("#task-arrival"), where)
        self.assertIn("exam.podlevskikh.com", pg.inner_text("#task-arrival"), where)
        self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-exam"], where)
        self.no_hscroll(pg, vp, where)
        pg.locator("#task-intake").scroll_into_view_if_needed()
        self.assertTrue(pg.is_visible("#task-intake"), where)
        self.assertEqual(pg.input_value("#task-number"), str(n), where)
        self.assertEqual(pg.input_value("#task-exam"), exam_id, where)
        hidden = {k: pg.input_value('#task-intake input[name="%s"]' % k) for k in ("lead_src", "lead_exam", "lead_task")}
        self.assertEqual(hidden, {"lead_src": "exam", "lead_exam": exam_id, "lead_task": str(n)}, where)
        pg.fill("#task-intake textarea", "Не понимаю, как решать это задание: проверьте мой ход решения.")
        pg.locator("#task-mail").scroll_into_view_if_needed()
        pg.click("#task-mail")
        pg.wait_for_timeout(600)
        body = urllib.parse.parse_qs(urllib.parse.urlsplit(pg.get_attribute("#task-mail", "href")).query).get("body", [""])[0]
        self.assertIn("№%d" % n, body, where)
        self.assertIn("Источник: exam.podlevskikh.com", body, where)
        self.assertEqual(self.ev(hits, "path-form"), ["path-form-exam"], where)
        self.assertEqual(self.ev(hits, "lead-"), ["lead-exam-%s-z%d" % (exam_id, n)], where)
        self.no_hscroll(pg, vp, (where, "после формы"))

    def test_exam_zadanie_to_tutor_form_mobile(self):
        for exam_id, n in CASES:
            with self.subTest(exam=exam_id, n=n):
                self.run_exam_path(exam_id, n)


# унаследованные сценарии test_s9_e2e_path здесь не повторяем — их гоняет свой файл
for _k in [k for k in vars(E.TestE2EPath) if k.startswith("test_")]:
    setattr(TestExamInfOgeMathPath, _k, None)

if __name__ == "__main__":
    unittest.main()
