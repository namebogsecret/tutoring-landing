# -*- coding: utf-8 -*-
"""S5 13.12: /ege-physics/ — проверяемое содержимое: формат, программа по неделям (номера/баллы из демоверсии
ФИПИ 2027, ~/exam-topics), видимый FAQ, встроенная форма заявки (mailto + событие cta-book-task-intake-*),
first-touch utm_source=chatgpt.com, без выдуманных отзывов."""
import os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()

class EgePhysicsContent(unittest.TestCase):
    def setUp(self):
        self.s = rd("ege-physics", "index.html")

    def test_program_by_weeks_is_complete(self):
        weeks = re.findall(r"<strong>Неделя (\d+)\.", self.s)
        self.assertEqual(weeks, [str(i) for i in range(1, 9)])
        # все 26 заданий упомянуты в программе (диапазоны/перечисления «№a–b», «№a, b»)
        block = self.s[self.s.index('class="program-weeks"'):self.s.index("</ol>", self.s.index('class="program-weeks"'))]
        seen = set()
        for m in re.finditer(r"№([\d–,\s и№]+)", block):
            txt = m.group(1)
            for a, b in re.findall(r"(\d+)–(\d+)", txt):
                seen.update(range(int(a), int(b) + 1))
            seen.update(int(x) for x in re.findall(r"\d+", re.sub(r"\d+–\d+", "", txt)))
        self.assertEqual(sorted(seen), list(range(1, 27)), sorted(set(range(1, 27)) - seen))

    def test_visible_faq_and_jsonld(self):
        self.assertIn('id="faq"', self.s)
        self.assertGreaterEqual(self.s.count('class="faq-item"') + self.s.count('class="faq-item" open'), 5)
        self.assertIn('"FAQPage"', self.s)

    def test_inline_form_wired(self):
        self.assertEqual(self.s.count('id="task-intake"'), 1)
        self.assertIn('data-mail="vladimir@podlevskikh.com"', self.s)
        self.assertIn('/assets/ai-task-paste.js', self.s)
        js = rd("assets", "ai-task-paste.js")
        self.assertIn('"book-task-intake-"', js)
        self.assertIn('"ege-physics",', js)  # slug в закрытом списке источников

    def test_chatgpt_first_touch(self):
        site = rd("assets", "site.js")
        self.assertIn("utm_source=", site)
        self.assertRegex(site, r"utm_source=chatgpt")

    def test_no_fake_reviews(self):
        self.assertNotRegex(self.s, r'"(Review|AggregateRating)"')
        self.assertNotRegex(self.s, r"(?i)отзыв")

    def test_no_cyprus(self):
        self.assertNotRegex(self.s, r"(?i)кипр|лимассол")

if __name__ == "__main__":
    unittest.main()
