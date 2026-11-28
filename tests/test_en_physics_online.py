# -*- coding: utf-8 -*-
"""Пара RU /physics-tutor-online/ <-> EN /en/physics-tutor-online/."""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
BASE = "https://tutor.podlevskikh.com"
RU, EN = "/physics-tutor-online/", "/en/physics-tutor-online/"
ALT = {"ru": BASE + RU, "en": BASE + EN, "x-default": BASE + EN}


def read(path):
    with open(os.path.join(ROOT, path.strip("/")), encoding="utf-8") as f:
        return f.read()


def page(url):
    return read(url + "index.html")


def visible(src):
    src = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>|<!--.*?-->", " ", src)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", src))).strip()


class Pair(unittest.TestCase):
    def test_lang_canonical_hreflang_mutual(self):
        for url, lang in ((RU, "ru"), (EN, "en")):
            s = page(url)
            self.assertIn('<html lang="%s"' % lang, s)
            self.assertEqual(re.findall(r'rel="canonical" href="([^"]+)"', s), [BASE + url])
            found = re.findall(r'rel="alternate" hreflang="([^"]+)" href="([^"]+)"', s)
            self.assertEqual(sorted(found), sorted(ALT.items()))
            self.assertIn('<body class="tap44">', s)
            self.assertIn("<main>", s)

    def test_no_prices_or_banned_words(self):
        s = page(EN)
        text = visible(s)
        for pat in (r"\$", r"\bUSD\b", r"\bprices?\b", r"packages?", r"#pricing", r"Standard", r"Intensive",
                    r"Payoneer", r"Cyprus", r"Limassol", r"Nyberg", r"Yerevan", r"Armenia", r"\+7\b",
                    r"Polina", r"Полина", r"4\.88", r"reviews?\b", r"ratings?\b", r"no obligation",
                    r"20\+", r"classroom", r"\bfree\b", r"\bschool"):
            self.assertIsNone(re.search(pat, text, re.I), pat)
        self.assertNotIn('href="/#pricing"', s)
        self.assertNotIn('class="net-band"', s)

    def test_booking_cta(self):
        for url in (RU, EN):
            self.assertIn('class="btn btn-primary btn-lg" data-cta="calendly" href="#"', page(url))
        head = page(EN).split("<header", 1)[1].split("</header>")[0]
        self.assertIn('data-cta="calendly"', head)

    def test_faq_jsonld_equals_visible(self):
        s = page(EN)
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)]
        faq = [b for b in blocks if b.get("@type") == "FAQPage"][0]["mainEntity"]
        shown = re.findall(r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*'
                           r'<div class="faq-a">(.*?)</div>', s, re.S)
        self.assertEqual([(q["name"], q["acceptedAnswer"]["text"]) for q in faq], shown)

    def test_ru_has_english_link(self):
        s = page(RU)
        self.assertRegex(s, r'id="en-switch" href="%s" hreflang="en" lang="en">English version →' % EN)
        self.assertLess(s.index('id="en-switch"'), s.index("<h1"))
        self.assertNotIn("location.replace", s)

    def test_en_pages_link_to_en(self):
        for url in ("/ib-physics-tutor/", "/ap-physics-tutor/", "/igcse-physics-0625/"):
            body = page(url).split("<footer", 1)[0]
            self.assertIn('href="%s"' % EN, body)
            self.assertNotIn('href="%s"' % RU, body)

    def test_sitemap_llms(self):
        for name in ("sitemap.xml", "llms.txt"):
            s = read(name)
            self.assertIn(BASE + EN, s)
            self.assertIn(BASE + RU, s)

    def test_scope(self):
        for url in ("/ib-physics-tutor/", "/ege-physics/", "/answers/"):
            s = page(url)
            self.assertNotIn('class="tap44"', s)
            self.assertNotIn('id="en-switch"', s)


if __name__ == "__main__":
    unittest.main()
