# -*- coding: utf-8 -*-
"""S9 19.12: посадочная «Репетитор по информатике (Python)» /ege-informatics/python/ — статика собранного HTML:
генерация из реестра, Answer-First, видимый FAQ == FAQPage JSON-LD, canonical/sitemap/llms, входы без source=python
(счётчик path-arrival-python считает только внешние ссылки), exam=inf в ai-task-paste.js и zayavka.js, стоп-слова.
Браузерная часть (360×800, событие входа, форма) — tests/test_s9_inf_python_e2e.py."""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import inf_python_page as IP  # noqa: E402
from build import page_slug  # noqa: E402

BASE = "https://tutor.podlevskikh.com"
URL = "/ege-informatics/python/"
ENTRY = "/ege-informatics/python/?exam=inf"
STOP = re.compile(r"без обязательств|бесплатн|преподавател|школ|кипр|лимассол|nyberg|i can|\$|₽|оплат|отзыв|"
                  r"гарантир|100 ?%|20\+", re.I)


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def text_of(doc):
    doc = re.sub(r"<(script|style)\b.*?</\1>", " ", doc, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", doc))).strip()


def ld_nodes(doc):
    raw = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', doc, re.S)
    out = []
    for r in raw:
        d = json.loads(r)
        out.extend(d if isinstance(d, list) else [d])
    return out


PAGE = rd("ege-informatics", "python", "index.html")


class TestPage(unittest.TestCase):
    def test_generated_from_registry(self):
        from pages_registry import PAGES
        pages = [p for p in PAGES if p["url"] == URL]
        self.assertEqual(len(pages), 1)
        self.assertNotIn("src/", pages[0].get("body") or "")   # html руками не пишется
        self.assertEqual(page_slug(URL), "inf-python")
        self.assertEqual(page_slug("/ege-informatics/zadanie-25/"), "ege-informatics-zadanie-25")
        self.assertIn('"inf-python",', rd("assets", "ai-task-paste.js"))

    def test_canonical_h1_and_answer_first(self):
        self.assertIn('<link rel="canonical" href="%s%s" />' % (BASE, URL), PAGE)
        h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", PAGE, re.S)
        self.assertEqual([text_of(x) for x in h1], ["Репетитор по информатике (Python) для ЕГЭ: задания 2–27"])
        lead = text_of(re.search(r'<p class="lead[^>]*>(.*?)</p>', PAGE, re.S).group(1))
        for need in ("разбираем ваш код", "ищем в нём ошибку", "на Python", "выпускник физического факультета МГУ"):
            self.assertIn(need, lead)

    def test_table_covers_2_to_27(self):
        rows = re.findall(r"<tr><td>(\d+)</td>", PAGE)
        self.assertEqual(rows, [str(n) for n in range(2, 28)])
        for n in range(19, 28):
            self.assertIn('<a href="/ege-informatics/zadanie-%d/">' % n, PAGE)
        for n in range(2, 19):
            self.assertNotIn('/ege-informatics/zadanie-%d/' % n, PAGE)
        # «программа по спецификации» — ровно в 11 заданиях (3, 9, 10, 16, 17, 18, 22, 24, 25, 26, 27)
        need = [t["number"] for t in IP.TASKS if t["software"]]
        self.assertEqual(need, [3, 9, 10, 16, 17, 18, 22, 24, 25, 26, 27])
        self.assertEqual(PAGE.count("программа по спецификации нужна"), 11)
        self.assertEqual(PAGE.count("по спецификации без программ"), 15)

    def test_no_stopwords(self):
        m = STOP.search(text_of(PAGE))
        self.assertIsNone(m, m and m.group(0))
        self.assertNotRegex(re.sub(r"200/200", "", text_of(PAGE)), r"\d/\d")   # дроби только ⁄ (200/200 — запись результата Praxis)
        self.assertNotIn("преподаватель", text_of(PAGE).lower())

    def test_faq_visible_equals_jsonld(self):
        vis = [(html.unescape(re.sub(r"<[^>]+>", "", q)).strip(), html.unescape(re.sub(r"<[^>]+>", "", a)).strip())
               for q, a in re.findall(
                   r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*<div class="faq-a">(.*?)</div>', PAGE, re.S)]
        faq = [x for x in ld_nodes(PAGE) if x.get("@type") == "FAQPage"]
        self.assertEqual(len(faq), 1)
        ld = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]]
        self.assertEqual(vis, ld)
        self.assertGreaterEqual(len(vis), 5)

    def test_jsonld_types(self):
        types = {x.get("@type") for x in ld_nodes(PAGE)}
        for t in ("Course", "Service", "FAQPage", "BreadcrumbList"):
            self.assertIn(t, types)

    def test_form_has_exam_and_picker_without_default_task(self):
        form = re.search(r'<form class="task-intake"[^>]*>', PAGE).group(0)
        self.assertIn('data-exam="ege-informatics"', form)
        self.assertIn("data-task-pick", form)
        self.assertNotIn("data-task=", form)
        self.assertEqual(PAGE.count('id="task-intake"'), 1)

    def test_sitemap_and_llms(self):
        sm = rd("sitemap.xml")
        self.assertEqual(sm.count("<loc>%s%s</loc>" % (BASE, URL)), 1)
        llms = rd("llms.txt")
        self.assertIn("(%s%s)" % (BASE, URL), llms)
        self.assertIn("Репетитор по информатике (Python)", llms)


class TestEntries(unittest.TestCase):
    PLACES = {os.path.join("hub", "index.html"): "hub", os.path.join("src", "ege-informatics.html"): "ege-inf"}

    def test_entries_exact_href_no_source(self):
        for f, place in self.PLACES.items():
            doc = rd(f)
            links = [m for m in re.findall(r"<a\b[^>]*>", doc) if "data-inf-entry" in m]
            self.assertEqual(len(links), 1, f)
            self.assertIn('href="%s"' % ENTRY, links[0], f)
            self.assertIn('data-inf-entry="%s"' % place, links[0], f)
            self.assertIn("cta-inf-python-entry", links[0], f)
            self.assertNotIn("source=", links[0], f)
        # собранная /ege-informatics/ несёт тот же вход
        self.assertIn('href="%s"' % ENTRY, rd("ege-informatics", "index.html"))

    def test_home_has_no_russian_entry(self):
        """29.12: главная английская, русский вход в Python-курс с неё убран."""
        self.assertNotIn('data-inf-entry="home"', rd("index.html"))
        self.assertNotIn("hero-ru-entry", rd("index.html"))

    def test_no_source_python_in_any_internal_link(self):
        for f in ("index.html", "hub/index.html", "src/ege-informatics.html", "ege-informatics/index.html", "ege-informatics/python/index.html"):
            self.assertNotRegex(rd(f), r'href="/[^"]*source=python', f)

    def test_event_names_in_site_js_and_home(self):
        for f in ("assets/site.js", "index.html"):
            doc = rd(f)
            self.assertIn('name="inf-python-entry-"+a.getAttribute("data-inf-entry")', doc, f)
            self.assertIn("(home|hub|ege-inf)", doc, f)
        self.assertIn("/cta-inf-python-entry-hub", rd("hub", "index.html"))


class TestJsMapping(unittest.TestCase):
    JS = rd("assets", "ai-task-paste.js")

    def test_exam_inf_maps_to_ege_informatics(self):
        ph = rd("assets", "ph-parse.js")   # разбор ph вынесен в модуль
        self.assertIn('e === "inf"', ph)
        self.assertIn('e = "ege"; sj = "informatics"', ph)
        z = rd("assets", "zayavka.js")
        self.assertIn('v === "inf"', z)
        self.assertIn('v = "ege-informatics"', z)

    def test_page_slug_and_source_label(self):
        self.assertIn('last === "python") last = "inf-python"', self.JS)
        self.assertIn('"inf-python-from-" + pf.source', self.JS)
        self.assertIn("Вы с \" + FROM[pf.source] + \" (ЕГЭ информатика)", self.JS)

    def test_guards_kept(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "location.href", "location.hash"):
            self.assertNotIn(bad, self.JS)


if __name__ == "__main__":
    unittest.main()
