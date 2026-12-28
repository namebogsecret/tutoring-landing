# -*- coding: utf-8 -*-
"""S9, мессенджер рядом с #zayavka (разделы A и B контракта). Тесты написаны ИЗ контракта, не из реализации.
Статика идёт всегда (deploy.sh гонит системным python3), браузерная часть — только с playwright.
Всё внешнее перехвачено (tools/task_intake_smoke.context), в боевую статистику и /lead ничего не уходит.
Запуск: ~/.venv/playwright/bin/python -m pytest tests/test_s9_messenger.py"""
import json
import os
import re
import sys
import unittest
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
try:
    import test_s9_first_screen as F  # noqa: E402  обвязка браузера: сервер, перехват сети, events
except ImportError:
    F = None
    print("SKIP браузерной части: playwright не установлен")

RU = ("ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics")
PAGES = RU + ("physics-tutor-online", "repetitor-po-ekzamenu")
PH_ONLY = ("physics-tutor-online", "repetitor-po-ekzamenu")   # data-ph-only: своего экзамена нет
LABEL = {"ege-physics": "ЕГЭ физика", "ege-math": "ЕГЭ математика (профиль)", "ege-informatics": "ЕГЭ информатика",
         "oge-physics": "ОГЭ физика", "oge-math": "ОГЭ математика", "oge-informatics": "ОГЭ информатика"}
LEAD_TEXT = "Или напишите мне сами, сообщение уже начато:"
CHANNELS = (("#zv-tg", "telegram"), ("#zv-wa", "whatsapp"))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def contact(key):
    m = re.search(r'\b%s:\s*"([^"]+)"' % key, read("assets/site.js"))
    assert m, "CONTACT.%s не найден в site.js" % key
    return m.group(1)


def div_at(src, start):
    depth = 0
    for t in re.compile(r"<div\b[^>]*>|</div\s*>").finditer(src, start):
        depth += -1 if t.group().startswith("</") else 1
        if depth == 0:
            return src[start:t.end()]
    raise AssertionError("div не закрыт")


def block(page):
    src = read(page + "/index.html")
    m = re.search(r'<div\b[^>]*\bid="zv-msgr"[^>]*>', src)
    assert m, page + ": нет #zv-msgr"
    return src, m.start(), div_at(src, m.start())


def anchors(html):
    out = {}
    for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", html, re.S):
        a = dict(re.findall(r'([a-z-]+)="([^"]*)"', m.group(1)))
        out[a.get("id")] = (a, m.group(2).strip())
    return out


class TestMessengerStatic(unittest.TestCase):
    def test_one_block_right_after_done_outside_form(self):
        for page in PAGES:
            with self.subTest(page=page):
                self.assertEqual(read(page + "/index.html").count('id="zv-msgr"'), 1)
                src, at, html = block(page)
                before = re.sub(r"<!--.*?-->", "", src[:at], flags=re.S).rstrip()
                self.assertRegex(before[-600:], r'<p\b[^>]*\bid="zv-done"[^>]*>\s*</p>$', "блок не сразу после #zv-done")
                self.assertLess(src.index("</form>", src.index('id="zayavka-form"')), at, "блок внутри формы")
                sec = re.search(r'<(section|div)\b[^>]*\bid="zayavka"[^>]*>', src)
                self.assertTrue(sec and sec.start() < at, "блок не внутри #zayavka")
                if sec.group(1) == "section":
                    self.assertLess(at, src.index("</section>", sec.start()))
                else:
                    self.assertIn(html, div_at(src, sec.start()))

    def test_markup_and_contacts(self):
        for page in PAGES:
            with self.subTest(page=page):
                html = block(page)[2]
                self.assertRegex(html, r'^<div\b[^>]*class="zv-msgr"')
                self.assertIn(LEAD_TEXT, " ".join(html.split()))
                self.assertIn("zv-msgr-links", html)
                a = anchors(html)
                self.assertEqual(sorted(a, key=str), ["zv-tg", "zv-wa"])
                for i, label, href in (("zv-tg", "Telegram", contact("telegram")),
                                       ("zv-wa", "WhatsApp", contact("whatsapp"))):
                    attrs, text = a[i]
                    self.assertEqual((attrs.get("href"), attrs.get("target"), text),
                                     (href, "_blank", label), i)
                    self.assertNotIn("data-cta", attrs, "на страницах экзаменов data-cta запрещён (test_pillar_pages)")
                    self.assertIn("noopener", attrs.get("rel", "").split())
                    self.assertLessEqual({"btn", "btn-ghost", "tap44"}, set(attrs.get("class", "").split()))

    def test_eight_blocks_identical(self):
        self.assertEqual(len({" ".join(block(p)[2].split()) for p in PAGES}), 1)

    def test_every_page_with_messenger_link_has_exactly_one_counter(self):
        bad, seen = [], 0
        for d, dirs, files in os.walk(ROOT):
            dirs[:] = [x for x in dirs if not x.startswith(".") and
                       os.path.relpath(os.path.join(d, x), ROOT) not in ("src", "hub", "tests", "tools", "docs", "data")]
            for n in files:
                if not n.endswith(".html"):
                    continue
                rel = os.path.relpath(os.path.join(d, n), ROOT)
                s = read(rel)
                if not re.search(r'<a\b[^>]*href="https://(t\.me|wa\.me)/', s):
                    continue
                seen += 1
                shared = 'src="/assets/site.js"' in s
                inline = "stats.podlevskikh.com/count?p=" in s and bool(re.search(r"""addEventListener\(["']click""", s))
                if shared == inline:
                    bad.append((rel, "двойной счёт" if shared else "нет счётчика"))
        self.assertGreaterEqual(seen, len(PAGES))
        self.assertEqual(bad, [])


if F is not None:
    class TestMessengerBrowser(F.Browser):
        def go(self, path, ready="!!window.pdlCta && !!window.TpPh"):
            hits, leads, errs = [], [], []
            ctx = F.S.context(self.browser, self.base, hits, init=F.NO_POPUP)
            self.addCleanup(ctx.close)

            def lead(rt):
                cors = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                        "Access-Control-Allow-Methods": "POST"}
                if rt.request.method == "OPTIONS":
                    return rt.fulfill(status=204, headers=cors)
                leads.append(json.loads(rt.request.post_data or "{}"))
                return rt.fulfill(status=200, body='{"ok":true}', content_type="application/json", headers=cors)
            ctx.route(F.LEAD_URL, lead)
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.set_default_timeout(20000)  # гейт -n 4 под нагрузкой: 5с не хватало
            pg.set_default_navigation_timeout(30000)
            pg.goto(self.base + path, wait_until="domcontentloaded")
            pg.wait_for_function("document.readyState!=='loading' && (%s)" % ready)
            pg.wait_for_timeout(150)
            self.addCleanup(lambda: self.assertEqual(errs, [], path))
            return pg, hits, leads

        def texts(self, pg):
            """расшифрованный ?text= обеих кнопок (они обязаны совпадать); адрес — ровно из CONTACT."""
            got = []
            for sel, ch in CHANNELS:
                href = pg.get_attribute(sel, "href")
                base, sep, q = href.partition("?text=")
                self.assertEqual(base, contact(ch), href)
                self.assertTrue(sep, "нет ?text=: " + href)
                self.assertNotIn("&", q)
                self.assertNotIn(" ", q)
                got.append(urllib.parse.unquote(q))
            self.assertEqual(got[0], got[1])
            return got[0]

        def click(self, pg, hits, sel):
            n = len(hits)
            pg.click(sel)
            pg.wait_for_timeout(350)
            return self.events(hits, n)

        def test_all_pages_text_and_geometry(self):
            for page in PAGES:
                with self.subTest(page=page):
                    path = "/%s/%s" % (page, "?source=physics" if page in PH_ONLY else "")
                    pg = self.go(path)[0]
                    want = "Здравствуйте! %s." % LABEL[page] if page in RU else "Здравствуйте! Ищу репетитора."
                    self.assertEqual(self.texts(pg), want)
                    pg.wait_for_load_state("load")
                    self.assertEqual(self.texts(pg), want, "site.js стёр ?text=")
                    pg.locator("#zv-msgr").scroll_into_view_if_needed()
                    pg.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'))")
                    pg.wait_for_timeout(700)
                    boxes = []
                    for sel, _ in CHANNELS:
                        pg.locator(sel).scroll_into_view_if_needed()
                        v = pg.evaluate("""s=>{const e=document.querySelector(s),r=e.getBoundingClientRect(),
                          h=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
                          return {t:r.top+scrollY,h:r.height,w:r.width,l:r.left,r:r.right,hit:!!h&&(h===e||e.contains(h))}}""", sel)
                        self.assertGreaterEqual(v["h"], 44, v)
                        self.assertTrue(v["l"] >= 0 and v["r"] <= 360 and v["hit"], (sel, v))
                        boxes.append(v)
                    self.assertAlmostEqual(boxes[0]["t"], boxes[1]["t"], delta=1, msg="не в одном ряду")
                    self.assertAlmostEqual(boxes[0]["w"], boxes[1]["w"], delta=1, msg="разная ширина")
                    self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360)
                    pg.context.close()

        def test_select_changes_text_and_event_and_drops_task_number(self):
            pg, hits, _ = self.go("/ege-math/?task=13")
            self.assertEqual(self.texts(pg), "Здравствуйте! ЕГЭ математика (профиль), задание 13.")
            self.assertEqual(self.click(pg, hits, "#zv-tg"), ["messenger-telegram-zayavka-ege-math"])
            pg.select_option("#zv-exam", "oge-physics")
            self.assertEqual(self.texts(pg), "Здравствуйте! ОГЭ физика.")
            for sel, ch in CHANNELS:
                self.assertEqual(self.click(pg, hits, sel), ["messenger-%s-zayavka-oge-physics" % ch])

        def test_buttons_visible_on_anchor_arrival(self):
            """360x800, приход на #zayavka: обе кнопки целиком на экране вместе с формой, без прокрутки."""
            for page in ("ege-math", "ege-physics", "oge-informatics"):
                with self.subTest(page=page):
                    pg = self.go("/%s/#zayavka" % page)[0]
                    pg.wait_for_timeout(1200)
                    for sel, _ in CHANNELS:
                        b = pg.locator(sel).bounding_box()
                        self.assertGreaterEqual(b["y"], 0)
                        self.assertLessEqual(b["y"] + b["height"], 800, sel)

        def test_silently_restored_select_is_in_sync_on_click(self):
            """Возврат «назад» без bfcache: браузер восстанавливает select без change — текст догоняет его при клике."""
            for sel, ch in CHANNELS:
                pg, hits, _ = self.go("/ege-math/?task=13")
                pg.evaluate("document.getElementById('zv-exam').value = 'oge-physics'")
                self.assertEqual(self.click(pg, hits, sel), ["messenger-%s-zayavka-oge-physics" % ch])
                self.assertEqual(self.texts(pg), "Здравствуйте! ОГЭ физика.")

        def test_task_number_of_attribution_belongs_to_its_exam(self):
            pg = self.go("/ege-physics/?exam=ege&subject=physics&task=23&source=physics")[0]
            self.assertEqual(self.texts(pg), "Здравствуйте! ЕГЭ физика, задание 23.")
            # атрибуция про другой экзамен: номер не переносится
            pg.goto(self.base + "/oge-math/", wait_until="domcontentloaded")
            pg.wait_for_timeout(300)
            self.assertEqual(self.texts(pg), "Здравствуйте! ОГЭ математика.")

        def test_ph_only_page(self):
            for ph_page, query, want, key in (
                    (p,) + c for p in PH_ONLY for c in (
                    ("?exam=oge&subject=math", "Здравствуйте! ОГЭ математика.", "oge-math"),
                    ("?exam=ege", "Здравствуйте! Подготовка к ЕГЭ.", "all"),
                    ("?subject=physics", "Здравствуйте! Нужен репетитор по физике.", "all"),
                    ("?source=calc&exam=EVILMARK&subject=EVILMARK", "Здравствуйте! Ищу репетитора.", "all"))):
                with self.subTest(page=ph_page, query=query):
                    pg, hits, _ = self.go("/%s/%s" % (ph_page, query))
                    self.assertEqual(self.texts(pg), want)
                    ev = self.click(pg, hits, "#zv-tg")
                    self.assertEqual(len(ev), 1, ev)
                    self.assertRegex(ev[0], r"^messenger-telegram-zayavka-%s(-from-[a-z]+(-z\d+)?)?$" % key)
                    if key == "all":
                        pg.select_option("#zv-exam", "ege-informatics")
                        self.assertEqual(self.texts(pg), "Здравствуйте! ЕГЭ информатика.")
                    pg.context.close()

        def test_attribution_suffix(self):
            for query, tail in (("?exam=ege&subject=physics&task=23&source=physics", "-from-physics-z23"),
                                ("?exam=ege&source=physics", "-from-physics")):
                with self.subTest(query=query):
                    pg, hits, _ = self.go("/ege-physics/" + query)
                    for sel, ch in CHANNELS:
                        self.assertEqual(self.click(pg, hits, sel), ["messenger-%s-zayavka-ege-physics%s" % (ch, tail)])
                    pg.context.close()

        def test_nothing_arbitrary_in_href_or_events_and_block_survives_send(self):
            q = "?exam=EVILMARK&subject=EVILMARK&task=EVILMARK&source=EVILMARK&utm_source=EVILMARK&utm_content=EVILMARK&text=EVILMARK"
            pg, hits, leads = self.go("/ege-physics/" + q)
            start = len(hits)
            pg.fill("#zv-email", "@Secret_Person")
            pg.select_option("#zv-role", "родитель")
            pg.select_option("#zv-exam", "ege-math")
            want = "Здравствуйте! ЕГЭ математика (профиль)."
            self.assertEqual(self.texts(pg), want)
            for sel, ch in CHANNELS:
                self.assertEqual(self.click(pg, hits, sel), ["messenger-%s-zayavka-ege-math" % ch])
            pg.check("#zv-consent")
            pg.click("#zv-send")
            pg.wait_for_selector("#zv-done", state="visible")
            self.assertEqual(len(leads), 1)
            self.assertTrue(pg.is_visible("#zv-tg") and pg.is_visible("#zv-wa"), "блок пропал после отправки")
            self.assertEqual(self.texts(pg), want)
            hrefs = " ".join(urllib.parse.unquote(pg.get_attribute(s, "href")) for s, _ in CHANNELS)
            seen = urllib.parse.unquote(hrefs + " " + " ".join(hits[start:])).lower()
            for mark in ("secret_person", "родител"):
                self.assertNotIn(mark, seen)
            # &r= (источник визита) сервер получает как раньше; в путях событий и ссылке метки из адреса нет
            self.assertNotIn("evilmark", seen)
            for h in hits:
                if "messenger" in h:
                    self.assertNotRegex(h, r"(?i)text|wa\.me|t\.me|здравствуйте")

        def test_home_quick_form_texts(self):
            for query, want in (("", "Hello! I am looking for a tutor."),
                                ("?exam=ege", "Здравствуйте! Подготовка к ЕГЭ."),
                                ("?subject=math", "Здравствуйте! Нужен репетитор по математике."),
                                ("?exam=oge-math", "Здравствуйте! ОГЭ математика."),
                                ("?exam=EVILMARK&text=EVILMARK", "Hello! I am looking for a tutor.")):
                with self.subTest(query=query):
                    pg = self.go("/" + query, ready="!document.getElementById('zq-send').disabled")[0]
                    for sel, ch in (("#zq-tg", "telegram"), ("#zq-wa", "whatsapp")):
                        base, _, q = pg.get_attribute(sel, "href").partition("?text=")
                        self.assertEqual((base, urllib.parse.unquote(q)), (contact(ch), want))
                    pg.context.close()

        def test_other_links_keep_old_names(self):
            links = (("https://t.me/VladimirPodlevskikh", "telegram-personal"),
                     ("https://t.me/VladimirPodlevskikh?text=x", "telegram-personal"),
                     ("https://t.me/podlevskikh_consult_bot", "telegram-consult"),
                     ("https://t.me/some_channel", "out-t.me"), ("https://wa.me/10000000000?text=x", "out-wa.me"))
            for path, ready in (("/ege-physics/", "!!window.pdlCta"), ("/", "!!window.pdlCta")):
                pg, hits, _ = self.go(path, ready=ready)
                for i, (href, name) in enumerate(links):
                    with self.subTest(path=path, href=href):
                        pg.evaluate("""([h,i])=>{const a=document.createElement('a');a.href=h;a.id='t-l'+i;a.textContent='x';
                          a.style.cssText='position:fixed;left:0;top:0;z-index:2147483647;padding:20px;background:#fff';
                          document.body.appendChild(a)}""", [href, i])
                        self.assertEqual(self.click(pg, hits, "#t-l%d" % i), [name])
                        pg.evaluate("i=>document.getElementById('t-l'+i).remove()", i)
                pg.context.close()

        def test_links_work_without_js(self):
            ctx = self.browser.new_context(viewport={"width": 360, "height": 800}, user_agent=F.S.UA,
                                           java_script_enabled=False)
            self.addCleanup(ctx.close)
            pg = ctx.new_page()
            pg.set_default_navigation_timeout(30000)
            for page in PAGES:
                if page in PH_ONLY:   # вся секция там скрыта без JS по конструкции (data-ph-only hidden)
                    continue
                with self.subTest(page=page):
                    pg.goto(self.base + "/%s/" % page, wait_until="load")
                    for sel, ch in CHANNELS:
                        self.assertTrue(pg.is_visible(sel), sel)
                        self.assertEqual(pg.get_attribute(sel, "href"), contact(ch))


if __name__ == "__main__":
    unittest.main()
