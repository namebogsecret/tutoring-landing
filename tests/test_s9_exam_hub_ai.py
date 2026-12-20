# -*- coding: utf-8 -*-
"""S9: хаб /repetitor-po-ekzamenu/ под ИИ-выдачу: JSON-LD Service+FAQPage валидны, FAQ дословно в видимом тексте,
ответ-первым (формат+цена) в первом абзаце, все 6 посадочных хаба — в sitemap и llms.txt."""
import html
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics"]


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def flat(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


class TestHubAI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = rd("repetitor-po-ekzamenu", "index.html")
        cls.ld = []
        for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', cls.html, re.S):
            d = json.loads(m.group(1))
            cls.ld.extend(d if isinstance(d, list) else [d])

    def of(self, t):
        return [d for d in self.ld if d.get("@type") == t]

    def test_service(self):
        s = self.of("Service")
        self.assertEqual(len(s), 1)
        self.assertTrue(s[0]["name"] and s[0]["description"] and s[0]["provider"])

    def test_faqpage_valid_and_visible(self):
        f = self.of("FAQPage")
        self.assertEqual(len(f), 1)
        qs = f[0]["mainEntity"]
        self.assertGreaterEqual(len(qs), 4)
        vis = flat(self.html)
        for q in qs:
            self.assertEqual(q["@type"], "Question")
            self.assertEqual(q["acceptedAnswer"]["@type"], "Answer")
            self.assertIn(flat(q["name"]), vis)
            self.assertIn(flat(q["acceptedAnswer"]["text"]), vis)

    def test_answer_first_price_format(self):
        m = re.search(r'<p[^>]*id="answer-first"[^>]*>(.*?)</p>', self.html, re.S)
        self.assertTrue(m)
        t = flat(m.group(1))
        for w in ("онлайн", "один на один", "$390", "$680", "диагностик"):
            self.assertIn(w, t)
        # ответ идёт сразу после h1 / lead, до выбора экзамена
        self.assertLess(self.html.index('id="answer-first"'), self.html.index('id="vybor"'))

    def test_landings_in_sitemap_and_llms(self):
        sm, ll = rd("sitemap.xml"), rd("llms.txt")
        urls = ["https://tutor.podlevskikh.com/%s/" % k for k in KEYS] + ["https://tutor.podlevskikh.com/repetitor-po-ekzamenu/"]
        for u in urls:
            self.assertIn("<loc>%s</loc>" % u, sm, u)
            self.assertIn(u, ll, u)
        self.assertEqual(len(re.findall(r"<loc>(.*?)</loc>", sm)), len(set(re.findall(r"<loc>(.*?)</loc>", sm))))


if __name__ == "__main__":
    unittest.main()
