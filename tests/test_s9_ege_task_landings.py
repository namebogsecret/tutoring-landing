# -*- coding: utf-8 -*-
"""S9 17.12: посадочные «Репетитор по заданию N ЕГЭ» (22 страницы: физика 21–26, профильная математика 13–19,
информатика 19–27). Статика собранного HTML: Answer-First, видимый FAQ == FAQPage JSON-LD, BreadcrumbList,
Course+Service, форма #task-intake с data-exam/data-task, событие клика, ссылка на справочник exam, перелинковка,
sitemap, llms.txt, снапшот data/task_landings.json. Браузер (360×800, prefill) — test_s9_ege_task_landings_e2e.py."""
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
from task_pages import EGE_TASKS, EGE_SUBJECTS, url_of, src_of  # noqa: E402

BASE = "https://tutor.podlevskikh.com"
EXPECT = {"ege-physics": list(range(21, 27)), "ege-math": list(range(13, 20)), "ege-informatics": list(range(19, 28))}
PAGES = [(s, r["number"]) for s in EGE_TASKS for r in EGE_TASKS[s]]
PO = {s: EGE_SUBJECTS[s]["po"] for s in EGE_SUBJECTS}
CRUMB = {"ege-physics": "ЕГЭ по физике", "ege-math": "ЕГЭ по математике (профиль)", "ege-informatics": "ЕГЭ по информатике"}
# маркетинговые стоп-слова клиентских текстов (термины справочника вроде «гарантированно выигрывает» сюда не входят)
STOP = re.compile(r"без обязательств|бесплатн|преподавател|кипр|лимассол|nyberg|i can|\$|₽|оплат|отзыв|20\+", re.I)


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


class TestEgeLandings(unittest.TestCase):
    def test_22_pages_and_numbers(self):
        self.assertEqual(len(PAGES), 22)
        for s, nums in EXPECT.items():
            self.assertEqual([r["number"] for r in EGE_TASKS[s]], nums)
        for s, n in PAGES:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, url_of(s, n).strip("/"), "index.html")), (s, n))

    def test_snapshot_shape(self):
        snap = json.loads(rd("data", "task_landings.json"))
        self.assertEqual(sorted(snap), sorted("%s/%d" % p for p in PAGES))
        for k, rec in snap.items():
            self.assertEqual(rec["attribution_url"], "https://exam.podlevskikh.com/zadanie/" + k)
            for f in ("topic", "answer_first", "how_to_solve", "example", "mistakes", "prep_plan", "faq", "source"):
                self.assertTrue(rec[f], (k, f))

    def test_answer_first_h1_and_lead(self):
        for s, n in PAGES:
            rec = [r for r in EGE_TASKS[s] if r["number"] == n][0]
            doc = built(s, n)
            h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>", doc, re.S)
            self.assertEqual(len(h1), 1, (s, n))
            self.assertEqual(text_of(h1[0]), "Репетитор по заданию %d ЕГЭ %s" % (n, PO[s]))
            lead = text_of(re.search(r"<p\b[^>]*>(.*?)</p>", doc[doc.index("</h1>"):], re.S).group(1))
            self.assertEqual(lead, text_of(html.escape(re.sub(r"(?<=\d)/(?=\d)", "⁄", rec["answer_first"]))), (s, n))
            self.assertIn(str(n), lead)

    def test_sections_and_content_from_data(self):
        for s, n in PAGES:
            rec = [r for r in EGE_TASKS[s] if r["number"] == n][0]
            doc = built(s, n)
            for i in ("kak-reshat", "teryayut", "primer", "na-zanyatii", "task-block", "drugie", "istochniki"):
                self.assertIn('id="%s"' % i, doc, (s, n, i))
            self.assertEqual(doc.count("<ol>\n        <li>"), 3, (s, n))   # схема, решение примера, план
            self.assertEqual(len(re.findall(r"<em>Как исправить:</em>", doc)), len(rec["mistakes"]), (s, n))
            self.assertIn("<strong>Ответ.</strong>", doc)

    def test_no_stopwords(self):
        for s, n in PAGES:
            t = text_of(built(s, n))
            m = STOP.search(t)
            self.assertIsNone(m, "%s %d: %r" % (s, n, m and m.group(0)))
            self.assertNotRegex(t.replace("200/200", ""), r"\d/\d")   # дроби — через ⁄ (правило сайта)

    def test_backlink_to_exam_reference(self):
        for s, n in PAGES:
            doc = built(s, n)
            body = doc[doc.index('class="exam-backlink"'):]
            href = re.search(r'href="([^"]+)"', body).group(1).replace("&amp;", "&")
            self.assertTrue(href.startswith("https://exam.podlevskikh.com/zadanie/%s/%d?" % (s, n)), href)
            self.assertIn("utm_source=tutor", href)
            self.assertIn("exam.podlevskikh.com: задание %d" % n, text_of(doc))

    def test_faq_visible_equals_jsonld(self):
        for s, n in PAGES:
            doc = built(s, n)
            vis = [(text_of(q), text_of(a)) for q, a in re.findall(
                r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*<div class="faq-a">(.*?)</div>',
                doc, re.S)]
            self.assertTrue(6 <= len(vis) <= 8, (s, n, len(vis)))
            faq = [x for x in ld_nodes(doc) if x.get("@type") == "FAQPage"]
            self.assertEqual(len(faq), 1)
            ld = [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]]
            self.assertEqual(vis, ld, (s, n))

    def test_breadcrumbs_course_service(self):
        for s, n in PAGES:
            nodes = ld_nodes(built(s, n))
            types = [x.get("@type") for x in nodes]
            for t in ("Course", "Service", "FAQPage", "BreadcrumbList"):
                self.assertEqual(types.count(t), 1, (s, n, t))
            bc = [x for x in nodes if x["@type"] == "BreadcrumbList"][0]["itemListElement"]
            self.assertEqual([x["name"] for x in bc], ["Главная", CRUMB[s], "Задание %d" % n])
            self.assertEqual([x.get("item") for x in bc], [BASE + "/", BASE + "/%s/" % s, None])
            course = [x for x in nodes if x["@type"] == "Course"][0]
            self.assertEqual(course["provider"]["@id"], BASE + "/#vladimir")
            self.assertIn("задания %d ЕГЭ" % n, course["name"])

    def test_task_intake_form_defaults(self):
        for s, n in PAGES:
            doc = built(s, n)
            forms = re.findall(r'<form class="task-intake" id="task-intake"[^>]*>', doc)
            self.assertEqual(len(forms), 1, (s, n))
            self.assertIn('data-exam="%s"' % s, forms[0])
            self.assertIn('data-task="%d"' % n, forms[0])
            self.assertEqual(doc.count("/assets/ai-task-paste.js"), 1)

    def test_book_button_event_and_cta_class(self):
        for s, n in PAGES:
            doc = built(s, n)
            links = re.findall(r'<a ([^>]*data-tutor-src="task-[^"]*"[^>]*)>(.*?)</a>', doc)
            self.assertEqual(len(links), 1, (s, n))
            attrs, label = links[0]
            self.assertIn('data-tutor-src="task-%s-%d"' % (s, n), attrs)
            self.assertEqual(src_of(s, n), "task-%s-%d" % (s, n))
            self.assertIn('href="#task-intake"', attrs)
            self.assertIn("cta-task", attrs)
            self.assertNotIn("data-cta", attrs)
            self.assertTrue(text_of(label).startswith("Записаться на разбор задания %d" % n))

    def test_slugs_whitelisted_for_form_event(self):
        js = rd("assets", "ai-task-paste.js")
        for s, n in PAGES:
            self.assertRegex(js, r'\n\s*"%s-zadanie-%d",?\n' % (s, n))

    def test_hub_and_sibling_links(self):
        for s in EGE_TASKS:
            hub = rd(s, "index.html")
            self.assertEqual(rd("src", s + ".html").count("{{ZADANIYA}}"), 1)
            self.assertNotIn("{{", hub)
            block = hub[hub.index('id="po-zadaniyam"'):]
            block = block[:block.index("</ul>")]
            self.assertEqual(re.findall(r'href="([^"]+)"', block), [url_of(s, r["number"]) for r in EGE_TASKS[s]])
            for r in EGE_TASKS[s]:
                doc = built(s, r["number"])
                others = re.findall(r'href="(/%s/zadanie-\d+/)"' % s, doc)
                self.assertEqual(sorted(set(others)), sorted(url_of(s, x["number"]) for x in EGE_TASKS[s] if x["number"] != r["number"]))
                self.assertIn('href="/%s/#programma"' % s, doc)

    def test_sitemap_llms(self):
        sm, llms = rd("sitemap.xml"), rd("llms.txt")
        for s, n in PAGES:
            u = BASE + url_of(s, n)
            self.assertRegex(sm, r"<loc>%s</loc>" % re.escape(u))
            self.assertIn("](%s)" % u, llms)

    def test_canonical_and_toc(self):
        for s, n in PAGES:
            doc = built(s, n)
            self.assertIn('<link rel="canonical" href="%s%s" />' % (BASE, url_of(s, n)), doc)
            toc = re.search(r"<aside.*?</aside>", doc, re.S).group(0)
            ids = set(re.findall(r'\bid="([^"]+)"', doc))
            for h in re.findall(r'href="#([^"]+)"', toc):
                self.assertIn(h, ids, (s, n, h))

    def test_committed_html_matches_build(self):
        tmp = tempfile.mkdtemp()
        try:
            dst = os.path.join(tmp, "tree")
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            urls = [url_of(s, n) for s, n in PAGES] + ["/%s/" % s for s in EGE_TASKS]
            r = subprocess.run([sys.executable, "build.py", "--only"] + urls, cwd=dst, capture_output=True, text=True, timeout=180)
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            for u in urls:
                rel = os.path.join(u.strip("/"), "index.html")
                with open(os.path.join(dst, rel), encoding="utf-8") as f:
                    self.assertEqual(rd(rel), f.read(), "%s stale" % u)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
