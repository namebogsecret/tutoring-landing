# -*- coding: utf-8 -*-
"""S9 23.12: контракт блока «Разобрать с репетитором» на ВСЕХ страницах-источниках пути к репетитору.

Источники (106 страниц):
  exam   /zadanie/ege-informatics/1..27, /zadanie/oge-math/1..25
  python /ege-informatika/zadanie-1..27/ (en) и /ru/ege-informatika/zadanie-1..27/ (ru)

Контракт одной страницы (check_page):
  * есть «главная» кнопка на tutor/<лендинг экзамена> с ph-меткой: exam, subject, task=N, source и
    UTM (utm_source=<хост источника>, utm_medium, utm_campaign);
  * у неё есть CTA-событие (data-cta="…" для site-analytics.js exam или data-cta-own для analytics.js
    python) и ph-место (data-tp / data-tp-place);
  * КАЖДАЯ ссылка на tutor, кроме бренда на корень, несёт utm_source=<хост> и CTA-атрибут —
    клик без события = невидимый переход в замере cta30;
  * на русских страницах текст главной кнопки говорит «репетитор»;
  * подключён скрипт аналитики (иначе data-cta ничего не шлёт).

Слои:
  TestContractUnit          — офлайн, всегда: эталон проходит, мутации (нет UTM/события/task, чужой лендинг)
                              ловятся. Это и есть гейт против «тихой» поломки проверки.
  TestSourcesContractLive   — все 106 страниц прода (TUTOR_SOURCES_LIVE=1).
  TestSourcesClickSmokeLive — реальный тап 360×800 по кнопке: ушло CTA-событие источника, на tutor
                              открылся лендинг экзамена с целой меткой и хитом path-arrival-<src>.
                              stats/rr перехвачены (204) — в настоящий замер ничего не попадает.
Живые слои по умолчанию выключены: сеть не должна ронять гейт.
"""
import html as htmllib
import os
import re
import unittest
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120 Mobile Safari/537.36")
LIVE = os.environ.get("TUTOR_SOURCES_LIVE") == "1"

EXAM = "exam.podlevskikh.com"
PY = "python.podlevskikh.com"


def pages():
    """(подпись, url, хост, лендинг, номер, source, ru?)"""
    out = []
    for n in range(1, 28):
        out.append(("exam-ege-inf-%d" % n, "https://%s/zadanie/ege-informatics/%d" % (EXAM, n),
                    EXAM, "ege-informatics", str(n), "exam", True))
    for n in range(1, 26):
        out.append(("exam-oge-math-%d" % n, "https://%s/zadanie/oge-math/%d" % (EXAM, n),
                    EXAM, "oge-math", str(n), "exam", True))
    for n in range(1, 28):
        out.append(("python-ru-%d" % n, "https://%s/ru/ege-informatika/zadanie-%d/" % (PY, n),
                    PY, "ege-informatics", str(n), "python", True))
        out.append(("python-en-%d" % n, "https://%s/ege-informatika/zadanie-%d/" % (PY, n),
                    PY, "ege-informatics", str(n), "python", False))
    return out


A_TAG = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.S | re.I)
HREF = re.compile(r'href="([^"]*)"', re.I)
# python отдаёт хэшированное имя (analytics.88fd3f210a60.js) — хэш допускаем.
ANALYTICS = re.compile(r'<script[^>]+src="[^"]*/(site-analytics|analytics)(\.[0-9a-f]{8,})?\.js', re.I)


def tutor_links(html):
    """[(атрибуты-строка, href, видимый текст)] для ссылок на tutor.podlevskikh.com."""
    out = []
    for attrs, inner in A_TAG.findall(html):
        m = HREF.search(attrs)
        if not m:
            continue
        href = htmllib.unescape(m.group(1))
        if urllib.parse.urlsplit(href).netloc != "tutor.podlevskikh.com":
            continue
        text = re.sub(r"<[^>]+>", " ", inner)
        out.append((attrs, href, " ".join(htmllib.unescape(text).split())))
    return out


def has_cta(attrs):
    return bool(re.search(r'data-cta="[^"]+"', attrs)) or bool(re.search(r"\bdata-cta-own\b", attrs))


def has_tp(attrs):
    return bool(re.search(r'data-tp(-place)?="[^"]+"', attrs))


def check_page(html, host, landing, n, src, ru):
    """Список нарушений контракта (пусто = страница в порядке)."""
    probs = []
    links = tutor_links(html)
    if not ANALYTICS.search(html):
        probs.append("нет скрипта аналитики — data-cta ничего не шлёт")
    main = []
    for attrs, href, text in links:
        sp = urllib.parse.urlsplit(href)
        q = dict(urllib.parse.parse_qsl(sp.query))
        if sp.path.strip("/") == "":
            continue  # бренд «Vladimir Podlevskikh» на корень — не CTA блока
        if q.get("utm_source") != host:
            probs.append("ссылка без utm_source=%s: %s" % (host, href))
        if not has_cta(attrs):
            probs.append("ссылка без CTA-события (data-cta/data-cta-own): %s" % href)
        if (sp.path.strip("/") == landing and q.get("task") == n and q.get("source", "").split(".")[0] == src
                and q.get("exam") and q.get("subject") and q.get("utm_medium") and q.get("utm_campaign")):
            main.append((attrs, href, text))
    if not main:
        probs.append("нет кнопки на /%s/ с exam/subject/task=%s/source=%s + utm_*" % (landing, n, src))
    else:
        if not any(has_cta(a) and has_tp(a) for a, _h, _t in main):
            probs.append("у кнопки блока нет пары CTA-событие + ph-место (data-tp/data-tp-place)")
        if ru and not any("репетитор" in t.lower() for _a, _h, t in main):
            probs.append("текст кнопки на русской странице не говорит «репетитор»")
    return probs


# ----------------------------------------------------------------- офлайн-эталон и мутации
GOOD_EXAM = (
    '<script src="/static/site-analytics.js" defer></script>'
    '<a class="qz-brand" href="https://tutor.podlevskikh.com">Vladimir Podlevskikh</a>'
    '<a href="https://tutor.podlevskikh.com/ege-informatics/?utm_source=exam.podlevskikh.com&amp;utm_medium=zadanie'
    '&amp;utm_campaign=zadanie-informatics&amp;utm_content=zadanie-13&amp;exam=ege&amp;subject=informatics'
    '&amp;task=13&amp;source=exam" data-cta="zadanie-to-tutor-ege-informatics" data-tp="exam-ege-inf-zadanie" '
    'class="qz-btn primary">Разобрать задание 13 с репетитором</a>'
)
GOOD_PY = (
    '<script src="/static/js/analytics.js" defer></script>'
    '<a class="btn btn-primary" data-cta-own data-tp-place="after-razbor" data-task="25" '
    'href="https://tutor.podlevskikh.com/ege-informatics?exam=ege&amp;subject=informatics&amp;task=25'
    '&amp;source=python&amp;utm_source=python.podlevskikh.com&amp;utm_medium=ege-after-razbor'
    '&amp;utm_campaign=ege-informatics-task-25">Разобрать задание 25 с <b>репетитором</b></a>'
)


class TestContractUnit(unittest.TestCase):
    def ok(self, html, *a):
        return check_page(html, *a)

    def test_reference_pages_pass(self):
        self.assertEqual(self.ok(GOOD_EXAM, EXAM, "ege-informatics", "13", "exam", True), [])
        self.assertEqual(self.ok(GOOD_PY, PY, "ege-informatics", "25", "python", True), [])
        self.assertEqual(self.ok(GOOD_PY.replace("Разобрать задание 25 с <b>репетитором</b>", "Go through task 25"),
                                 PY, "ege-informatics", "25", "python", False), [])

    def test_mutations_are_caught(self):
        args = (EXAM, "ege-informatics", "13", "exam", True)
        mutants = {
            "нет utm_source": GOOD_EXAM.replace("utm_source=exam.podlevskikh.com&amp;", ""),
            "нет события": GOOD_EXAM.replace(' data-cta="zadanie-to-tutor-ege-informatics"', ""),
            "пустое событие": GOOD_EXAM.replace('data-cta="zadanie-to-tutor-ege-informatics"', 'data-cta=""'),
            "нет ph-места": GOOD_EXAM.replace(' data-tp="exam-ege-inf-zadanie"', ""),
            "чужой номер": GOOD_EXAM.replace("task=13", "task=12"),
            "чужой лендинг": GOOD_EXAM.replace("/ege-informatics/?", "/ege-math/?"),
            "нет exam": GOOD_EXAM.replace("exam=ege&amp;", ""),
            "нет utm_campaign": GOOD_EXAM.replace("utm_campaign=zadanie-informatics&amp;", ""),
            "нет аналитики": GOOD_EXAM.replace("site-analytics.js", "other.js"),
            "аналитика-подделка": GOOD_EXAM.replace("site-analytics.js", "not-analytics.js"),
            "текст без репетитора": GOOD_EXAM.replace("с репетитором", "подробнее"),
            "кнопка увела на корень": GOOD_EXAM.replace("/ege-informatics/?", "/?"),
        }
        for name, html in mutants.items():
            with self.subTest(name):
                self.assertNotEqual(self.ok(html, *args), [], name)

    def test_python_mutations_are_caught(self):
        args = (PY, "ege-informatics", "25", "python", True)
        for name, html in {
            "нет data-cta-own": GOOD_PY.replace("data-cta-own ", ""),
            "source потерян": GOOD_PY.replace("&amp;source=python", ""),
            "чужой utm_source": GOOD_PY.replace("utm_source=python.podlevskikh.com", "utm_source=exam.podlevskikh.com"),
        }.items():
            with self.subTest(name):
                self.assertNotEqual(self.ok(html, *args), [], name)

    def test_hashed_analytics_name_accepted(self):
        html = GOOD_PY.replace("/static/js/analytics.js", "/static/js/analytics.88fd3f210a60.js?v=tp1221")
        self.assertEqual(check_page(html, PY, "ege-informatics", "25", "python", True), [])

    def test_extra_tutor_link_without_event_is_caught(self):
        html = GOOD_EXAM + ('<a href="https://tutor.podlevskikh.com/ege-informatics/?utm_source=exam.podlevskikh.com">'
                            'ещё</a>')
        self.assertTrue(any("CTA-события" in p for p in
                            check_page(html, EXAM, "ege-informatics", "13", "exam", True)))

    def test_inventory_is_complete(self):
        ps = pages()
        self.assertEqual(len(ps), 27 + 25 + 27 * 2)
        self.assertEqual(len({p[1] for p in ps}), len(ps))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ru-RU,ru;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode("utf-8", "replace")


@unittest.skipUnless(LIVE, "живой контракт выключен: TUTOR_SOURCES_LIVE=1")
class TestSourcesContractLive(unittest.TestCase):
    def test_every_source_page_has_tutor_block_with_labels(self):
        bad = {}
        for name, url, host, landing, n, src, ru in pages():
            with self.subTest(name):
                try:
                    st, html = fetch(url)
                except Exception as e:  # noqa: BLE001 — сеть/код ответа = нарушение
                    bad[name] = ["fetch: %s" % e]
                    continue
                p = ([] if st == 200 else ["HTTP %s" % st]) + check_page(html, host, landing, n, src, ru)
                if p:
                    bad[name] = p
        self.assertEqual(bad, {}, "нарушения контракта: %r" % bad)


# Реальный тап: (подпись, страница, селектор главной кнопки, лендинг, номер, source)
CLICKS = [
    ("exam-ege-inf-13", "https://%s/zadanie/ege-informatics/13" % EXAM, 'a[data-tp="exam-ege-inf-zadanie"]',
     "ege-informatics", "13", "exam"),
    ("exam-oge-math-20", "https://%s/zadanie/oge-math/20" % EXAM, 'a[data-tp="exam-oge-math-zadanie"]',
     "oge-math", "20", "exam"),
    ("python-ru-25", "https://%s/ru/ege-informatika/zadanie-25/" % PY, 'a[data-tp-place="after-razbor"]',
     "ege-informatics", "25", "python"),
    ("python-en-7", "https://%s/ege-informatika/zadanie-7/" % PY, 'a[data-tp-place="after-razbor"]',
     "ege-informatics", "7", "python"),
]


@unittest.skipUnless(LIVE, "живой смоук выключен: TUTOR_SOURCES_LIVE=1")
class TestSourcesClickSmokeLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls._pw = sync_playwright().start()
        cls.browser = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def test_tap_sends_cta_and_lands_on_exam_tutor_page(self):
        for name, url, sel, landing, n, src in CLICKS:
            with self.subTest(name):
                host = urllib.parse.urlsplit(url).netloc
                ctx = self.browser.new_context(viewport={"width": 360, "height": 800}, user_agent=UA,
                                               is_mobile=True, has_touch=True, locale="ru-RU",
                                               extra_http_headers={"X-RR-Synthetic": "1"})
                hits, errs = [], []

                def route(r, *_a, hits=hits):
                    u = r.request.url
                    if "stats." in u or "goatcounter" in u or "/rr/" in u or u.rstrip("/").endswith("/lead"):
                        hits.append(urllib.parse.unquote(u))
                        return r.fulfill(status=204, body="")
                    return r.continue_()
                ctx.route("**/*", route)
                pg = ctx.new_page()
                pg.on("pageerror", lambda e, *_a, errs=errs: errs.append(str(e)))
                try:
                    pg.goto(url, wait_until="networkidle", timeout=60000)
                    btn = pg.locator(sel).first
                    btn.scroll_into_view_if_needed()
                    self.assertTrue(btn.is_visible(), "%s: кнопка не видна" % name)
                    before = len(hits)
                    with ctx.expect_page(timeout=30000) as pinfo:
                        btn.tap()
                    tut = pinfo.value
                    tut.on("pageerror", lambda e, *_a, errs=errs: errs.append("tutor: %s" % e))
                    tut.wait_for_load_state("networkidle", timeout=60000)
                    after = hits[before:]
                    self.assertTrue(any("p=%s/cta-" % host in h and "e=true" in h for h in after),
                                    "%s: тап не отправил CTA-событие источника: %r" % (name, after))
                    sp = urllib.parse.urlsplit(tut.url)
                    q = dict(urllib.parse.parse_qsl(sp.query))
                    self.assertEqual(sp.path, "/%s/" % landing, name)
                    self.assertEqual((q.get("task"), q.get("source", "").split(".")[0], q.get("utm_source")),
                                     (n, src, host), "%s: метка потерялась: %s" % (name, tut.url))
                    self.assertTrue(q.get("exam") and q.get("utm_medium") and q.get("utm_campaign"), tut.url)
                    # хит уходит после асинхронной загрузки count.js — ждём до 10 с, а не ловим гонку networkidle
                    for _ in range(20):
                        if any("cta-path-arrival-%s" % src in h for h in hits[before:]):
                            break
                        tut.wait_for_timeout(500)
                    after = hits[before:]
                    self.assertTrue(any("cta-path-arrival-%s" % src in h for h in after),
                                    "%s: на tutor нет хита path-arrival" % name)
                    self.assertEqual(errs, [], name)
                finally:
                    ctx.close()


if __name__ == "__main__":
    unittest.main()
