# -*- coding: utf-8 -*-
"""S5 13.12: блок #zayavka («Заявка репетитору») и assets/zayavka.js на пяти страницах экзаменов."""
import os
import re
import unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math"]
# S9 22.12: селект знает базовую математику и русский (посадочные /ege-math-baza/, /ege-russian/)
OPTIONS = ["ege-physics", "ege-math", "ege-math-base", "ege-informatics", "ege-russian", "oge-physics", "oge-math"]

def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()

class Zayavka(unittest.TestCase):
    def test_block_and_script_on_every_page(self):
        for p in PAGES:
            s = rd(p, "index.html")
            self.assertEqual(s.count('id="zayavka"'), 1, p)
            self.assertEqual(s.count('src="/assets/zayavka.js" defer'), 1, p)
            self.assertIn('data-exam="%s"' % p, s, p)
            self.assertIn('href="#zayavka"', s, p)
            self.assertIn('id="task-block"', s, p)
            self.assertLess(s.index('id="zayavka-open"'), s.index('id="zayavka"'), p)

    def test_options_and_roles(self):
        for p in PAGES:
            s = rd(p, "index.html")
            sec = s[s.index('id="zayavka"'):]
            sec = sec[:sec.index("</section>")]
            self.assertEqual(re.findall(r'<option value="([a-z-]+)">', sec), OPTIONS, p)
            self.assertEqual(re.findall(r'<option value="([^"]*[а-я]+)">', sec), ["ученик", "родитель"], p)
            self.assertIn('type="checkbox"', sec)

    def test_preselect_matches_page_in_js_contract(self):
        js = rd("assets", "zayavka.js")
        for p in PAGES:
            self.assertIn('"%s"' % p, js)
        self.assertIn('getAttribute("data-exam")', js)
        self.assertIn("exam=([^&#]*)", js)

    def test_js_contract(self):
        js = rd("assets", "zayavka.js")
        self.assertIn('"https://exam.podlevskikh.com/lead"', js)
        self.assertIn('source_site: sourceSite(sec)', js)
        self.assertIn('"tutor/"', js)
        self.assertIn("consent: true", js)
        for ev in ("zayavka-open-", "zayavka-send-", "zayavka-error-"):
            self.assertIn(ev, js)
        self.assertIn("slice(0, 64)", js)
        self.assertNotRegex(js, r"\b(let|const)\b|=>")

    def test_js_robust_to_bad_urls_and_static_address(self):
        js = rd("assets", "zayavka.js")
        self.assertRegex(js, r"try \{ v = decodeURIComponent")
        self.assertIn("\\ud800-\\udfff", js)
        for p in PAGES:
            s = rd(p, "index.html")
            sec = s[s.index('id="zayavka"'):]
            sec = sec[:sec.index("</section>")]
            self.assertIn("или напишите на <strong>vladimir@podlevskikh.com</strong>", sec, p)

    def test_no_forbidden_words(self):
        bad = re.compile(r"Кипр|Лимассол|Cyprus|Limassol|школ|20\+ years|без обязательств|Записаться", re.I)
        for p in PAGES:
            s = rd(p, "index.html")
            sec = s[s.index('id="zayavka-open"') - 100:s.index('id="zayavka"') + 3000]
            sec = sec[:sec.index("</section>", sec.index('id="zayavka"'))]
            self.assertNotRegex(sec, bad, p)
        self.assertNotRegex(rd("assets", "zayavka.js"), re.compile(r"Кипр|Лимассол|школ", re.I))

if __name__ == "__main__":
    unittest.main()
