# -*- coding: utf-8 -*-
"""S5 13.12: /ege-math/ и /ege-informatics/ доведены до модели /ege-physics/: программа по неделям (#programma),
встроенная форма #task-intake, видимый FAQ == JSON-LD, ссылки на тренажёры и страницу репетитора, без запретного.
Проверяется и src/*.html, и собранный index.html."""
import html, json, os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = {"ege-math": 19, "ege-informatics": 27}
FORBIDDEN = re.compile(r"школ|кипр|лимассол|i can|отзыв", re.I)

def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()

def sources(slug):
    return {"src": rd("src", slug + ".html"), "built": rd(slug, "index.html")}

def program_numbers(s):
    block = s[s.index('class="program-weeks"'):s.index("</ol>", s.index('class="program-weeks"'))]
    seen = set()
    for m in re.finditer(r"№([\d–,\s и№]+)", block):
        txt = m.group(1)
        for a, b in re.findall(r"(\d+)–(\d+)", txt):
            seen.update(range(int(a), int(b) + 1))
        seen.update(int(x) for x in re.findall(r"\d+", re.sub(r"\d+–\d+", "", txt)))
    return block, seen

class FillMathInf(unittest.TestCase):
    def each(self):
        for slug, n in PAGES.items():
            for kind, s in sources(slug).items():
                yield slug, n, kind, s

    def test_program_by_weeks(self):
        for slug, n, kind, s in self.each():
            self.assertEqual(s.count('id="programma"'), 1, (slug, kind))
            block, seen = program_numbers(s)
            weeks = re.findall(r"<strong>Неделя (\d+)\.", block)
            self.assertEqual(weeks, [str(i) for i in range(1, 9)], (slug, kind))
            self.assertEqual(sorted(seen), list(range(1, n + 1)), (slug, kind))

    def test_task_intake_form(self):
        for slug, n, kind, s in self.each():
            self.assertEqual(s.count('id="task-intake"'), 1, (slug, kind))
            self.assertIn('data-mail="vladimir@podlevskikh.com"', s)
            self.assertIn('/assets/ai-task-paste.js', s)
            self.assertNotIn('href="/exam-prep-online/#task-intake"', s)
        js = rd("assets", "ai-task-paste.js")
        self.assertIn('"book-task-intake-"', js)
        for slug in PAGES:
            self.assertIn('"%s",' % slug, js)  # slug в закрытом списке -> cta-book-task-intake-mail-<slug>

    def test_faq_visible_equals_jsonld(self):
        for slug in PAGES:
            s = rd(slug, "index.html")
            vis = re.findall(r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*<div class="faq-a">(.*?)</div>', s, re.S)
            self.assertGreaterEqual(len(vis), 5, slug)
            ld = []
            for raw in re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S):
                d = json.loads(raw)
                for x in (d if isinstance(d, list) else [d]):
                    if x.get("@type") == "FAQPage":
                        ld = x["mainEntity"]
            self.assertEqual(len(ld), len(vis), slug)
            norm = lambda t: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).strip()
            for (q, a), e in zip(vis, ld):
                self.assertEqual(norm(q), norm(e["name"]), slug)
                self.assertEqual(norm(a), norm(e["acceptedAnswer"]["text"]), slug)

    def test_all_jsonld_valid(self):
        for slug in PAGES:
            s = rd(slug, "index.html")
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', s, re.S)
            self.assertEqual(len(blocks), s.count("application/ld+json"), slug)
            for b in blocks:
                json.loads(b)

    def test_trainer_and_tutor_links(self):
        for slug, n, kind, s in self.each():
            self.assertIn("https://physics.podlevskikh.com/", s, (slug, kind))
            self.assertIn("https://exam.podlevskikh.com/", s, (slug, kind))
            self.assertIn('href="https://python.podlevskikh.com/ru/', s, (slug, kind))
            self.assertRegex(s, r'href="/exam-prep-online/"', (slug, kind))
            self.assertNotRegex(s, r'href="https://python\.podlevskikh\.com/(?!ru/)', (slug, kind))
            for m in re.finditer(r'href="(https://(?:physics|exam|python)\.podlevskikh\.com[^"]*)"', s):
                self.assertIn("utm_source=tutor", m.group(1), (slug, kind, m.group(1)))

    def test_forbidden_words(self):
        for slug, n, kind, s in self.each():
            body = re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)
            m = FORBIDDEN.search(body)
            self.assertIsNone(m, (slug, kind, m and body[max(0, m.start() - 40):m.end() + 40]))

    def test_src_and_built_agree(self):
        for slug in PAGES:
            src = sources(slug)["src"]
            built = sources(slug)["built"]
            for marker in ('id="programma"', 'id="task-intake"', 'id="trenazhery"', 'class="program-weeks"'):
                self.assertEqual(src.count(marker), built.count(marker), (slug, marker))
            self.assertEqual(re.findall(r"<strong>Неделя \d+\.[^<]*", src), re.findall(r"<strong>Неделя \d+\.[^<]*", built))

if __name__ == "__main__":
    unittest.main()
