# -*- coding: utf-8 -*-
"""S9 хаб «Репетитор по экзамену» в браузере 360×800: параметры сохраняются через хаб, событие cta-exam-hub-<KEY>,
referrer *.podlevskikh.com -> utm_source/utm_medium=referral, форма #task-intake одинакова при заходе через хаб и напрямую.
Chromium обязателен (venv ~/.venv/playwright); под системным python3 (deploy.sh) — SKIP с кодом 0."""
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

HUB = "/repetitor-po-ekzamenu/"
KEYS = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics"]
SEL = 'a.exam-hub-choice[data-exam-hub="%s"]'


def q(url):
    return urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, keep_blank_values=True)


class TestExamHub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path, referer=None):
        hits, errs = [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        if referer:
            pg.goto(self.base + path, referer=referer)
        else:
            pg.goto(self.base + path)
        P.S.settle(pg)
        self.assertEqual(errs, [], path)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
        return pg, hits

    def href(self, pg, key):
        return pg.get_attribute(SEL % key, "href")

    def click(self, pg, key):
        pg.eval_on_selector(SEL % key, "e=>e.scrollIntoView({block:'center'})")
        with pg.expect_navigation():
            pg.click(SEL % key)
        P.S.settle(pg)
        return urllib.parse.urlsplit(pg.url)

    def test_six_choices_no_overflow(self):
        pg, _ = self.open(HUB)
        self.assertEqual(pg.locator("a.exam-hub-choice").count(), 6)
        self.assertEqual(sorted(pg.eval_on_selector_all("a.exam-hub-choice", "a=>a.map(x=>x.dataset.examHub)")), sorted(KEYS))

    def test_no_params_href_has_exam_subject_only(self):
        pg, _ = self.open(HUB)
        for k in KEYS:
            u = urllib.parse.urlsplit(self.href(pg, k))
            exam, subj = k.split("-")
            self.assertEqual(u.path, "/%s/" % k)
            self.assertEqual(q(u.geturl()).get("exam"), [exam], k)
            self.assertEqual(q(u.geturl()).get("subject"), [subj], k)
            self.assertNotIn("task", q(u.geturl()))
            self.assertNotIn("utm_source", q(u.geturl()))
            self.assertNotIn("is-suggested", pg.get_attribute(SEL % k, "class"))

    def test_mandatory_params_survive_hub(self):
        pg, hits = self.open(HUB + "?source=physics&utm_campaign=s9&exam=ege&subject=physics&task=7&foo=bar")
        u = urllib.parse.urlsplit(self.href(pg, "ege-physics"))
        self.assertNotIn("foo", q(u.geturl()))
        loc = self.click(pg, "ege-physics")
        self.assertEqual(loc.path, "/ege-physics/")
        s = q(loc.geturl())
        self.assertEqual(s.get("source"), ["physics"])
        self.assertEqual(s.get("utm_campaign"), ["s9"])
        self.assertEqual(s.get("exam"), ["ege"])
        self.assertEqual(s.get("subject"), ["physics"])
        self.assertEqual(s.get("task"), ["7"])
        self.assertNotIn("foo", s)
        # с хаба заново: другая ссылка, task не переносится, exam/subject из KEY
        pg, hits = self.open(HUB + "?source=physics&utm_campaign=s9&exam=ege&subject=physics&task=7&foo=bar")
        loc = self.click(pg, "oge-math")
        self.assertEqual(loc.path, "/oge-math/")
        s = q(loc.geturl())
        self.assertEqual(s.get("exam"), ["oge"])
        self.assertEqual(s.get("subject"), ["math"])
        self.assertEqual(s.get("source"), ["physics"])
        self.assertEqual(s.get("utm_campaign"), ["s9"])
        self.assertNotIn("task", s)
        self.assertNotIn("foo", s)
        # событие уходит асинхронно (beacon перед навигацией): ждём по условию, не фиксированной паузой —
        # под -n 4 и нагрузкой хит не успевал за settle (флак gate1 23.12)
        waited = 0
        while not any("/cta-exam-hub-" in h for h in hits) and waited < 8000:
            pg.wait_for_timeout(100)
            waited += 100
        ev = [h for h in hits if "/cta-exam-hub-" in h]
        self.assertEqual(len(ev), 1, hits)
        self.assertIn("cta-exam-hub-oge-math", ev[0])
        self.assertTrue(ev[0].startswith("127.0.0.1"), ev[0])

    def test_all_six_click_through(self):
        """Каждая из 6 комбинаций: реальный клик → своя посадочная, ph-параметры дошли, ровно одно событие
        cta-exam-hub-<KEY>, посадочная на 360×800 без горизонтального скролла и без JS-ошибок."""
        for k in KEYS:
            with self.subTest(k=k):
                exam, subj = k.split("-")
                pg, hits = self.open(HUB + "?source=calc&utm_medium=block&utm_campaign=s9&utm_content=hub6"
                                     "&exam=%s&task=4" % k)
                errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                del hits[:]
                loc = self.click(pg, k)
                self.assertEqual(loc.path, "/%s/" % k)
                s = q(loc.geturl())
                self.assertEqual(s.get("exam"), [exam])
                self.assertEqual(s.get("subject"), [subj])
                self.assertEqual(s.get("source"), ["calc"])
                self.assertEqual(s.get("utm_medium"), ["block"])
                self.assertEqual(s.get("utm_campaign"), ["s9"])
                self.assertEqual(s.get("utm_content"), ["hub6"])
                self.assertEqual(s.get("task"), ["4"])
                ev = [h for h in hits if "/cta-exam-hub-" in h]
                self.assertEqual(len(ev), 1, hits)
                self.assertIn("cta-exam-hub-" + k, ev[0])
                self.assertEqual(errs, [])
                self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)
                self.assertEqual(pg.input_value("#task-number"), "4")

    def test_hrefs_param_order_and_suggested(self):
        pg, _ = self.open(HUB + "?foo=1&task=7&utm_term=t&utm_content=zadanie-7&utm_campaign=c&utm_medium=m&utm_source=physics&source=s&exam=ege&subject=physics")
        h = self.href(pg, "ege-physics")
        keys = [p.split("=")[0] for p in urllib.parse.urlsplit(h).query.split("&")]
        self.assertEqual(keys, ["exam", "subject", "source", "utm_source", "utm_medium", "utm_campaign",
                                "utm_content", "utm_term", "task"])
        self.assertIn("is-suggested", pg.get_attribute(SEL % "ege-physics", "class"))
        for k in KEYS:
            if k != "ege-physics":
                self.assertNotIn("is-suggested", pg.get_attribute(SEL % k, "class"), k)
                kk = q(self.href(pg, k))
                self.assertNotIn("task", kk, k)
                self.assertNotIn("utm_content", kk, k)
                self.assertEqual(kk["utm_source"], ["physics"], k)

    def test_incoming_exam_subject_overwritten(self):
        pg, _ = self.open(HUB + "?exam=oge&subject=math&task=3")
        for k in KEYS:
            e, s = k.split("-")
            kk = q(self.href(pg, k))
            self.assertEqual((kk["exam"], kk["subject"]), ([e], [s]), k)
        self.assertEqual(q(self.href(pg, "oge-math")).get("task"), ["3"])

    def test_exam_key_and_inf_alias(self):
        pg, _ = self.open(HUB + "?exam=oge-physics&task=21&utm_content=oge-zadanie-21")
        self.assertEqual(q(self.href(pg, "oge-physics")).get("task"), ["21"])
        self.assertEqual(q(self.href(pg, "oge-physics")).get("utm_content"), ["oge-zadanie-21"])
        self.assertNotIn("task", q(self.href(pg, "ege-physics")))
        pg, _ = self.open(HUB + "?exam=inf&task=12")
        self.assertEqual(q(self.href(pg, "ege-informatics")).get("task"), ["12"])
        self.assertIn("is-suggested", pg.get_attribute(SEL % "ege-informatics", "class"))
        self.assertNotIn("task", q(self.href(pg, "oge-informatics")))

    def test_task_validation_and_truncation(self):
        for bad in ("abc", "123", "", "1.5", "-3", "%3Cb%3E"):
            pg, _ = self.open(HUB + "?exam=ege&subject=math&task=" + bad)
            self.assertNotIn("task", q(self.href(pg, "ege-math")), bad)
        pg, _ = self.open(HUB + "?exam=ege&subject=math&task=05")
        self.assertEqual(q(self.href(pg, "ege-math")).get("task"), ["05"])
        pg, _ = self.open(HUB + "?source=" + "x" * 100 + "&utm_campaign=" + "y" * 70)
        kk = q(self.href(pg, "oge-math"))
        self.assertEqual(kk["source"], ["x" * 64])
        self.assertEqual(kk["utm_campaign"], ["y" * 64])

    def test_referrer_podlevskikh_adds_utm(self):
        pg, _ = self.open(HUB, referer="https://physics.podlevskikh.com/")
        for k in KEYS:
            kk = q(self.href(pg, k))
            self.assertEqual(kk.get("utm_source"), ["physics.podlevskikh.com"], k)
            self.assertEqual(kk.get("utm_medium"), ["referral"], k)
        self.assertIn("utm_source=physics.podlevskikh.com&utm_medium=referral", self.href(pg, "ege-math"))

    def test_referrer_ignored_when_source_present_or_tutor_host(self):
        pg, _ = self.open(HUB + "?source=abc", referer="https://physics.podlevskikh.com/")
        kk = q(self.href(pg, "ege-math"))
        self.assertNotIn("utm_source", kk)
        pg, _ = self.open(HUB + "?utm_source=abc", referer="https://physics.podlevskikh.com/")
        kk = q(self.href(pg, "ege-math"))
        self.assertEqual(kk["utm_source"], ["abc"])
        self.assertNotIn("utm_medium", kk)
        pg, _ = self.open(HUB, referer="https://tutor.podlevskikh.com/")
        self.assertNotIn("utm_source", q(self.href(pg, "ege-math")))

    def test_click_event_per_key(self):
        for k in KEYS:
            pg, hits = self.open(HUB)
            self.click(pg, k)
            ev = [h for h in hits if "/cta-exam-hub-" in h]
            self.assertEqual(len(ev), 1, (k, hits))
            self.assertIn("/cta-exam-hub-%s" % k, ev[0])

    def test_form_state_same_via_hub_and_direct(self):
        def state(pg):
            body = urllib.parse.parse_qs(urllib.parse.urlsplit(pg.get_attribute("#task-mail", "href")).query,
                                         keep_blank_values=True).get("body", [""])[0]
            return (pg.inner_text("#task-intake h3"), pg.input_value("#task-number"),
                    pg.eval_on_selector("#task-exam", "e=>e.value"), body)
        direct, _ = self.open("/ege-physics/?exam=ege&subject=physics&task=7&source=physics")
        want = state(direct)
        self.assertIn("Источник: physics", want[3])
        self.assertEqual(want[1], "7")
        pg, _ = self.open(HUB + "?source=physics&exam=ege&subject=physics&task=7")
        self.click(pg, "ege-physics")
        self.assertEqual(state(pg), want)


if __name__ == "__main__":
    unittest.main()
