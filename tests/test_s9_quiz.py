# -*- coding: utf-8 -*-
"""S9 17.12: мини-диагностика «Какое задание тянет баллы вниз» (/diagnostika-zadaniy/) — статика.
Данные и разметка — quiz_weak.py; номера заданий сверяются с таблицами экзаменов на хабах и с task_pages.py.
Браузерная часть (360×800, события, предзаполнение формы по ссылке) — tests/test_s9_quiz_e2e.py."""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import quiz_weak as Z  # noqa: E402
from task_pages import TASKS, url_of  # noqa: E402

BASE = "https://tutor.podlevskikh.com"
STOP = re.compile(r"без обязательств|бесплатн|преподавател|школ|кипр|лимассол|nyberg|i can|\$|₽|оплат|отзыв|"
                  r"гарантир|100 ?%|20\+|\d/\d", re.I)
# число заданий и сумма баллов — по сводкам на хабах (src/*.html)
KIM = {"ege-physics": (26, 45), "ege-math": (19, 32), "ege-informatics": (27, 29), "oge-physics": (22, 39), "oge-math": (25, 31)}


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def text_of(doc):
    doc = re.sub(r"<(script|style)\b.*?</\1>", " ", doc, flags=re.S | re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", doc))).strip()


def page():
    return rd("diagnostika-zadaniy", "index.html")


class TestData(unittest.TestCase):
    def test_exams_match_site(self):
        self.assertEqual(set(Z.EXAMS), set(KIM))
        for code, (n, total) in KIM.items():
            self.assertEqual((Z.EXAMS[code]["max_task"], Z.EXAMS[code]["total"]), (n, total), code)
            self.assertIn('data-exam="%s"' % code, rd("src", code + ".html"), code)

    def test_question_counts_and_numbers(self):
        for code, qs in Z.QUESTIONS.items():
            self.assertTrue(6 <= len(qs) <= 8, (code, len(qs)))
            seen = []
            for q in qs:
                self.assertTrue(q["tasks"], code)
                self.assertEqual(q["tasks"], sorted(set(q["tasks"])), (code, q["tasks"]))
                for n in q["tasks"]:
                    self.assertTrue(1 <= n <= KIM[code][0], (code, n))
                self.assertIn(q["link"], q["tasks"], (code, q))
                self.assertIsInstance(q["w"], int)
                self.assertGreater(q["w"], 0)
                seen += q["tasks"]
            self.assertEqual(len(seen), len(set(seen)), "задание в двух вопросах: %s" % code)

    def test_weights_add_up(self):
        for code, qs in Z.QUESTIONS.items():
            s = sum(q["w"] for q in qs)
            if code == "oge-physics":
                self.assertLessEqual(s, KIM[code][1])   # часть 1 в источниках сайта не разложена по баллам
            else:
                self.assertEqual(s, KIM[code][1], code)
                covered = sorted(n for q in qs for n in q["tasks"])
                self.assertEqual(covered, list(range(1, KIM[code][0] + 1)), code)

    def test_known_weights_from_site(self):
        w = {(c, tuple(q["tasks"])): q["w"] for c, qs in Z.QUESTIONS.items() for q in qs}
        self.assertEqual(w[("ege-physics", (24, 25, 26))], 3 + 3 + 4)
        self.assertEqual(w[("ege-physics", (21, 22, 23))], 3 + 2 + 2)
        self.assertEqual(w[("ege-math", (18, 19))], 8)
        self.assertEqual(w[("ege-informatics", (26, 27))], 4)
        self.assertEqual(w[("oge-math", (23, 25))], 4)
        self.assertEqual(w[("oge-physics", (17,))], 3)

    def test_questions_are_not_tasks_and_plain(self):
        for code, qs in Z.QUESTIONS.items():
            for q in qs:
                self.assertTrue(q["text"].startswith("Как у вас с"), q["text"])
                self.assertTrue(q["text"].endswith("?"), q["text"])
                self.assertIsNone(STOP.search(q["text"] + " " + q["why"]), q)

    def test_nums_format(self):
        self.assertEqual(Z.nums([1, 2]), "№1–2")
        self.assertEqual(Z.nums([16]), "№16")
        self.assertEqual(Z.nums([6, 7, 9, 10]), "№6–7, 9–10")
        self.assertEqual(Z.nums([23, 25]), "№23, 25")

    def test_links(self):
        for code, qs in Z.QUESTIONS.items():
            e = Z.EXAMS[code]
            for q in qs:
                u = urllib.parse.urlsplit(Z.link_of(code, q["link"]))
                qp = urllib.parse.parse_qs(u.query)
                self.assertEqual(qp, {"exam": [e["exam"]], "subject": [e["subject"]], "task": [str(q["link"])], "source": ["quiz"]})
                self.assertEqual(u.fragment, "task-intake")
                own = [t["n"] for t in TASKS.get(code, [])]
                want = url_of(code, q["link"]) if q["link"] in own else e["hub"]
                self.assertEqual(u.path, want, (code, q["link"]))
        # у ОГЭ есть посадочные — на них и ведём; у ЕГЭ посадочных по заданию нет — на хаб
        self.assertEqual(urllib.parse.urlsplit(Z.link_of("oge-math", 24)).path, "/oge-math/zadanie-24/")
        self.assertEqual(urllib.parse.urlsplit(Z.link_of("oge-math", 1)).path, "/oge-math/")
        self.assertEqual(urllib.parse.urlsplit(Z.link_of("ege-physics", 26)).path, "/ege-physics/")


class TestBuiltPage(unittest.TestCase):
    def test_all_exams_in_markup(self):
        doc = page()
        for code in Z.DEFAULT_ORDER:
            self.assertEqual(doc.count('<div class="quiz-exam" data-exam="%s"' % code), 1, code)
            block = doc[doc.index('data-exam="%s"' % code):]
            block = block[:block.index('class="quiz-actions"')]
            self.assertEqual(block.count('<li class="quiz-q"'), len(Z.QUESTIONS[code]), code)
            self.assertEqual(block.count('type="radio"'), 3 * len(Z.QUESTIONS[code]), code)
        self.assertEqual(len(re.findall(r'name="quiz-exam" value="([a-z-]+)"', doc)), 5)

    def test_question_links_in_markup(self):
        doc = page()
        for code, qs in Z.QUESTIONS.items():
            for q in qs:
                href = html.escape(Z.link_of(code, q["link"]), quote=True)
                self.assertIn('data-href="%s"' % href, doc)
                self.assertIn('data-src="quiz-%s-%d"' % (code, q["link"]), doc)
                self.assertIn("source=quiz", href)

    def test_head_and_structure(self):
        doc = page()
        self.assertIn('<link rel="canonical" href="%s/diagnostika-zadaniy/" />' % BASE, doc)
        self.assertIn('name="viewport"', doc)
        self.assertEqual(len(re.findall(r"<h1[ >]", doc)), 1)
        self.assertIn("/assets/quiz-weak.js", doc)
        self.assertNotIn("{{", doc)
        self.assertIn("<noscript>", doc)

    def test_no_stopwords(self):
        m = STOP.search(text_of(page()).replace("200/200", ""))
        self.assertIsNone(m, m and m.group(0))

    def test_sitemap_llms(self):
        u = BASE + "/diagnostika-zadaniy/"
        self.assertRegex(rd("sitemap.xml"), r"<loc>%s</loc>\s*<lastmod>%s</lastmod>" % (re.escape(u), Z.LASTMOD))
        self.assertIn("](%s)" % u, rd("llms.txt"))

    def test_hubs_link_to_quiz(self):
        for code in Z.DEFAULT_ORDER:
            self.assertIn("{{QUIZ_LINK}}", rd("src", code + ".html"))
            hub = rd(code, "index.html")
            self.assertNotIn("{{", hub)
            self.assertEqual(hub.count("Не знаете, какое задание проседает?"), 1, code)
            self.assertIn('href="/diagnostika-zadaniy/?exam=%s"' % code, hub)
            self.assertIn("Пройдите диагностику за 2 минуты", hub)
            self.assertLess(hub.index("Не знаете, какое задание"), hub.index('id="task-block"'))

    def test_committed_html_matches_build(self):
        tmp = tempfile.mkdtemp()
        try:
            dst = os.path.join(tmp, "tree")
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            urls = ["/diagnostika-zadaniy/"] + ["/%s/" % c for c in Z.DEFAULT_ORDER]
            r = subprocess.run([sys.executable, "build.py", "--only"] + urls, cwd=dst, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr[-400:])
            for u in urls:
                rel = os.path.join(u.strip("/"), "index.html")
                self.assertEqual(rd(rel), open(os.path.join(dst, rel), encoding="utf-8").read(), "%s stale" % u)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestScripts(unittest.TestCase):
    def test_quiz_js_safe_and_events(self):
        js = rd("assets", "quiz-weak.js")
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "location.href", "fetch(", "XMLHttpRequest", "localStorage"):
            self.assertNotIn(bad, js)
        self.assertIn('"quiz-weak-" + name', js)
        self.assertIn('cta("start-" + current)', js)
        self.assertIn('cta("finish-" + current)', js)
        self.assertIn("window.pdlCta", js)

    def test_site_js_branch_before_answers_bucket(self):
        js = rd("assets", "site.js")
        branch = js.index("quiz-(ege|oge)")
        self.assertLess(branch, js.index('name="to-tutor-answers-"'))

    def test_slug_whitelisted(self):
        self.assertRegex(rd("assets", "ai-task-paste.js"), r'\n\s*"diagnostika-zadaniy",?\n')


if __name__ == "__main__":
    unittest.main()
