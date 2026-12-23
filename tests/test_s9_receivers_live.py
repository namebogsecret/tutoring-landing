# -*- coding: utf-8 -*-
"""S9 23.12: живой смоук приёмников «репетитор по ЕГЭ информатике» (/ege-informatics/), «по ОГЭ математике»
(/oge-math/), «по физике ЕГЭ/ОГЭ» (/ege-physics/, /oge-physics/) и «по профильной математике» (/ege-math/)
по НАСТОЯЩИМ ph-ссылкам источников. Ссылка берётся со страницы-разбора exam/python в проде (а не
из копии контракта), поэтому тест ловит и дрейф источника: кнопка пропала, увела на другой лендинг, потеряла
exam/task/source. Затем на tutor 360×800: метка пережила редирект (python ставит ссылку без слэша), врезка
«Вы с разбора задания N …», #task-intake предзаполнен экзаменом и номером, скрытые lead_src/lead_exam/lead_task
несут путь, селект #zayavka = экзамен, нет горизонтального скролла и JS-ошибок. stats и /lead перехвачены —
наружу ничего не уходит. По умолчанию ВЫКЛЮЧЕН (сеть не должна ронять гейт): TUTOR_RECEIVERS_LIVE=1."""
import os
import re
import unittest
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120 Mobile Safari/537.36")
# (подпись, страница-источник, лендинг tutor, exam select, номер, source)
CASES = [
    ("exam-ege-inf-13", "https://exam.podlevskikh.com/zadanie/ege-informatics/13", "ege-informatics", "13", "exam"),
    ("exam-oge-math-20", "https://exam.podlevskikh.com/zadanie/oge-math/20", "oge-math", "20", "exam"),
    ("python-ege-inf-25", "https://python.podlevskikh.com/ege-informatika/zadanie-25/", "ege-informatics", "25", "python"),
    # S9 23.12 (вторая волна): приёмники «репетитор по физике ЕГЭ/ОГЭ» и «по профильной математике» —
    # разбор задания exam/physics несёт номер; calc (перевод баллов) номера не знает → n=None.
    ("exam-ege-phys-24", "https://exam.podlevskikh.com/zadanie/ege-physics/24", "ege-physics", "24", "exam"),
    ("exam-ege-math-13", "https://exam.podlevskikh.com/zadanie/ege-math/13", "ege-math", "13", "exam"),
    ("physics-ege-9", "https://physics.podlevskikh.com/zadanie-9-ege-po-fizike", "ege-physics", "9", "physics"),
    ("physics-oge-3", "https://physics.podlevskikh.com/zadanie-3-oge-po-fizike", "oge-physics", "3", "physics"),
    ("calc-ege-math-profil", "https://calc.podlevskikh.com/ege/perevod-ballov-matematika-profil-2026.html",
     "ege-math", None, "calc"),
    ("calc-ege-phys", "https://calc.podlevskikh.com/ege/perevod-ballov-fizika-2026.html", "ege-physics", None, "calc"),
    ("calc-oge-phys", "https://calc.podlevskikh.com/oge/fizika-ball-v-otsenku-2026.html", "oge-physics", None, "calc"),
]
LINK = re.compile(r'https://tutor\.podlevskikh\.com/[^"\'\s<>]+')


def norm_src(v):
    """source=calc.podlevskikh.com и source=calc — один источник (так их сводит и приёмник)."""
    return (v or "").split(".")[0]


def source_link(page_url, landing, n, src):
    """Первая ссылка источника на tutor с полной ph-меткой (exam/subject/source + task, если n задан)."""
    req = urllib.request.Request(page_url, headers={"User-Agent": UA})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    for raw in LINK.findall(html):
        u = raw.replace("&amp;", "&")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query))
        path = urllib.parse.urlsplit(u).path.rstrip("/")
        if (path == "/" + landing and q.get("task") == n and norm_src(q.get("source")) == src
                and q.get("exam") and q.get("subject")):
            return u
    return None


@unittest.skipUnless(os.environ.get("TUTOR_RECEIVERS_LIVE") == "1", "живой смоук выключен: TUTOR_RECEIVERS_LIVE=1")
class TestReceiversLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls._pw = sync_playwright().start()
        cls.browser = cls._pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def test_real_source_links_prefill_receiver(self):
        for name, page, landing, n, src in CASES:
            with self.subTest(name):
                url = source_link(page, landing, n, src)
                self.assertTrue(url, "%s: на %s нет ссылки на /%s/ с task=%s source=%s" % (name, page, landing, n, src))
                ctx = self.browser.new_context(viewport={"width": 360, "height": 800}, user_agent=UA,
                                               is_mobile=True, has_touch=True)
                hits, errs = [], []

                def route(r, *_a, hits=hits):
                    u = r.request.url
                    if "stats." in u or "goatcounter" in u or u.rstrip("/").endswith("/lead"):
                        hits.append(u)
                        return r.fulfill(status=204, body="")
                    return r.continue_()
                ctx.route("**/*", route)
                pg = ctx.new_page()
                pg.on("pageerror", lambda e, *_a, errs=errs: errs.append(str(e)))
                try:
                    pg.goto(url, wait_until="networkidle", timeout=60000)
                    self.assertEqual(urllib.parse.urlsplit(pg.url).path, "/%s/" % landing, name)
                    self.assertTrue(pg.is_visible("#task-arrival"), name)
                    if n:
                        self.assertIn("task=%s" % n, pg.url, "%s: метка потерялась на редиректе" % name)
                        self.assertIn("задания %s" % n, pg.inner_text("#task-arrival"), name)
                        self.assertEqual(pg.input_value("#task-number"), n, name)
                        self.assertEqual(pg.input_value("#task-exam"), landing, name)
                    else:
                        self.assertIn("source=", pg.url, "%s: метка потерялась на редиректе" % name)
                    hidden = {k: pg.input_value('#task-intake input[name="%s"]' % k)
                              for k in ("lead_src", "lead_exam", "lead_task")}
                    self.assertEqual(hidden, {"lead_src": src, "lead_exam": landing, "lead_task": n or ""}, name)
                    self.assertEqual(pg.eval_on_selector("#zayavka select", "e => e.value"), landing, name)
                    self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 360, name)
                    self.assertTrue(any("path-arrival-%s" % src in h for h in hits), "%s: нет хита path-arrival" % name)
                    self.assertEqual(errs, [], name)
                finally:
                    ctx.close()


if __name__ == "__main__":
    unittest.main()
