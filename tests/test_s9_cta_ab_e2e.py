# -*- coding: utf-8 -*-
"""S9 A/B CTA в браузере 360x800: ?ab=cta-wording-b -> кнопки «Показать, где вы ошиблись», submit #zayavka-form (перехвачен,
наружу не уходит) несёт ab, события tutor-ab-cta-wording-b-shown/-click. Chromium обязателен (venv ~/.venv/playwright)."""
import json
import os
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

B = "Показать, где вы ошиблись"


class TestCtaAbE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def test_variant_b_submit_carries_ab(self):
        hits, errs, posts = [], [], []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)

        def lead(rt):   # заявка наружу не уходит
            posts.append(json.loads(rt.request.post_data))
            rt.fulfill(status=200, body="{}", headers={"Access-Control-Allow-Origin": "*", "Content-Type": "application/json"})
        ctx.route("https://exam.podlevskikh.com/lead", lead)
        pg = ctx.new_page()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + "/ege-physics/?ab=cta-wording-b#zayavka")
        P.S.settle(pg)
        self.assertEqual(errs, [])
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)
        texts = pg.eval_on_selector_all("[data-offer-cta]", "els => els.map(e => e.textContent)")
        self.assertEqual(texts, [B, B, B])
        self.assertTrue(any(h.endswith("/tutor-ab-cta-wording-b-shown") and "/cta-tutor-ab" not in h for h in hits), hits)
        pg.fill("#zv-email", "a@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_timeout(600)
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].get("ab"), "cta-wording-b")
        self.assertEqual([h for h in hits if h.endswith("/tutor-ab-cta-wording-b-click") and "/cta-tutor-ab" not in h].__len__(), 1, hits)
        self.assertEqual(pg.evaluate("sessionStorage.getItem('tutor_ab_cta')"), "b")


if __name__ == "__main__":
    unittest.main()
