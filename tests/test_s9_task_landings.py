# -*- coding: utf-8 -*-
"""S9 16.12: посадочные «Репетитор по заданию N ОГЭ» (/oge-physics/zadanie-N/, /oge-math/zadanie-N/;
19.12 + /oge-informatics/zadanie-13..16/, предметные проверки — tests/test_s9_oge_informatics.py).
Статика собранного HTML: Answer-First, видимый FAQ == FAQPage JSON-LD, BreadcrumbList, Course+Service,
форма #task-intake с номером по умолчанию, кнопка «Записаться» с событием, перелинковка, sitemap, llms.txt.
Браузерная часть (360×800, prefill, клик) — tests/test_s9_task_landings_e2e.py."""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from task_pages import TASKS, SUBJECTS, url_of, src_of  # noqa: E402

BASE = "https://tutor.podlevskikh.com"
PAGES = [(subj, t["n"]) for subj in TASKS for t in TASKS[subj]]
CRUMB = {"oge-physics": "ОГЭ по физике", "oge-math": "ОГЭ по математике", "oge-informatics": "ОГЭ по информатике"}
PO = {"oge-physics": "по физике", "oge-math": "по математике", "oge-informatics": "по информатике"}
STOP = re.compile(r"без обязательств|бесплатн|преподавател|школ|кипр|лимассол|nyberg|i can|\$|₽|оплат|отзыв|"
                  r"гарантир|100 ?%|20\+", re.I)


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def built(subj, n):
    return rd(url_of(subj, n).strip("/"), "index.html")


def text_of(doc):
    doc = re.sub(r"<(script|style)\b.*?</\1>", " ", doc, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", doc))).strip()


def ld_nodes(doc):
    raw = re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', doc, re.S)
    assert len(raw) == doc.count("application/ld+json"), "блок JSON-LD не распознан"
    out = []
    for r in raw:
        d = json.loads(r)
        out.extend(d if isinstance(d, list) else [d])
    return out


class TestLandings(unittest.TestCase):
    def test_count_and_numbers(self):
        self.assertTrue(8 <= len(PAGES) <= 30, len(PAGES))
        for subj in TASKS:
            self.assertTrue(4 <= len(TASKS[subj]) <= 17, subj)
        self.assertEqual([t["n"] for t in TASKS["oge-math"]], [20, 21, 22, 23, 24, 25])
        self.assertEqual([t["n"] for t in TASKS["oge-physics"]], list(range(1, 13)) + [17, 19, 20, 21, 22])
        # баллы — из спецификации: физика №18–19 по 2, №17 и №20–22 по 3; математика 20–25 по 2
        for t in TASKS["oge-physics"]:
            if t["n"] <= 12:   # часть 1 (ogeTasks.js, ФИПИ): 1, 2, 4, 12 — по 2 балла, остальные по 1
                self.assertEqual(t["points"], 2 if t["n"] in (1, 2, 4, 12) else 1, t["n"])
            else:
                self.assertEqual(t["points"], 2 if t["n"] in (18, 19) else 3, t["n"])
        for t in TASKS["oge-math"]:
            self.assertEqual(t["points"], 2, t["n"])
        # информатика (спецификация КИМ ОГЭ 2027): №13, №15, №16 до 2 баллов, №14 до 3
        self.assertEqual({t["n"]: t["points"] for t in TASKS["oge-informatics"]}, {13: 2, 14: 3, 15: 2, 16: 2})

    def test_answer_first_h1_and_lead(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", doc, re.S)
            self.assertEqual(len(h1), 1, (subj, n))
            self.assertEqual(text_of(h1[0]), "Репетитор по заданию %d ОГЭ %s" % (n, PO[subj]))
            after = doc[doc.index("</h1>"):]
            lead = text_of(re.search(r"<p\b[^>]*>(.*?)</p>", after, re.S).group(1))
            self.assertTrue(lead.startswith("Задание %d ОГЭ %s — " % (n, PO[subj])), lead)
            for need in ("теряют", "На занятии разберём", "выпускник физфака МГУ", "до %d баллов" % dict(
                    (t["n"], t["points"]) for t in TASKS[subj])[n]):
                self.assertIn(need, lead, (subj, n, need))

    def test_no_stopwords(self):
        for subj, n in PAGES:
            t = text_of(built(subj, n))
            m = STOP.search(t)
            self.assertIsNone(m, "%s %d: %r" % (subj, n, m and m.group(0)))

    def test_mistake_example(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            self.assertIn('id="primer"', doc)
            block = doc[doc.index('id="primer"'):doc.index('id="na-zanyatii"')]
            self.assertIn("<strong>Ошибка.</strong>", block)
            self.assertIn("<strong>Верно.</strong>", block)

    def test_faq_visible_equals_jsonld(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            vis = [(text_of(q), text_of(a)) for q, a in re.findall(
                r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*<div class="faq-a">(.*?)</div>',
                doc, re.S)]
            self.assertTrue(4 <= len(vis) <= 6, (subj, n, len(vis)))
            faq = [x for x in ld_nodes(doc) if x.get("@type") == "FAQPage"]
            self.assertEqual(len(faq), 1)
            ld = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]]
            self.assertEqual(vis, ld, (subj, n))
            self.assertIn("%d" % n, ld[0][0])

    def test_breadcrumbs_course_service(self):
        for subj, n in PAGES:
            nodes = ld_nodes(built(subj, n))
            types = [x.get("@type") for x in nodes]
            for t in ("Course", "Service", "FAQPage", "BreadcrumbList"):
                self.assertEqual(types.count(t), 1, (subj, n, t))
            bc = [x for x in nodes if x["@type"] == "BreadcrumbList"][0]["itemListElement"]
            self.assertEqual([x["name"] for x in bc], ["Главная", CRUMB[subj], "Задание %d" % n])
            self.assertEqual([x.get("item") for x in bc], [BASE + "/", BASE + "/%s/" % subj, None])
            self.assertEqual([x["position"] for x in bc], [1, 2, 3])
            course = [x for x in nodes if x["@type"] == "Course"][0]
            self.assertEqual(course["provider"]["@id"], BASE + "/#vladimir")
            self.assertEqual(course["inLanguage"], ["ru"])
            self.assertIn("задания %d ОГЭ" % n, course["name"])
            self.assertNotIn("courseWorkload", json.dumps(course))
            svc = [x for x in nodes if x["@type"] == "Service"][0]
            self.assertEqual((svc["name"], svc["provider"]), (course["name"], {"@id": BASE + "/#vladimir"}))

    def test_task_intake_form_defaults(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            forms = re.findall(r'<form class="task-intake" id="task-intake"[^>]*>', doc)
            self.assertEqual(len(forms), 1, (subj, n))
            self.assertIn('data-exam="%s"' % subj, forms[0])
            self.assertIn('data-task="%d"' % n, forms[0])
            self.assertIn('data-mail="vladimir@podlevskikh.com"', forms[0])
            self.assertEqual(doc.count("/assets/ai-task-paste.js"), 1)

    def test_book_button_event_and_cta_class(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            links = re.findall(r'<a ([^>]*data-tutor-src="task-[^"]*"[^>]*)>(.*?)</a>', doc)
            self.assertEqual(len(links), 1, (subj, n))
            attrs, label = links[0]
            self.assertIn('data-tutor-src="%s"' % src_of(subj, n), attrs)
            self.assertIn('href="#task-intake"', attrs)
            cls = re.search(r'class="([^"]*)"', attrs).group(1).split()
            self.assertTrue(any("cta" in c for c in cls), cls)  # rr-funnel cta_selectors → cta30:tutor
            self.assertNotIn("data-cta", attrs)       # иначе site.js перепишет href на контакт
            self.assertNotIn("data-sb-cta", attrs)    # иначе site.js не посчитает клик
            self.assertTrue(text_of(label).startswith("Записаться на разбор задания %d" % n))
        js = rd("assets", "site.js")
        branch = ('/^task-(oge|ege)-[a-z]+-\\d{1,2}$/.test(a.getAttribute("data-tutor-src"))) '
                  'name="to-tutor-"+a.getAttribute("data-tutor-src")')
        self.assertIn(branch, js)
        self.assertLess(js.index(branch), js.index('name="to-tutor-answers-"'))

    def test_slugs_whitelisted_for_form_event(self):
        js = rd("assets", "ai-task-paste.js")
        for subj, n in PAGES:
            self.assertRegex(js, r'\n\s*"%s-zadanie-%d",?\n' % (subj, n))

    def test_hub_and_sibling_links(self):
        for subj in TASKS:
            hub = rd(subj, "index.html")
            src = rd("src", subj + ".html")
            self.assertEqual(src.count("{{ZADANIYA}}"), 1, subj)
            self.assertNotIn("{{", hub)
            self.assertIn('id="po-zadaniyam"', hub)
            self.assertIn('href="#po-zadaniyam"', hub)
            block = hub[hub.index('id="po-zadaniyam"'):]
            block = block[:block.index("</ul>")]
            self.assertEqual(re.findall(r'href="([^"]+)"', block), [url_of(subj, t["n"]) for t in TASKS[subj]])
            for t in TASKS[subj]:
                doc = built(subj, t["n"])
                others = re.findall(r'href="(/%s/zadanie-\d+/)"' % subj, doc)
                self.assertEqual(sorted(set(others)), sorted(url_of(subj, x["n"]) for x in TASKS[subj] if x["n"] != t["n"]))
                self.assertIn('href="/%s/"' % subj, doc)
                self.assertIn('href="/%s/#programma"' % subj, doc)

    def test_sitemap_llms(self):
        sm, llms = rd("sitemap.xml"), rd("llms.txt")
        for subj, n in PAGES:
            u = BASE + url_of(subj, n)
            lm = SUBJECTS[subj].get("lastmod", "2026-12-20" if (subj == "oge-physics" and n <= 12) else "2026-12-16")
            self.assertRegex(sm, r"<loc>%s</loc>\s*<lastmod>%s</lastmod>" % (re.escape(u), lm))
            self.assertIn("](%s)" % u, llms)

    def test_canonical_and_viewport(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            self.assertIn('<link rel="canonical" href="%s%s" />' % (BASE, url_of(subj, n)), doc)
            self.assertIn('name="viewport"', doc)
            self.assertIn("<main>", doc)

    def test_toc_anchors_exist(self):
        for subj, n in PAGES:
            doc = built(subj, n)
            toc = re.search(r"<aside.*?</aside>", doc, re.S).group(0)
            ids = set(re.findall(r'\bid="([^"]+)"', doc))
            for h in re.findall(r'href="#([^"]+)"', toc):
                self.assertIn(h, ids, (subj, n, h))

    def test_committed_html_matches_build(self):
        tmp = tempfile.mkdtemp()
        try:
            dst = os.path.join(tmp, "tree")
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            urls = [url_of(s, n) for s, n in PAGES] + ["/oge-physics/", "/oge-math/", "/oge-informatics/"]
            r = subprocess.run([sys.executable, "build.py", "--only"] + urls, cwd=dst,
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            for u in urls:
                rel = os.path.join(u.strip("/"), "index.html")
                self.assertEqual(rd(rel), open(os.path.join(dst, rel), encoding="utf-8").read(), "%s stale" % u)
            self.assertEqual(rd("assets", "ai-task-paste.js"),
                             open(os.path.join(dst, "assets", "ai-task-paste.js"), encoding="utf-8").read())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_subject_registry(self):
        self.assertEqual(set(TASKS), set(SUBJECTS))


if __name__ == "__main__":
    unittest.main()
