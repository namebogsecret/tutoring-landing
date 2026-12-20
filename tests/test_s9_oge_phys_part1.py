# -*- coding: utf-8 -*-
"""S9 20.12.2026: посадочные «Репетитор по заданию N» ОГЭ физика, задания 1–12 — покрытие, форма с предзаполнением, JSON-LD."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from task_pages import TASKS, url_of, src_of, task_pages  # noqa: E402

N = list(range(1, 13))
# спецификация КИМ ОГЭ (ogeTasks.js): 1, 2, 4, 12 — по 2 балла, остальные по 1
POINTS = {1: 2, 2: 2, 3: 1, 4: 2, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1, 11: 1, 12: 2}


def rd(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


def page(n):
    return rd("oge-physics/zadanie-%d/index.html" % n)


class TestPhysPart1(unittest.TestCase):
    def test_coverage_registry(self):
        have = {t["n"] for t in TASKS["oge-physics"]}
        self.assertTrue(set(N) <= have, sorted(set(N) - have))
        urls = {p["url"] for p in task_pages()}
        for n in N:
            self.assertIn(url_of("oge-physics", n), urls)

    def test_points_and_fields(self):
        for t in TASKS["oge-physics"]:
            if t["n"] in N:
                self.assertEqual(t["points"], POINTS[t["n"]], t["n"])
                for k in ("short", "what", "lead_lose", "lose", "ex_title", "ex_task", "ex_wrong", "ex_right", "lesson", "faq_extra"):
                    self.assertTrue(t.get(k), (t["n"], k))
                self.assertTrue(3 <= len(t["lose"]) <= 5)

    def test_pages_built_and_in_sitemap_llms(self):
        sm, llms = rd("sitemap.xml"), rd("llms.txt")
        for n in N:
            u = "https://tutor.podlevskikh.com" + url_of("oge-physics", n)
            self.assertIn("<loc>%s</loc>" % u, sm, n)
            self.assertIn(u, llms, n)

    def test_page_h1_title_error_and_program(self):
        for n in N:
            h = page(n)
            self.assertEqual(len(re.findall(r"<h1[ >]", h)), 1, n)
            self.assertIn("Репетитор по заданию %d ОГЭ по физике" % n, h)
            self.assertRegex(h, r"<title>Задание %d ОГЭ по физике" % n)
            self.assertIn("Разбор типичной ошибки", h)
            self.assertIn("Как разберём на занятии", h)
            self.assertIn('href="/oge-physics/#programma"', h)

    def test_form_prefill_ph(self):
        """Форма #task-intake: номер задания и экзамен зашиты в разметку, кнопка записи ведёт на форму с меткой клика."""
        for n in N:
            h = page(n)
            m = re.search(r'<form class="task-intake" id="task-intake"[^>]*>', h)
            self.assertTrue(m, n)
            self.assertIn('data-exam="oge-physics"', m.group(0))
            self.assertIn('data-task="%d"' % n, m.group(0))
            self.assertIn('data-tutor-src="%s"' % src_of("oge-physics", n), h)
            self.assertIn('href="#task-intake"', h)
            self.assertIn("/assets/ai-task-paste.js", h)
        js = rd("assets/ai-task-paste.js")
        for n in N:
            self.assertIn('"oge-physics-zadanie-%d"' % n, js)

    def test_jsonld(self):
        for n in N:
            h = page(n)
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', h, re.S)
            self.assertTrue(blocks, n)
            types = set()
            for b in blocks:
                d = json.loads(b)
                for x in (d if isinstance(d, list) else d.get("@graph", [d])):
                    types.add(x.get("@type"))
                    if x.get("@type") == "FAQPage":
                        self.assertGreaterEqual(len(x["mainEntity"]), 4)
            self.assertTrue({"FAQPage", "BreadcrumbList"} <= types, (n, types))

    def test_hub_tiles(self):
        hub = rd("oge-physics/index.html")
        for n in N:
            self.assertIn('href="%s"' % url_of("oge-physics", n), hub, n)
            self.assertIn('data-hub-tile="oge-physics-%d"' % n, hub)

    def test_no_forbidden_claims(self):
        for n in N:
            low = page(n).lower()
            for w in ("гарантир", "100% сдач", "без обязательств"):
                self.assertNotIn(w, low, (n, w))


if __name__ == "__main__":
    unittest.main()
