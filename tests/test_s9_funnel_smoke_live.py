# -*- coding: utf-8 -*-
"""S9 22.12: ЖИВОЙ сквозной смоук воронки «справочник/разбор → кнопка → страница-приёмник tutor» по всем источникам
(exam, physics, python, calc) на 360×800.

Каждый случай: открываем НАСТОЯЩУЮ страницу сайта-источника в проде → находим кнопку к репетитору → кликаем как человек →
на tutor.podlevskikh.com проверяем, что метка пути (ph) дошла:
  1) адрес приёмника сохранил source/exam/subject/task/utm_source из ссылки (редиректы не съели query);
  2) localStorage.tpPathSrc = «src|время|exam|task|from» с правильным источником/экзаменом/номером
     (по нему атрибутируется заявка 30 минут — даже после ухода на другую страницу);
  3) если на приёмнике есть форма #task-intake — скрытые lead_src/lead_exam/lead_task совпадают;
  4) нет горизонтального скролла на 360px.
Плюс для каждой страницы-источника: ВСЕ её ссылки на tutor несут источник (source или utm_source) — иначе клик в
воронке молча становится «без источника».

Ничего наружу не уходит: маяки stats.podlevskikh.com / GoatCounter и POST /lead перехвачены (живые счётчики cta30 не
портим), форма не отправляется. Нет сети (DNS не резолвится) → SKIP; сайт-источник отвечает ошибкой → FAIL.
Отключить в офлайн-прогоне: TUTOR_LIVE_SMOKE=0."""
import os
import socket
import unittest
import urllib.parse

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

TUTOR = "tutor.podlevskikh.com"
VIEW = {"width": 360, "height": 800}
PH_KEYS = ("source", "exam", "subject", "task", "utm_source")
# normSource() приёмника (assets/ai-task-paste.js): метка места на сайте-источнике сводится к сайту
SRC_OF = (("physics", "physics"), ("exam", "exam"), ("calc", "calc"), ("calculators", "calc"), ("python", "python"))
BLOCK = ("stats.podlevskikh.com", "goatcounter", "/lead")

# (имя, страница-источник, CSS кнопки, ожидаемый src, ожидаемый exam-ключ приёмника или None, номер задания или 0)
CASES = (
    ("exam-oge-math-20", "https://exam.podlevskikh.com/zadanie/oge-math/20",
     "a[href*='tutor.podlevskikh.com'][href*='source=exam'][href*='task=20']", "exam", "oge-math", 20),
    ("exam-ege-inf-13", "https://exam.podlevskikh.com/zadanie/ege-informatics/13",
     "a[href*='tutor.podlevskikh.com'][href*='source=exam'][href*='task=13']", "exam", "ege-informatics", 13),
    ("python-razbor-2", "https://python.podlevskikh.com/ru/ege-informatika/zadanie-2/",
     "#stuck-tutor a[href*='tutor.podlevskikh.com']", "python", "ege-informatics", 2),
    ("physics-hub-ege-3", "https://physics.podlevskikh.com/gde-oshibayutsya-ege-oge-po-fizike",
     "#ege-zadanie-3 a[href*='tutor.podlevskikh.com'][href*='task=3']", "physics", "ege-physics", 3),
    ("physics-hub-entry", "https://physics.podlevskikh.com/gde-oshibayutsya-ege-oge-po-fizike",
     "a[data-tp='physics-exam-physics-entry-mistakes-hub']", "physics", None, 0),
    ("calc-perevod-fiz-mismatch", "https://calc.podlevskikh.com/ege/perevod-ballov-fizika-2026.html",
     "#tutor-mismatch-link", "calc", "ege-physics", 0),
    ("calc-home-entry", "https://calc.podlevskikh.com/",
     "#tutor-entry-link", "calc", "ege-math", 0),
)


def live_enabled():
    return os.environ.get("TUTOR_LIVE_SMOKE", "1") != "0"


def online():
    try:
        socket.getaddrinfo(TUTOR, 443)
        return True
    except OSError:
        return False


def qs(url):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    return {k: v[0] for k, v in q.items()}


def ph_of(url):
    q = qs(url)
    return {k: q[k] for k in PH_KEYS if k in q}


def src_of(url):
    """Источник так, как его прочтёт приёмник: source важнее utm_source, метка места → сайт."""
    q = qs(url)
    for raw in (q.get("source", ""), q.get("utm_source", "")):
        v = raw.strip().lower()
        for pref, site in SRC_OF:
            if v == pref or v.startswith(pref + ".") or v.startswith(pref + "-") or v.startswith(pref + "_"):
                return site
    return ""


@unittest.skipIf(sync_playwright is None, "playwright не установлен")
class TestFunnelSmokeLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not live_enabled():
            raise unittest.SkipTest("TUTOR_LIVE_SMOKE=0")
        if not online():
            raise unittest.SkipTest("нет сети (DNS %s)" % TUTOR)
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def ctx(self):
        ctx = self.browser.new_context(viewport=VIEW, is_mobile=True, has_touch=True)
        blocked = []

        def route(rt):
            u = rt.request.url
            if any(b in u for b in BLOCK):
                blocked.append(u)
                return rt.fulfill(status=204, body="") if rt.request.method == "POST" else rt.abort()
            return rt.continue_()
        ctx.route("**/*", route)
        ctx.set_default_timeout(45000)
        return ctx, blocked

    def open_source(self, ctx, url):
        pg = ctx.new_page()
        resp = pg.goto(url, wait_until="domcontentloaded")
        self.assertIsNotNone(resp, url)
        self.assertLess(resp.status, 400, "источник отвечает %s: %s" % (resp.status, url))
        pg.wait_for_load_state("networkidle")
        return pg

    def test_every_tutor_link_on_source_pages_carries_source(self):
        """Все ссылки на tutor со страниц-источников несут источник (source/utm_source) — иначе клик = «без источника»."""
        ctx, _ = self.ctx()
        try:
            for url in sorted({c[1] for c in CASES}):
                pg = self.open_source(ctx, url)
                hrefs = pg.eval_on_selector_all("a[href*='%s']" % TUTOR, "els => els.map(e => e.href)")
                pg.close()
                hrefs = [h for h in hrefs if urllib.parse.urlsplit(h).path.strip("/")]  # только посадочные, не «домой»
                with self.subTest(page=url):
                    self.assertTrue(hrefs, "на странице нет ссылок на посадочные tutor: %s" % url)
                    bad = [h for h in hrefs if not src_of(h)]
                    self.assertEqual(bad, [], url)
        finally:
            ctx.close()

    def run_case(self, name, url, sel, src, exam, task):
        ctx, blocked = self.ctx()
        try:
            pg = self.open_source(ctx, url)
            loc = pg.locator(sel + " >> visible=true")
            btn = loc.first
            self.assertGreater(loc.count(), 0, "видимой кнопки нет: %s %s" % (url, sel))
            btn.scroll_into_view_if_needed()
            self.assertTrue(btn.is_visible(), "кнопка не видна на 360px: %s" % sel)
            href = btn.evaluate("e => e.href")
            self.assertEqual(urllib.parse.urlsplit(href).hostname, TUTOR, href)
            self.assertEqual(src_of(href), src, "ссылка без своего источника: %s" % href)
            # клик как человек; кнопка с target=_blank открывает новую вкладку
            if (btn.get_attribute("target") or "") == "_blank":
                with ctx.expect_page() as pinfo:
                    btn.click()
                dst = pinfo.value
            else:
                with pg.expect_navigation(url=lambda u: TUTOR in u):
                    btn.click()
                dst = pg
            dst.wait_for_load_state("networkidle")
            self.assertEqual(urllib.parse.urlsplit(dst.url).hostname, TUTOR, dst.url)
            # 1) ph дошёл до приёмника
            self.assertEqual(ph_of(dst.url), ph_of(href), "ph потерян по дороге: %s → %s" % (href, dst.url))
            # 2) метка пути записана для атрибуции заявки
            tp = dst.evaluate("() => localStorage.getItem('tpPathSrc') || ''").split("|")
            self.assertEqual(tp[0], src, "tpPathSrc=%r на %s" % ("|".join(tp), dst.url))
            if exam:
                self.assertEqual(tp[2], exam, "экзамен в tpPathSrc: %r" % "|".join(tp))
            if task:
                self.assertEqual(tp[3], str(task), "номер в tpPathSrc: %r" % "|".join(tp))
            # 3) форма приёмника несёт ту же метку
            if dst.locator("#task-intake").count():
                f = {k: dst.input_value('#task-intake input[name="%s"]' % k) for k in ("lead_src", "lead_exam", "lead_task")}
                self.assertEqual(f["lead_src"], src, f)
                if exam:
                    self.assertEqual(f["lead_exam"], exam, f)
                if task:
                    self.assertEqual(f["lead_task"], str(task), f)
            # 4) мобильная ширина
            sw = dst.evaluate("() => document.documentElement.scrollWidth")
            self.assertLessEqual(sw, VIEW["width"] + 1, "горизонтальный скролл на приёмнике: %s" % sw)
        finally:
            ctx.close()

    def test_source_button_to_receiver_keeps_ph(self):
        for case in CASES:
            with self.subTest(case=case[0]):
                self.run_case(*case)


if __name__ == "__main__":
    unittest.main()
