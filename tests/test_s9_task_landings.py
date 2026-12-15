# -*- coding: utf-8 -*-
"""S9: 14 посадочных по заданиям (ЕГЭ физика 24-26, математика 13-19, информатика 24-27).
Тесты написаны из контракта ТЗ, не из реализации. Страницы собираются `python3 build.py` в <url>index.html.
Часть 1 (разметка, JSON-LD, sitemap, llms.txt, хабы, справочник) работает без браузера.
Часть 2 (Playwright 360x800, предзаполнение #task-intake): нет playwright = честный SKIP при запуске системным
python3 (deploy.sh), под pytest в venv ~/.venv/playwright/bin/python отсутствие playwright = красный тест."""
import functools
import html
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import unittest
import urllib.parse
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import task_intake_smoke as S  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

BASE = "https://tutor.podlevskikh.com"
PID = BASE + "/#vladimir"
EXAM_BASE = "https://exam.podlevskikh.com/"
HUBS = {"ege-physics": range(24, 27), "ege-math": range(13, 20), "ege-informatics": range(24, 28)}
LANDINGS = [(h, n) for h, ns in HUBS.items() for n in ns]
URLS = ["/%s/zadanie-%d/" % (h, n) for h, n in LANDINGS]
JSON_PATH = os.path.join(ROOT, "data", "task_landings.json")


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def page(hub, n):
    return rd("%s/zadanie-%d/index.html" % (hub, n))


def norm(s):
    return " ".join(html.unescape(s).split())


class Visible(HTMLParser):
    SKIP = {"script", "style", "head", "template", "noscript"}
    INLINE = {"a", "b", "i", "em", "strong", "span", "sup", "sub", "code", "u", "small", "mark", "abbr", "nobr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip, self.out = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag not in self.INLINE:
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag not in self.INLINE:
            self.out.append(" ")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def visible(doc):
    p = Visible()
    p.feed(doc)
    p.close()
    return norm("".join(p.out))


def ld_nodes(doc):
    """Все JSON-LD узлы (рекурсивно); невалидный JSON = падение теста."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            out.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    blocks = re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', doc, re.S | re.I)
    for b in blocks:
        walk(json.loads(b))
    return out


def of_type(nodes, t):
    return [d for d in nodes if t in (d.get("@type") if isinstance(d.get("@type"), list) else [d.get("@type")])]


class Strip(HTMLParser):
    """Находит первый <p> после h1 и содержимое/потомков элемента id=oshibki."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = 0
        self.after_h1 = False
        self.first_p = None
        self._in_p = False
        self._p = []
        self.depth = 0
        self.osh_tag = None
        self.osh_depth = 0
        self.osh_text = []
        self.osh_li = 0
        self.osh_links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if tag == "p" and self.after_h1 and self.first_p is None:
            self._in_p = True
        if a.get("id") == "oshibki" and self.osh_tag is None:
            self.osh_tag, self.osh_depth = tag, 1
            return
        if self.osh_tag:
            if tag == self.osh_tag:
                self.osh_depth += 1
            if tag == "li":
                self.osh_li += 1
            if tag == "a" and a.get("href"):
                self.osh_links.append(a["href"])

    def handle_endtag(self, tag):
        if tag == "h1":
            self.after_h1 = True
        if tag == "p" and self._in_p:
            self._in_p = False
            self.first_p = norm("".join(self._p))
        if self.osh_tag and tag == self.osh_tag:
            self.osh_depth -= 1
            if self.osh_depth == 0:
                self.osh_tag = None

    def handle_data(self, data):
        if self._in_p:
            self._p.append(data)
        if self.osh_tag:
            self.osh_text.append(data)


def strip(doc):
    p = Strip()
    p.feed(doc)
    p.close()
    return p


class TestLandingsStatic(unittest.TestCase):
    def each(self):
        for hub, n in LANDINGS:
            yield hub, n, "/%s/zadanie-%d/" % (hub, n), page(hub, n)

    def test_fourteen_landings_exist(self):
        self.assertEqual(len(LANDINGS), 14)
        for hub, n in LANDINGS:
            self.assertTrue(os.path.isfile(os.path.join(ROOT, hub, "zadanie-%d" % n, "index.html")), (hub, n))

    def test_single_h1_with_task(self):
        for hub, n, url, doc in self.each():
            h1s = re.findall(r"<h1\b[^>]*>(.*?)</h1>", doc, re.S | re.I)
            self.assertEqual(len(h1s), 1, url)
            self.assertIn("Репетитор по заданию %d" % n, norm(re.sub(r"<[^>]+>", "", h1s[0])), url)

    def test_first_paragraph_after_h1(self):
        for hub, n, url, doc in self.each():
            p = strip(doc).first_p
            self.assertIsNotNone(p, url)
            self.assertIn("Владимир Подлевских", p, url)
            self.assertRegex(p, r"(?<!\d)%d(?!\d)" % n, url)

    def test_mistakes_block(self):
        for hub, n, url, doc in self.each():
            self.assertEqual(doc.count('id="oshibki"'), 1, url)
            s = strip(doc)
            self.assertIn("Типовые ошибки в задании %d" % n, visible(doc), url)
            self.assertGreaterEqual(s.osh_li, 2, url)
            # ссылка на exam.podlevskikh.com внутри блока или рядом (после него, до конца следующих 3000 символов)
            i = doc.index('id="oshibki"')
            near = doc[i:i + 6000]
            self.assertRegex(" ".join(s.osh_links) + near, r"https://exam\.podlevskikh\.com/(zadanie|razbor)/", url)

    def test_jsonld_faq_breadcrumb_service(self):
        for hub, n, url, doc in self.each():
            nodes = ld_nodes(doc)
            vis = visible(doc)
            faqs = of_type(nodes, "FAQPage")
            self.assertEqual(len(faqs) >= 1, True, url)
            qs = of_type(nodes, "Question")
            self.assertGreaterEqual(len(qs), 4, url)
            for q in qs:
                name = norm(q["name"])
                ans = norm(re.sub(r"<[^>]+>", " ", q["acceptedAnswer"]["text"]))
                self.assertIn(name, vis, "вопрос не виден: %s %s" % (url, name))
                self.assertIn(ans, vis, "ответ не виден: %s %s" % (url, name))
            bcs = of_type(nodes, "BreadcrumbList")
            self.assertGreaterEqual(len(bcs), 1, url)
            items = sorted(bcs[0]["itemListElement"], key=lambda e: e["position"])
            last = items[-1]
            target = last.get("item")
            target = target.get("@id") if isinstance(target, dict) else target
            self.assertEqual(target, BASE + url, url)
            svc = of_type(nodes, "Service")
            self.assertGreaterEqual(len(svc), 1, url)
            self.assertTrue(any((s.get("provider") or {}).get("@id") == PID for s in svc), url)

    def test_canonical_and_unique_titles(self):
        titles = []
        for hub, n, url, doc in self.each():
            m = re.findall(r'<link\b[^>]*rel=["\']canonical["\'][^>]*>', doc, re.I)
            self.assertEqual(len(m), 1, url)
            self.assertEqual(re.search(r'href=["\']([^"\']+)', m[0]).group(1), BASE + url, url)
            t = re.search(r"<title>(.*?)</title>", doc, re.S).group(1)
            titles.append(norm(t))
        self.assertTrue(all(titles))
        self.assertEqual(len(set(titles)), 14, titles)

    def test_task_intake_present(self):
        for hub, n, url, doc in self.each():
            self.assertEqual(doc.count('id="task-intake"'), 1, url)

    def test_sitemap_and_llms(self):
        sm = rd("sitemap.xml")
        llms = rd("llms.txt")
        for u in URLS:
            self.assertIn("<loc>" + BASE + u + "</loc>", sm, u)
            self.assertTrue(BASE + u in llms or u in llms, u)

    def test_hubs_link_all_landings(self):
        for hub, ns in HUBS.items():
            doc = rd(hub + "/index.html")
            hrefs = set(re.findall(r'href=["\']([^"\'#?]+)', doc))
            for n in ns:
                u = "/%s/zadanie-%d/" % (hub, n)
                self.assertTrue({u, BASE + u, "zadanie-%d/" % n, "./zadanie-%d/" % n} & hrefs, (hub, n))

    def _records(self):
        self.assertTrue(os.path.isfile(JSON_PATH), "нет data/task_landings.json")
        with open(JSON_PATH, encoding="utf-8") as f:
            data = json.load(f)
        recs = list(data.values()) if isinstance(data, dict) and not isinstance(data.get("tasks", data.get("landings")), list) \
            else (data if isinstance(data, list) else data.get("tasks", data.get("landings")))
        return data, recs

    def test_reference_has_14_records(self):
        _, recs = self._records()
        self.assertEqual(len(recs), 14, "ожидалось 14 записей в data/task_landings.json")

    def test_mistakes_come_from_reference(self):
        _, recs = self._records()

        def strings(o):
            if isinstance(o, str):
                yield o
            elif isinstance(o, dict):
                for v in o.values():
                    yield from strings(v)
            elif isinstance(o, list):
                for v in o:
                    yield from strings(v)

        def mistakes(rec):
            for k in ("mistakes", "mistake"):
                if isinstance(rec, dict) and k in rec:
                    return [s for s in strings(rec[k]) if len(s.strip()) > 3]
            return None

        for hub, n in LANDINGS:
            rec = None
            for r in recs:
                if not isinstance(r, dict):
                    continue
                vals = json.dumps(r, ensure_ascii=False)
                if (str(r.get("task")) == str(n) or str(r.get("n")) == str(n) or str(r.get("number")) == str(n)
                        or r.get("slug") == "zadanie-%d" % n) and (hub in vals or r.get("hub") == hub or r.get("subject") in hub):
                    rec = r
                    break
            self.assertIsNotNone(rec, "запись для %s задание %d не найдена (ожидаются ключи task|n|number и hub|subject)" % (hub, n))
            ms = mistakes(rec)
            self.assertTrue(ms, "в записи %s/%d нет ключа mistake/mistakes с текстом" % (hub, n))
            vis = visible(page(hub, n))
            self.assertTrue(any(norm(m) in vis for m in ms), "ни одна ошибка из справочника не видна на %s/zadanie-%d/" % (hub, n))


class TestLandingsBrowser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
        handler.log_message = lambda *a, **k: None
        socketserver.TCPServer.allow_reuse_address = True
        cls.httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_address[1]
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        for p in S.STATIC:
            S._cache["https://stats.podlevskikh.com" + p] = b""
        cls.pw = S.sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def open(self, path):
        hits = []
        ctx = S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(self.base + path)
        S.settle(pg)
        self.assertEqual(errs, [], path)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, path)
        return pg

    def body(self, pg):
        href = pg.get_attribute("#task-mail", "href")
        return urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]

    def test_a_math_defaults_from_page(self):
        pg = self.open("/ege-math/zadanie-15/")
        self.assertEqual(pg.input_value("#task-number"), "15")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.value"), "ege-math")
        text = pg.eval_on_selector("#task-exam", "e=>e.options[e.selectedIndex].textContent")
        self.assertTrue(text.startswith("ЕГЭ математика"), text)
        self.assertIn("№15", self.body(pg))

    def test_b_physics_source_param(self):
        pg = self.open("/ege-physics/zadanie-24/?source=physics")
        self.assertEqual(pg.input_value("#task-number"), "24")
        body = self.body(pg)
        self.assertIn("Источник: physics", body)
        self.assertIn("№24", body)

    def test_c_url_param_beats_page_default(self):
        pg = self.open("/ege-informatics/zadanie-27/?task=25")
        self.assertEqual(pg.input_value("#task-number"), "25")
        self.assertIn("№25", self.body(pg))
        self.assertNotIn("№27", self.body(pg))

    def test_e_hub_without_params_has_no_leaked_defaults(self):
        pg = self.open("/ege-physics/")
        n = pg.locator("#task-number")
        self.assertTrue(n.count() == 0 or n.input_value() == "", "дефолт номера задания протёк на хаб")
        self.assertNotIn("Задание:", self.body(pg))


if __name__ == "__main__":
    unittest.main()
