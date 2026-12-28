# -*- coding: utf-8 -*-
"""На английском пути нет русских кнопок и ссылок: ни кириллицы в <a>/<button>/input-кнопках, ни переходов на русские
страницы сайта, quiz-ru.html или сайты сети, которые открываются по-русски (RU_SITES).
Список страниц берётся из реестра (lang == "en") плюс index.html, quiz.html: новая английская страница попадает сама.
Не входят только страницы замеров /answers/<slug>/: их HTML намеренно не меняется (хаб /answers/en/ входит).
Исключение: #ru-bridge на главной — скрыт в разметке, его показывает скрипт пришедшим с русских сайтов-источников.
Запуск: python3 build.py && ~/.venv/playwright/bin/python -m pytest tests/test_en_no_ru_buttons.py -q"""
import functools
import html as htmllib
import http.server
import os
import re
import sys
import threading
import unittest
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
from answer_pages import HUB_EN, answer_pages  # noqa: E402
from pages_registry import PAGES  # noqa: E402

try:
    import hermetic_net
    from playwright.sync_api import sync_playwright
    hermetic_net.install()
except ImportError:   # deploy.sh гонит тесты системным python3 без playwright
    sync_playwright = None

HOST = "tutor.podlevskikh.com"
CYR = re.compile("[а-яё]", re.I)
EN_URLS = ["/", "/quiz.html"] + [p["url"] for p in PAGES + answer_pages()
                                 if p["lang"] == "en" and (not p["url"].startswith("/answers/") or p["url"] == HUB_EN)]


ALL_EN = sorted(set(EN_URLS) | {p["url"] for p in PAGES + answer_pages() if p["lang"] == "en"})   # вместе со страницами замеров
# для en-GB открываются по-русски, английской версии по отдельному адресу нет (проверено 29.12.2026)
RU_SITES = {"exam.podlevskikh.com", "calc.podlevskikh.com", "calculators.podlevskikh.com", "olymp.podlevskikh.com"}


def rel(path):
    path = path.lstrip("/")
    return path if path.endswith(".html") else os.path.join(path, "index.html") if path else "index.html"


def read(path):
    with open(os.path.join(ROOT, rel(path)), encoding="utf-8") as f:
        return f.read()


class Controls(HTMLParser):
    """(тег, href, подпись) для ссылок и кнопок; подпись включает value/aria-label/title/alt внутри."""
    def __init__(self):
        super().__init__()
        self.stack, self.found = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        words = " ".join(a.get(k) or "" for k in ("aria-label", "title", "alt"))
        if tag == "input" and a.get("type") in ("button", "submit", "reset"):
            self.found.append([tag, "", words + " " + (a.get("value") or "")])
        for c in self.stack:
            c[2] += " " + words
        if tag in ("a", "button"):
            self.stack.append([tag, a.get("href") or "", words])

    def handle_endtag(self, tag):
        if tag in ("a", "button") and self.stack:
            self.found.append(self.stack.pop())

    def handle_data(self, data):
        for c in self.stack:
            c[2] += data


def controls(src):
    # кнопки quiz.html лежат строками внутри <script>: снимаем сами теги script, а не их содержимое
    p = Controls()
    p.feed(re.sub(r"</?script\b[^>]*>", " ", re.sub(r"<!--.*?-->", "", src, flags=re.S)))
    p.close()
    return p.found


def problem(url, href, text):
    """Чем плох элемент управления на странице url; None — всё в порядке."""
    if CYR.search(htmllib.unescape(text)):
        return "кириллица"
    if not href or href.startswith(("#", "mailto:", "tel:")) or "${" in href:
        return None
    u = urlsplit(urljoin("https://%s%s" % (HOST, url), href))
    if u.path.endswith("quiz-ru.html"):
        return "русский квиз"
    if u.hostname in RU_SITES:
        return "сайт открывается по-русски"
    if u.hostname == HOST:
        lang = re.search(r'<html[^>]*\blang="([a-z]+)', read(u.path))
        if not lang or lang.group(1) != "en":
            return "русская страница"
    return None


class TestStatic(unittest.TestCase):
    def test_list_covers_known_pages(self):
        for u in ("/", "/quiz.html", "/ib-physics-tutor/", "/ap-physics-tutor/", "/igcse-physics-0625/", "/en/praxis/",
                  "/en/physics-tutor-online/", "/en/privacy/", "/blog/ib-physics-paper-2/", "/answers/en/",
                  "/a-level-physics-tutor/"):
            self.assertIn(u, EN_URLS)

    def test_no_russian_controls(self):
        for url in EN_URLS:
            src = read(url)
            if url == "/":
                src, n = re.subn(r'<div id="ru-bridge" hidden .*?</div>', "", src, flags=re.S)
                self.assertEqual(n, 1, "#ru-bridge обязан быть скрыт в разметке")
            found = controls(src)
            self.assertGreater(len(found), 3, url)
            bad = [(why, href, " ".join(text.split())[:60]) for _, href, text in found
                   for why in [problem(url, href, text)] if why]
            with self.subTest(url=url):
                self.assertEqual(bad, [])

    def test_no_network_footer_script(self):
        """network-footer.js вставляет русские ссылки; вместо него на EN — assets/alive.js с тем же счётчиком."""
        self.assertGreater(len(ALL_EN), len(EN_URLS))
        for url in ALL_EN:
            with self.subTest(url=url):
                src = read(url)
                self.assertNotIn("network-footer.js", src)
                self.assertEqual(src.count('<script defer src="/assets/alive.js"></script>'), 1)
        for p in PAGES + answer_pages():
            if p["lang"] == "ru":
                self.assertEqual(read(p["url"]).count("/a/static/network-footer.js"), 1, p["url"])
        js = open(os.path.join(ROOT, "assets", "alive.js"), encoding="utf-8").read()
        self.assertIn("'/alive@' : '/alive-in@'", js)
        self.assertNotIn("createElement", js)

    def test_blog_index_promises_no_ege(self):
        src = read("/blog/")
        # title, все meta и описание блога в JSON-LD; knowsAbout автора (предметы репетитора) не трогаем
        head = " ".join(re.findall(r'<title>.*?</title>|<meta [^>]*>|"description": "[^"]*"', src)) + src.split('id="top"')[1].split("</section>")[0]
        self.assertNotRegex(head, r"ЕГЭ|\bEGE\b")

    def test_checker_catches(self):
        for href, text in (("/x", "Записаться"), ("quiz-ru.html", "Quiz"), ("/ege-physics/", "EGE"),
                           ("https://exam.podlevskikh.com/", "Forecast"),
                           ("https://calculators.podlevskikh.com", "Calculators"), ("https://olymp.podlevskikh.com/", "Olympiads")):
            self.assertIsNotNone(problem("/", href, text), (href, text))
        self.assertIsNone(problem("/", "/ib-physics-tutor/", "IB"))
        self.assertEqual(controls('<input type="submit" value="Да"><button>Нет</button>'),
                         [["input", "", " " * 3 + "Да"], ["button", "", "  Нет"]])


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


@unittest.skipIf(sync_playwright is None, "playwright не установлен")
class TestBrowser(unittest.TestCase):
    """Живой DOM после скриптов: англоязычный посетитель без referrer. Наружу ничего не уходит."""
    def test_no_visible_russian_controls(self):
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = "http://127.0.0.1:%d" % srv.server_port
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            for url in ("/", "/a-level-physics-tutor/"):
                ctx = br.new_context(locale="en-GB", viewport={"width": 1366, "height": 768})
                ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
                pg = ctx.new_page()
                self.assertEqual(pg.goto(base + url, wait_until="load").status, 200, url)
                pg.wait_for_timeout(500)
                items = pg.evaluate("""() => [...document.querySelectorAll(
                    'a,button,select,input[type=button],input[type=submit]')]
                    .filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden')
                    .map(e => [e.getAttribute('href') || '', (e.innerText || '') + ' ' + (e.value || '') + ' ' +
                               (e.getAttribute('aria-label') || '')])""")
                self.assertGreater(len(items), 10, url)
                bad = [(why, h, t[:60]) for h, t in items for why in [problem(url, h, t)] if why]
                with self.subTest(url=url):
                    self.assertEqual(bad, [])
                    self.assertTrue(pg.is_visible("#zq-form"))
                    self.assertFalse(pg.locator("#ru-bridge").is_visible())
                ctx.close()
            br.close()


if __name__ == "__main__":
    unittest.main()
