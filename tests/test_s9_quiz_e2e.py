# -*- coding: utf-8 -*-
"""S9 17.12: «Какое задание тянет баллы вниз» (/diagnostika-zadaniy/) в браузере 360×800.
По каждому из пяти экзаменов: предвыбор ?exam=, прохождение, итог (до 3 слабых заданий по весу), href ссылок, события GoatCounter
(старт/финиш/клик), клик по ссылке → на целевой странице предзаполнено поле «Номер задания» и источник quiz.
Без горизонтального скролла, цели нажатия ≥44px, 0 JS-ошибок. Chromium обязателен (venv ~/.venv/playwright);
под системным python3 (deploy.sh) — SKIP с кодом 0."""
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
sys.path.insert(0, P.ROOT)
import quiz_weak as Z  # noqa: E402

PATH = "/diagnostika-zadaniy/"
LABEL = {"ege-physics": "ЕГЭ физика", "ege-math": "ЕГЭ математика", "ege-informatics": "ЕГЭ информатика",
         "oge-physics": "ОГЭ физика", "oge-math": "ОГЭ математика"}


class TestQuizE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path):
        hits, errs = [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        P.S.settle(pg)
        pg.errs = errs
        return pg, hits

    def events(self, hits):
        return [h.split("/", 1)[1] for h in hits if "/cta-" in h]   # "127.0.0.1:port/cta-x" → "cta-x"

    def answer(self, pg, code, values):
        """values[i] ∈ {0,1,2} для i-го вопроса экзамена; клик по подписи (как палец)."""
        for i, v in enumerate(values):
            pg.click('label.quiz-opt:has(input[name="q-%s-%d"][value="%d"])' % (code, i, v))

    def test_preselect_and_default_state(self):
        for code in Z.DEFAULT_ORDER:
            pg, hits = self.open("%s?exam=%s" % (PATH, code))
            self.assertEqual(pg.eval_on_selector('input[name="quiz-exam"]:checked', "e=>e.value"), code)
            self.assertEqual(pg.locator(".quiz-exam:visible").count(), 1, code)
            self.assertEqual(pg.locator(".quiz-exam:visible .quiz-q").count(), len(Z.QUESTIONS[code]), code)
            self.assertTrue(pg.is_disabled(".quiz-exam:visible .quiz-show"))
            self.assertEqual(pg.errs, [])
            self.assertEqual(self.events(hits), [], "загрузка событий не шлёт")
        pg, _ = self.open(PATH)
        self.assertEqual(pg.locator(".quiz-exam:visible").count(), 0)
        pg, _ = self.open(PATH + "?exam=%3Cb%3Ex")   # мусор в exam игнорируется
        self.assertEqual(pg.locator(".quiz-exam:visible").count(), 0)
        self.assertEqual(pg.errs, [])

    def test_full_run_every_exam(self):
        for code in Z.DEFAULT_ORDER:
            qs = Z.QUESTIONS[code]
            pg, hits = self.open("%s?exam=%s" % (PATH, code))
            vals = [0] * len(qs)
            vals[0], vals[-1] = 1, 2          # первый «путаюсь», последний «пропускаю»
            self.answer(pg, code, vals)
            self.assertFalse(pg.is_disabled(".quiz-exam:visible .quiz-show"), code)
            pg.click(".quiz-exam:visible .quiz-show")
            res = pg.locator("#quiz-result")
            self.assertTrue(res.is_visible(), code)
            self.assertEqual(res.locator("h2").inner_text(), "Ваши слабые задания")
            items = res.locator(".quiz-weak-item")
            self.assertEqual(items.count(), 2, code)
            # ранжирование: потеря = вес × (1 или 2); у последнего и вес больше, и множитель 2
            first, last = qs[0], qs[-1]
            exp = sorted([(first["w"] * 1, -0, first), (last["w"] * 2, 0, last)], key=lambda t: -t[0])
            for k, (_, _, q) in enumerate(exp):
                it = items.nth(k)
                self.assertEqual(it.locator("h3").inner_text(), "Задания " + Z.nums(q["tasks"])[1:], code)
                a = it.locator("a.cta-quiz")
                self.assertEqual(a.inner_text().strip(), "Репетитор по заданию %d →" % q["link"])
                self.assertEqual(a.get_attribute("href"), Z.link_of(code, q["link"]))
                self.assertEqual(a.get_attribute("data-tutor-src"), "quiz-%s-%d" % (code, q["link"]))
                self.assertGreaterEqual(a.bounding_box()["height"], 44)
            self.assertEqual(pg.errs, [], code)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, code)
            ev = self.events(hits)
            self.assertEqual(ev.count("cta-quiz-weak-start-" + code), 1, ev)
            self.assertEqual(ev.count("cta-quiz-weak-finish-" + code), 1, ev)

    def test_top3_by_weight(self):
        code = "ege-physics"
        qs = Z.QUESTIONS[code]
        pg, _ = self.open("%s?exam=%s" % (PATH, code))
        vals = [0] * len(qs)
        vals[0], vals[1], vals[2], vals[7] = 2, 1, 1, 1      # потери: 4, 6, 6, 10
        self.answer(pg, code, vals)
        pg.click(".quiz-exam:visible .quiz-show")
        got = [pg.locator("#quiz-result .quiz-weak-item h3").nth(i).inner_text() for i in range(3)]
        self.assertEqual(pg.locator("#quiz-result .quiz-weak-item").count(), 3)
        self.assertEqual(got, ["Задания 24–26", "Задания 3–6", "Задания 7–10"])

    def test_all_confident_is_honest(self):
        code = "oge-math"
        pg, hits = self.open("%s?exam=%s" % (PATH, code))
        self.answer(pg, code, [0] * len(Z.QUESTIONS[code]))
        pg.click(".quiz-exam:visible .quiz-show")
        self.assertEqual(pg.locator("#quiz-result .quiz-weak-item").count(), 0)
        self.assertIn("ни один блок заданий не выглядит слабым", pg.inner_text("#quiz-result"))
        a = pg.locator("#quiz-result a.cta-quiz")
        self.assertEqual(a.get_attribute("href"), "/oge-math/#zayavka")
        a.click()
        pg.wait_for_timeout(800)
        self.assertIn("cta-to-tutor-quiz-oge-math-all", self.events(hits))
        self.assertEqual(pg.errs, [])

    def test_start_not_double_counted_on_exam_switch(self):
        pg, hits = self.open(PATH)
        pg.click('label.quiz-exam-opt:has(input[value="ege-physics"])')
        self.assertEqual(self.events(hits), [], "выбор экзамена старт не считает")
        self.answer(pg, "ege-physics", [0, 0])
        pg.click('label.quiz-exam-opt:has(input[value="ege-math"])')
        pg.click('label.quiz-exam-opt:has(input[value="ege-physics"])')
        self.answer(pg, "ege-physics", [1, 1])        # меняем уже отвеченные
        pg.click('label.quiz-exam-opt:has(input[value="ege-math"])')
        self.answer(pg, "ege-math", [0])
        for _ in range(80):        # событие асинхронное: ждём по условию, а не фиксированно (флак гейта 23.12 под -n 4)
            ev = self.events(hits)
            if "cta-quiz-weak-start-ege-physics" in ev and "cta-quiz-weak-start-ege-math" in ev:
                break
            pg.wait_for_timeout(100)
        pg.wait_for_timeout(300)   # окно, в котором проявился бы ДУБЛЬ старта
        ev = self.events(hits)
        self.assertEqual(ev.count("cta-quiz-weak-start-ege-physics"), 1, ev)
        self.assertEqual(ev.count("cta-quiz-weak-start-ege-math"), 1, ev)
        self.assertEqual(pg.errs, [])

    def test_answers_change_after_result_recalculates(self):
        code = "ege-informatics"
        qs = Z.QUESTIONS[code]
        pg, hits = self.open("%s?exam=%s" % (PATH, code))
        vals = [0] * len(qs)
        vals[3] = 1
        self.answer(pg, code, vals)
        pg.click(".quiz-exam:visible .quiz-show")
        self.assertEqual(pg.locator("#quiz-result .quiz-weak-item h3").first.inner_text(), "Задания " + Z.nums(qs[3]["tasks"])[1:])
        self.answer(pg, code, [0, 0, 0, 0, 0, 0, 0, 2])
        self.assertEqual(pg.locator("#quiz-result .quiz-weak-item h3").first.inner_text(), "Задания 26–27")
        self.assertEqual(self.events(hits).count("cta-quiz-weak-finish-" + code), 1)

    def test_link_click_event_and_prefill_on_target(self):
        for code in Z.DEFAULT_ORDER:
            qs = Z.QUESTIONS[code]
            pg, hits = self.open("%s?exam=%s" % (PATH, code))
            vals = [0] * len(qs)
            vals[-1] = 2                                  # слабым выйдет последний блок
            self.answer(pg, code, vals)
            pg.click(".quiz-exam:visible .quiz-show")
            n = qs[-1]["link"]
            pg.click("#quiz-result a.cta-quiz")
            pg.wait_for_url(lambda u: "source=quiz" in u and "/diagnostika" not in u, wait_until="domcontentloaded", timeout=90000)
            pg.wait_for_selector("#task-number", state="attached", timeout=90000)
            P.S.settle(pg)
            want = "cta-to-tutor-quiz-%s-%d" % (code, n)
            for _ in range(80):    # событие клика асинхронное — ждём по условию (флак gate4 23.12 под -n 4)
                if want in self.events(hits):
                    break
                pg.wait_for_timeout(100)
            self.assertIn(want, self.events(hits))
            self.assertEqual(pg.errs, [], code)
            self.assertEqual(pg.input_value("#task-number"), str(n), code)
            self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent"), LABEL[code], code)
            href = pg.get_attribute("#task-mail", "href")
            body = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]
            self.assertIn("Источник: quiz", body, code)
            self.assertIn("№%d" % n, body)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, code)
            self.assertEqual(urllib.parse.urlsplit(pg.url).path, urllib.parse.urlsplit(Z.link_of(code, n)).path)

    def test_tap_targets_and_no_overflow(self):
        pg, _ = self.open(PATH)
        for sel in ("label.quiz-exam-opt",):
            for h in pg.eval_on_selector_all(sel, "els=>els.map(e=>e.getBoundingClientRect().height)"):
                self.assertGreaterEqual(h, 44, sel)
        for code in Z.DEFAULT_ORDER:
            pg.click('label.quiz-exam-opt:has(input[value="%s"])' % code)
            hs = pg.eval_on_selector_all(".quiz-exam:visible label.quiz-opt", "els=>els.map(e=>e.getBoundingClientRect().height)")
            self.assertTrue(hs)
            for h in hs:
                self.assertGreaterEqual(h, 44, code)
            self.assertGreaterEqual(pg.eval_on_selector(".quiz-exam:visible .quiz-show", "e=>e.getBoundingClientRect().height"), 44)
            self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, code)
        self.assertEqual(pg.errs, [])

    def test_hub_link_leads_to_quiz_with_exam(self):
        for code in Z.DEFAULT_ORDER:
            pg, _ = self.open("/%s/" % code)
            a = pg.locator("p.diag-link a")
            self.assertEqual(a.count(), 1, code)
            self.assertGreaterEqual(a.bounding_box()["height"], 44, code)
            a.click()
            pg.wait_for_url(lambda u: "/diagnostika" in u, wait_until="domcontentloaded", timeout=90000)
            pg.wait_for_selector(".quiz-weak:not([hidden])", state="attached", timeout=90000)
            P.S.settle(pg)
            self.assertEqual(pg.eval_on_selector('input[name="quiz-exam"]:checked', "e=>e.value"), code)
            self.assertEqual(pg.errs, [], code)


if __name__ == "__main__":
    unittest.main()
