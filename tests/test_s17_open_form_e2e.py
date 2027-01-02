# -*- coding: utf-8 -*-
"""S17 02.01.2027: форма заявки на /physics-tutor-online/ и /repetitor-po-ekzamenu/ видна всем, а не только по ph-ссылке.
Автор-карточка и полоса ссылок network-footer.js всех сайтов ведут на /physics-tutor-online/?from=<сайт>: формы там не было."""
import functools
import http.server
import json
import os
import re
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("/physics-tutor-online/", "/repetitor-po-ekzamenu/")
FROM_SITES = ("calc", "physics", "python", "my", "vuzy", "olymp")
SIZES = ((360, 800), (1366, 768))
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type"}


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Markup(unittest.TestCase):
    def test_form_in_static_html(self):
        for page in PAGES:
            with open(os.path.join(ROOT, page.strip("/"), "index.html"), encoding="utf-8") as f:
                html = f.read()
            with self.subTest(page):
                for el in ("zayavka", "zayavka-form"):
                    tag = re.search(r'<[^>]*\bid="%s"[^>]*>' % el, html).group(0)
                    self.assertNotRegex(tag, r"\shidden\b")
                # до скрипта отправка выключена: иначе браузер унёс бы контакт в адрес страницы
                self.assertRegex(re.search(r'<button[^>]*id="zv-send"[^>]*>', html).group(0), r"\sdisabled\b")


class OpenForm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.pw = sync_playwright().start()
        cls.br = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def open(self, path, size, referer=None, js=True):
        ctx = self.br.new_context(viewport={"width": size[0], "height": size[1]}, java_script_enabled=js)
        self.addCleanup(ctx.close)
        pg, leads, hits = ctx.new_page(), [], []

        def route(rt):
            u = urllib.parse.urlsplit(rt.request.url)
            if u.hostname == "127.0.0.1":
                return rt.continue_()
            if u.path == "/lead":
                if rt.request.method == "POST":
                    leads.append(json.loads(rt.request.post_data))
                return rt.fulfill(status=200, content_type="application/json", headers=CORS, body='{"ok":true}')
            if u.path == "/count":
                hits.append(urllib.parse.parse_qs(u.query).get("p", [""])[0].split("/", 1)[-1])
            return rt.abort()
        ctx.route("**/*", route)
        pg.goto("http://127.0.0.1:%d%s" % (self.srv.server_port, path), wait_until="load",
                **({"referer": referer} if referer else {}))
        return pg, leads, hits

    def send(self, pg, p="zv", contact="#zv-email"):
        pg.add_style_tag(content="html{scroll-behavior:auto!important}"
                                 ".reveal{opacity:1!important;transform:none!important;transition:none!important}")
        pg.fill(contact, "@tester_open")
        pg.check("#%s-consent" % p)
        pg.click("#%s-send" % p)
        pg.wait_for_selector("#%s-done" % p, state="visible")

    def test_author_card_path(self):
        """Клик по автор-карточке сайта -> форма в первом экране -> ввод -> отправка, источник в заявке."""
        for size in SIZES:
            for site in FROM_SITES:
                with self.subTest(site=site, size=size):
                    pg, leads, hits = self.open(PAGES[0] + "?from=" + site, size, "https://%s.podlevskikh.com/" % site)
                    self.assertEqual(pg.evaluate("scrollY"), 0)
                    for i in ("#zv-exam", "#zv-email", "#zv-send", "#zv-next"):
                        self.assertTrue(pg.is_visible(i), i)
                        self.assertLessEqual(pg.eval_on_selector(i, "e => e.getBoundingClientRect().bottom"), size[1], i)
                    self.assertEqual(pg.inner_text("#zayavka h2"), "Заявка репетитору")
                    self.assertEqual(pg.input_value("#zv-exam"), "")
                    self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), size[0])
                    self.send(pg)
                    self.assertEqual(len(leads), 1)
                    self.assertEqual((leads[0]["contact"], leads[0]["source_site"], leads[0]["utm_source"]),
                                     ("@tester_open", "tutor/physics-tutor-online", site + ".podlevskikh.com"))
                    self.assertNotIn("exam", leads[0])
                    for stage in ("shown", "start", "sent"):
                        self.assertEqual(hits.count("tutor-zayavka-form-%s-all" % stage), 1, (stage, hits))

    def test_direct_and_junk(self):
        for page in PAGES:
            for q in ("", "?source=evil", "?exam=xx&subject=yy"):
                with self.subTest(page + q):
                    pg, leads, _ = self.open(page + q, SIZES[0])
                    self.assertTrue(pg.is_visible("#zv-send"))
                    pg.select_option("#zv-exam", "oge-math")
                    self.send(pg)
                    self.assertEqual((leads[0]["exam"], leads[0]["subject"]), ("oge", "math"))

    def test_choice_before_script_kept(self):
        """Медленная сеть: экзамен выбран до загрузки zayavka.js — скрипт его не стирает."""
        for page in PAGES:
            for q in ("?from=vuzy", "?source=physics&exam=ege&subject=physics"):
                with self.subTest(page + q):
                    pg, leads, _ = self.open(page, SIZES[0], js=True)
                    held = []
                    pg.route("**/assets/zayavka.js*", lambda rt, _req, got=held: got.append(rt))
                    pg.goto("http://127.0.0.1:%d%s%s" % (self.srv.server_port, page, q), wait_until="commit")
                    pg.wait_for_selector("#zv-next")
                    self.assertEqual(pg.input_value("#zv-exam"), "")
                    self.assertTrue(pg.is_disabled("#zv-send"))
                    pg.select_option("#zv-exam", "oge-math")
                    for _ in range(100):
                        if held:
                            break
                        pg.wait_for_timeout(100)
                    held[0].continue_()
                    pg.wait_for_selector("#zv-send:enabled")
                    self.assertEqual(pg.input_value("#zv-exam"), "oge-math")
                    self.send(pg)
                    self.assertEqual((leads[0]["exam"], leads[0]["subject"]), ("oge", "math"))

    def test_without_js(self):
        for page in PAGES:
            pg, _, _ = self.open(page, SIZES[0], js=False)
            self.assertTrue(pg.is_visible("#zv-tg") and pg.is_visible("#zv-wa"), page)
            self.assertTrue(pg.is_disabled("#zv-send"), page)

    def test_form_does_not_jump(self):
        """Скрипт не двигает страницу: форма стоит в разметке, а не появляется."""
        for page in PAGES:
            static = self.open(page, SIZES[0], js=False)[0]
            live = self.open(page, SIZES[0])[0]
            look = "e => Math.round(e.getBoundingClientRect().bottom + scrollY)"
            self.assertAlmostEqual(static.eval_on_selector("#zayavka", look), live.eval_on_selector("#zayavka", look),
                                   delta=2, msg=page)

    def test_home_russian_for_russian_sites(self):
        for path, ref in (("/?utm_source=vuzy&utm_medium=netband", "https://vuzy.podlevskikh.com/"),
                          ("/?utm_source=olymp.podlevskikh.com", "https://olymp.podlevskikh.com/"),
                          ("/", "https://calculators.podlevskikh.com/")):
            for size in SIZES:
                with self.subTest(ref=ref, size=size):
                    pg, leads, _ = self.open(path, size, ref)
                    self.assertEqual(pg.inner_text("#zq-send"), "Оставить заявку")
                    self.assertLessEqual(pg.eval_on_selector("#zq-send", "e => e.getBoundingClientRect().bottom"), size[1])
                    self.send(pg, "zq", "#zq-contact")
                    self.assertEqual(len(leads), 1)
        for ref in (None, "https://praxis.podlevskikh.com/", "https://evil.com/vuzy.podlevskikh.com"):
            self.assertEqual(self.open("/", SIZES[0], ref)[0].inner_text("#zq-send"), "Send request", ref)


if __name__ == "__main__":
    unittest.main()
