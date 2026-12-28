# -*- coding: utf-8 -*-
"""/oge-physics/: Answer-First, видимый FAQ == JSON-LD, факты КИМ 2027, sitemap, llms.txt, без школы и Кипра."""
import html, json, os, re, unittest

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = "https://tutor.podlevskikh.com/oge-physics/"


def rd(p):
    with open(os.path.join(H, p), encoding="utf-8") as f:
        return f.read()


def text_of(doc):
    doc = re.sub(r"<(script|style)\b.*?</\1>", " ", doc, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", doc)))


class TestOgePhysics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = rd("oge-physics/index.html")
        cls.text = text_of(cls.doc)
        cls.ld = [json.loads(b) for b in re.findall(
            r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', cls.doc, re.S)]

    def test_answer_first_facts(self):
        lede = re.search(r'class="lede">(.*?)</p>', self.doc, re.S).group(1)
        lede = text_of(lede)
        for f in ("22 задания", "39", "180 минут", "калькулятор"):
            self.assertIn(f, lede)

    def test_faq_visible_equals_jsonld(self):
        faq = [b for b in self.ld for x in (b.get("@graph", [b]) if isinstance(b, dict) else [])
               if x.get("@type") == "FAQPage" for b in [x]]
        self.assertTrue(faq, "FAQPage JSON-LD есть")
        qs = faq[0]["mainEntity"]
        self.assertGreaterEqual(len(qs), 5)
        for q in qs:
            self.assertIn(q["name"], self.text)
            ans = re.sub(r"\s+", " ", q["acceptedAnswer"]["text"]).strip()
            self.assertIn(ans[:60], self.text)

    def test_no_banned(self):
        self.assertIsNone(re.search(r"nyberg|нюберг|cyprus|кипр|limassol|лимассол|I Can", self.doc, re.I))

    def test_sitemap_and_llms(self):
        self.assertIn(URL, rd("sitemap.xml"))
        self.assertIn(URL, rd("llms.txt"))

    def test_internal_links_and_home(self):
        for h in ("/ege-physics/", "/oge-math/", "/exam-prep-online/", "#svoy-plan"):
            self.assertIn('href="%s"' % h, self.doc)
        # A1 29.12: на английской главной русских ссылок нет — вход с русских страниц
        self.assertNotIn('href="/oge-physics/"', rd("index.html"))
        self.assertIn('href="/oge-physics/"', rd("ege-physics/index.html"))
        self.assertIn('href="/oge-physics/"', rd("oge-math/index.html"))

    def test_source_fipi(self):
        self.assertIn("fipi.ru/oge/demoversii-specifikacii-kodifikatory", self.doc)

    def test_mobile_meta(self):
        self.assertIn('name="viewport"', self.doc)
        self.assertIn('<link rel="canonical" href="%s"' % URL, self.doc)


if __name__ == "__main__":
    unittest.main()
