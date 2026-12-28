# -*- coding: utf-8 -*-
"""S9 19.12: ОГЭ по информатике — хаб /oge-informatics/ и посадочные /oge-informatics/zadanie-13..16/.
Статика собранного HTML: Answer-First первым абзацем, видимый FAQ == FAQPage JSON-LD, Course+Service, факты КИМ ОГЭ 2027
(16 заданий, 150 минут, 21 балл), блок «Разбор по заданиям», форма #task-intake с номером по умолчанию, data-tutor-src,
sitemap/llms, ссылки на хаб, позиционирование («выпускник физического факультета МГУ», без «Преподаватель —» и Praxis).
Общие для всех ОГЭ-посадочных проверки — tests/test_s9_task_landings.py; браузер — tests/test_s9_oge_informatics_e2e.py."""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from task_pages import TASKS, SUBJECTS, url_of, src_of  # noqa: E402

BASE = "https://tutor.podlevskikh.com"
SUBJ = "oge-informatics"
HUB = "/oge-informatics/"
NUMS = [13, 14, 15, 16]
POINTS = {13: 2, 14: 3, 15: 2, 16: 2}
STOP = re.compile(r"без обязательств|бесплатн|преподавател|школ|кипр|лимассол|nyberg|i can|praxis|\$|₽|оплат|"
                  r"отзыв|гарантир|100 ?%|20\+", re.I)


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


def visible_faq(doc):
    return [(text_of(q), text_of(a)) for q, a in re.findall(
        r'<summary class="faq-q">(.*?) <span class="plus">\+</span></summary>\s*<div class="faq-a">(.*?)</div>', doc, re.S)]


def ld_faq(doc):
    faq = [x for x in ld_nodes(doc) if x.get("@type") == "FAQPage"]
    assert len(faq) == 1, len(faq)
    return [(q["name"], q["acceptedAnswer"]["text"]) for q in faq[0]["mainEntity"]]


class TestRegistry(unittest.TestCase):
    def test_subject_and_tasks(self):
        self.assertIn(SUBJ, SUBJECTS)
        self.assertEqual([t["n"] for t in TASKS[SUBJ]], NUMS)
        self.assertEqual({t["n"]: t["points"] for t in TASKS[SUBJ]}, POINTS)
        who = SUBJECTS[SUBJ]["who"]
        self.assertIn("выпускник физического факультета МГУ", who)
        self.assertIn("23 года частного преподавания, 350+ учеников", who)
        self.assertNotIn("Praxis", who)
        fields = ("what", "lead_lose", "points", "lose", "ex_title", "ex_task", "ex_wrong", "ex_right", "lesson", "faq_extra")
        for t in TASKS[SUBJ]:
            for f in fields:
                self.assertIn(f, t, (t["n"], f))
            self.assertEqual(len(t["lose"]), 4, t["n"])
            self.assertEqual(len(t["faq_extra"]), 2, t["n"])

    def test_no_fraction_slash_in_content(self):
        # сайтовые тесты запрещают «цифра/цифра» в тексте
        for t in TASKS[SUBJ]:
            blob = json.dumps(t, ensure_ascii=False)
            self.assertIsNone(re.search(r"\d/\d", blob), t["n"])


class TestHub(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = rd("oge-informatics", "index.html")
        cls.text = text_of(cls.doc)
        cls.own = text_of(cls.doc.split("<footer")[0])   # без общего подвала сайта (в нём Praxis про всего репетитора)

    def test_answer_first_first_paragraph(self):
        body = self.doc[self.doc.index('<div class="prose'):]
        first = text_of(re.search(r"<p\b[^>]*>(.*?)</p>", body, re.S).group(1))
        self.assertTrue(first.startswith("Коротко: репетитор ОГЭ по информатике онлайн:"), first)
        for f in ("16 заданий", "150 минут", "21", "выпускник физического факультета МГУ", "КИМ ОГЭ 2027"):
            self.assertIn(f, first)
        lead = text_of(re.search(r'<p class="lead[^"]*">(.*?)</p>', self.doc, re.S).group(1))
        self.assertTrue(lead.startswith("Репетитор ОГЭ по информатике онлайн:"), lead)

    def test_positioning(self):
        self.assertNotIn("Преподаватель —", self.own)
        self.assertNotIn("Praxis", self.own)
        self.assertIn("выпускник физического факультета МГУ", self.own)
        # S17: «бесплатн…» допустимо только в утверждённой строке «Что дальше» у кнопки быстрой формы
        approved = "предложу время бесплатной 20-минутной диагностики."
        self.assertEqual(self.text.count(approved), 1)
        self.assertIsNone(re.search(r"nyberg|кипр|лимассол|I Can|бесплатн|гарантир", self.text.replace(approved, " "), re.I))

    def test_spec_facts(self):
        for f in ("16 заданий", "21", "150 минут", "13.1", "13.2", "*.odp", "*.odt", "*.ods", "Кумир",
                  "№13, №15 и №16 — до 2 баллов; №14 — до 3 баллов"):
            self.assertIn(f, self.text, f)
        self.assertIn("doc.fipi.ru/oge/demoversii-specifikacii-kodifikatory/2027/inf_9_2027.zip", self.doc)
        self.assertIn("fipi.ru/oge/demoversii-specifikacii-kodifikatory", self.doc)

    def test_faq_visible_equals_jsonld(self):
        vis = visible_faq(self.doc)
        self.assertGreaterEqual(len(vis), 5)
        self.assertEqual(vis, ld_faq(self.doc))

    def test_course_service_breadcrumbs(self):
        nodes = ld_nodes(self.doc)
        types = [x.get("@type") for x in nodes]
        for t in ("Course", "Service", "FAQPage", "BreadcrumbList"):
            self.assertEqual(types.count(t), 1, t)
        course = [x for x in nodes if x["@type"] == "Course"][0]
        self.assertEqual(course["name"], "Подготовка к ОГЭ по информатике (онлайн, 1:1)")
        self.assertEqual(course["provider"]["@id"], BASE + "/#vladimir")
        svc = [x for x in nodes if x["@type"] == "Service"][0]
        self.assertEqual(svc["name"], course["name"])
        bc = [x for x in nodes if x["@type"] == "BreadcrumbList"][0]["itemListElement"]
        self.assertEqual([x["name"] for x in bc], ["Главная", "Подготовка к ОГЭ по информатике"])

    def test_zadaniya_block_and_tiles(self):
        self.assertNotIn("{{", self.doc)
        self.assertEqual(rd("src", "oge-informatics.html").count("{{ZADANIYA}}"), 1)
        block = self.doc[self.doc.index('id="po-zadaniyam"'):]
        block = block[:block.index("</ul>")]
        self.assertEqual(re.findall(r'href="([^"]+)"', block), [url_of(SUBJ, n) for n in NUMS])
        self.assertEqual(re.findall(r'data-hub-tile="([^"]+)"', block), ["oge-informatics-%d" % n for n in NUMS])
        self.assertIn('href="#po-zadaniyam"', self.doc)

    def test_cta_and_forms_like_oge_physics(self):
        self.assertEqual(self.doc.count('id="zayavka"'), 1)
        self.assertIn('data-exam="oge-informatics"', self.doc)
        self.assertEqual(self.doc.count('src="/assets/zayavka.js" defer'), 1)
        self.assertLess(self.doc.index('id="zayavka-open"'), self.doc.index('id="zayavka"'))
        sec = self.doc[self.doc.index('id="zayavka"'):]
        sec = sec[:sec.index("</section>")]
        self.assertIn('<option value="oge-informatics">ОГЭ информатика</option>', sec)
        self.assertEqual(self.doc.count('id="task-intake"'), 1)
        self.assertEqual(self.doc.count("/assets/ai-task-paste.js"), 1)
        self.assertIn('id="programma"', self.doc)
        js = rd("assets", "zayavka.js")
        self.assertIn('"oge-informatics": { exam: "oge", subject: "informatics", label: "ОГЭ информатика" }', js)
        pj = rd("assets", "ai-task-paste.js")
        self.assertRegex(rd("assets", "ph-parse.js"), r'PAGE_EXAM = \{[^}]*"oge-informatics": "oge-informatics"')
        self.assertRegex(pj, r'PROGRAM = \{[^}]*"oge-informatics": 1')
        self.assertRegex(pj, r'\n\s*"oge-informatics",?\n')

    def test_sitemap_llms_links(self):
        sm, llms = rd("sitemap.xml"), rd("llms.txt")
        self.assertRegex(sm, r"<loc>%s</loc>\s*<lastmod>2026-12-25</lastmod>" % re.escape(BASE + HUB))
        self.assertIn("](%s)" % (BASE + HUB), llms)
        # A1 29.12: на английской главной русских ссылок нет — вход с русских страниц
        self.assertNotIn('href="/oge-informatics/"', rd("index.html"))
        for page in (("ege-informatics", "index.html"), ("oge-physics", "index.html"),
                     ("oge-math", "index.html")):
            self.assertIn('href="/oge-informatics/"', rd(*page), page)
        self.assertIn('<link rel="canonical" href="%s" />' % (BASE + HUB), self.doc)
        self.assertIn("<main>", self.doc)

    def test_toc_anchors_exist(self):
        toc = re.search(r"<aside.*?</aside>", self.doc, re.S).group(0)
        ids = set(re.findall(r'\bid="([^"]+)"', self.doc))
        for h in re.findall(r'href="#([^"]+)"', toc):
            self.assertIn(h, ids, h)


class TestTaskPages(unittest.TestCase):
    def test_pages(self):
        sm, llms = rd("sitemap.xml"), rd("llms.txt")
        for n in NUMS:
            doc = rd("oge-informatics", "zadanie-%d" % n, "index.html")
            text = text_of(doc)
            # Answer-First: первый абзац после h1
            self.assertEqual(text_of(re.search(r"<h1\b[^>]*>(.*?)</h1>", doc, re.S).group(1)),
                             "Репетитор по заданию %d ОГЭ по информатике" % n)
            lead = text_of(re.search(r"<p\b[^>]*>(.*?)</p>", doc[doc.index("</h1>"):], re.S).group(1))
            self.assertTrue(lead.startswith("Задание %d ОГЭ по информатике — " % n), lead)
            self.assertIn("до %d баллов" % POINTS[n], lead)
            self.assertIn("ответ — файл", text)
            # FAQ видимый == JSON-LD
            vis = visible_faq(doc)
            self.assertEqual(vis, ld_faq(doc), n)
            self.assertEqual(vis[-1][1], "Занятия веду я, %s. Формат — онлайн, один на один, на русском или английском "
                                         "языке, по всему миру (GMT+2/+3)." % SUBJECTS[SUBJ]["who"])
            # форма с номером по умолчанию
            form = re.findall(r'<form class="task-intake" id="task-intake"[^>]*>', doc)
            self.assertEqual(len(form), 1, n)
            self.assertIn('data-exam="oge-informatics"', form[0])
            self.assertIn('data-task="%d"' % n, form[0])
            # «Записаться»: событие и класс
            links = re.findall(r'<a ([^>]*data-tutor-src="[^"]*"[^>]*)>', doc)
            self.assertEqual(len(links), 1, n)
            self.assertIn('data-tutor-src="%s"' % src_of(SUBJ, n), links[0])
            self.assertEqual(src_of(SUBJ, n), "task-oge-informatics-%d" % n)
            self.assertIn("cta-task", links[0])
            # крошки, соседи, sitemap, llms
            bc = [x for x in ld_nodes(doc) if x["@type"] == "BreadcrumbList"][0]["itemListElement"]
            self.assertEqual([x["name"] for x in bc], ["Главная", "ОГЭ по информатике", "Задание %d" % n])
            others = sorted(set(re.findall(r'href="(/oge-informatics/zadanie-\d+/)"', doc)))
            self.assertEqual(others, sorted(url_of(SUBJ, m) for m in NUMS if m != n))
            u = BASE + url_of(SUBJ, n)
            self.assertRegex(sm, r"<loc>%s</loc>\s*<lastmod>2026-12-19</lastmod>" % re.escape(u))
            self.assertIn("](%s)" % u, llms)
            self.assertIn("inf_9_2027.zip", doc)
            m = STOP.search(text_of(doc.split("<footer")[0]))   # общий подвал сайта — не контент страницы
            self.assertIsNone(m, "%d: %r" % (n, m and m.group(0)))
            self.assertNotIn("Преподаватель —", text)

    def test_task16_example_is_correct_python(self):
        # пример задания 16: верная программа печатает 2 на 24, 54, 7, 0; неверная (счётчик в цикле) — 0
        import io
        import contextlib

        def run(src, data):
            it = iter(data)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                exec(src, {"input": lambda: next(it)})
            return out.getvalue().strip()
        right = "c = 0\nx = int(input())\nwhile x != 0:\n    if x % 3 == 0 and x % 10 == 4:\n        c += 1\n    x = int(input())\nprint(c)\n"
        wrong = "x = int(input())\nwhile x != 0:\n    c = 0\n    if x % 3 == 0 and x % 10 == 4:\n        c += 1\n    x = int(input())\nprint(c)\n"
        data = ["24", "54", "7", "0"]
        self.assertEqual(run(right, data), "2")
        self.assertEqual(run(wrong, data), "0")
        t16 = [t for t in TASKS[SUBJ] if t["n"] == 16][0]
        self.assertIn("ответ — 2", t16["ex_task"])
        self.assertIn("печатает 2", t16["ex_right"])
        self.assertIn("печатает 0", t16["ex_wrong"])


if __name__ == "__main__":
    unittest.main()
