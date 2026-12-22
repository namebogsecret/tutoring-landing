# -*- coding: utf-8 -*-
"""S9 хаб «Репетитор по экзамену» (/repetitor-po-ekzamenu/): статический контракт разметки (из ТЗ, не из реализации).
Без браузера: 6 ссылок a.exam-hub-choice, canonical, sitemap/llms.txt, подключение /assets/exam-hub.js, обработчик в site.js."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = ["ege-physics", "ege-math", "ege-math-base", "ege-informatics", "ege-russian", "oge-physics", "oge-math", "oge-informatics"]
DIRS = {k: k for k in KEYS}
DIRS["ege-math-base"] = "ege-math-baza"   # S9 22.12: ключ события ≠ адрес посадочной
URL = "https://tutor.podlevskikh.com/repetitor-po-ekzamenu/"


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


class TestExamHubMarkup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = rd("repetitor-po-ekzamenu", "index.html")

    def links(self):
        out = []
        for m in re.finditer(r"<a\b([^>]*)>", self.html):
            a = m.group(1)
            cls = re.search(r'class="([^"]*)"', a)
            if cls and "exam-hub-choice" in cls.group(1).split():
                out.append(a)
        return out

    def test_canonical(self):
        self.assertRegex(self.html, r'<link[^>]+rel="canonical"[^>]+href="%s"|<link[^>]+href="%s"[^>]+rel="canonical"' % (re.escape(URL), re.escape(URL)))

    def test_h1(self):
        h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", self.html, re.S)
        self.assertEqual(len(h1), 1)
        self.assertIn("Репетитор по экзамену", re.sub(r"<[^>]+>", "", h1[0]))

    def test_six_choices_each_once_static_href(self):
        links = self.links()
        self.assertEqual(len(links), len(KEYS))
        keys = [re.search(r'data-exam-hub="([^"]*)"', a).group(1) for a in links]
        self.assertEqual(sorted(keys), sorted(KEYS))
        for a, k in zip(links, keys):
            self.assertRegex(a, r'href="/%s/"' % DIRS[k], k)

    def test_target_dirs_exist(self):
        for k in KEYS:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, DIRS[k], "index.html")), k)

    def test_script_included(self):
        self.assertIn("/assets/exam-hub.js", self.html)
        self.assertTrue(os.path.isfile(os.path.join(ROOT, "assets", "exam-hub.js")))

    def test_in_sitemap_and_llms(self):
        self.assertIn("<loc>%s</loc>" % URL, rd("sitemap.xml"))
        self.assertIn(URL, rd("llms.txt"))

    def test_site_js_handles_data_exam_hub(self):
        js = rd("assets", "site.js")
        self.assertIn("data-exam-hub", js)
        self.assertIn("exam-hub-", js)


if __name__ == "__main__":
    unittest.main()
