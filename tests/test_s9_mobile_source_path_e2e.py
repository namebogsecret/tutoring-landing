# -*- coding: utf-8 -*-
"""S9 24.12: мобильный сквозной путь «источник -> кнопка репетитора -> tutor(ph) -> форма» (tools/mobile_path_gate.py).

Оффлайн-класс (идёт в dev-gate всегда): страницы-источники - локальные HTML-фикстуры, которые отдаёт route вместо сети
(кнопка с ph; без ph; без ссылки; display:none на мобильном; target=_blank; кнопка, нарисованная JS; перекрытая кнопка),
tutor - локальное дерево репозитория. Проверяем, что гейт пропускает хороший путь на 360x800/390x844/412x915 и ловит
каждый разрыв: нет ph, нет кнопки, кнопка скрыта/перекрыта, 404 на tutor, ph съеден редиректом, форма не предзаполнена,
ph с чужим экзаменом. Живой класс - только при TUTOR_MOBILE_PATH_LIVE=1 (сетевые флаки не роняют dev-gate).
Chromium обязателен: под pytest (venv ~/.venv/playwright) отсутствие playwright = красный тест."""
import os
import socket
import sys
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
try:
    import playwright  # noqa: F401,E402
    import mobile_path_gate as G  # noqa: E402
except ImportError:
    # deploy.sh гонит tests/test_*.py системным python3 без playwright: честный SKIP
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

VIEWS = [G.parse_view(v) for v in G.VIEWS]
T = "https://tutor.podlevskikh.com"
PH = "exam=ege&subject=physics&task=24&source=exam&utm_source=exam.podlevskikh.com"
GOOD = "%s/ege-physics/?%s" % (T, PH)
H = "https://exam.podlevskikh.com/__fx/"


def page(body, head=""):
    return ('<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '%s</head><body><h1>Фикстура</h1><p>текст</p>%s</body></html>' % (head, body))


def btn(href, extra=""):
    return '<p><a class="b" href="%s" %s style="display:block;padding:14px">Разобрать с репетитором</a></p>' % (href.replace("&", "&amp;"), extra)


noprefill = open(os.path.join(ROOT, "ege-physics", "index.html"), encoding="utf-8").read().replace("/assets/ai-task-paste.js", "/assets/none.js")
FIX = {
    "good": page(btn(GOOD) + "<script>fetch('https://exam.podlevskikh.com/lead',{method:'POST',body:'{}'})</script>"),
    "blank": page(btn(GOOD, 'target="_blank" rel="noopener"')),
    "js": page('<div id="m"></div><script>setTimeout(function(){document.getElementById("m").innerHTML=\'%s\'},250)</script>' % btn(GOOD).replace("'", "\\'")),
    "hidden": page(btn(GOOD, 'id="x"'), '<style>@media (max-width:800px){#x{display:none!important}}</style>'),
    "noph": page(btn(T + "/ege-physics/")),
    "nolink": page("<p>нет кнопки</p>"),
    "covered": page(btn(GOOD) + '<div style="position:fixed;inset:0;background:#fff;z-index:99">оверлей</div>'),
    "e404": page(btn("%s/ege-physiks/?%s" % (T, PH))),
    "stripped": page(btn("%s/redir/?%s" % (T, PH))),
    "noprefill": page(btn("%s/ege-physics-np/?%s" % (T, PH))),
    # форма сама следует ph, поэтому «неверный экзамен» имитируем посадочной, которая после загрузки сбивает выбор
    "wrongexam": page(btn("%s/ege-physics-wrong/?exam=oge&subject=physics&task=7&source=exam" % T)),
}
wrongprefill = open(os.path.join(ROOT, "ege-physics", "index.html"), encoding="utf-8").read().replace(
    "</body>", "<script>addEventListener('load',function(){document.getElementById('zv-exam').value='ege-physics'})</script></body>")
TUTOR_FX = {
    "/redir/": (301, {"Location": T + "/ege-physics/"}, ""),   # редирект, съедающий query
    "/ege-physics-np/": (200, {"Content-Type": "text/html; charset=utf-8"}, noprefill),
    "/ege-physics-wrong/": (200, {"Content-Type": "text/html; charset=utf-8"}, wrongprefill),
}
FIXTURES = {H + k: v for k, v in FIX.items()}


def run(names, views):
    return G.run_gate([("exam", H + n) for n in names], views, "local", FIXTURES, TUTOR_FX, render_wait=0.6)


def problems(res, name, view=None):
    return [g["problem"] for g in res["gaps"] if g["page"] == H + name and (view is None or g["view"] == view)]


class TestPure(unittest.TestCase):
    def test_pick_pages_deterministic(self):
        urls = ["https://exam.podlevskikh.com/zadanie/%s/%d" % (k, n) for k in ("ege-informatics", "oge-math", "ege-physics") for n in (10, 2, 1)]
        self.assertEqual(G.pick_pages("exam", urls, 3), [
            "https://exam.podlevskikh.com/zadanie/ege-informatics/1", "https://exam.podlevskikh.com/zadanie/oge-math/1",
            "https://exam.podlevskikh.com/zadanie/ege-physics/1"])
        self.assertEqual(G.pick_pages("exam", urls, 5)[3], "https://exam.podlevskikh.com/zadanie/ege-informatics/2")
        py = ["https://python.podlevskikh.com/ege-informatika/vse-zadaniya/", "https://python.podlevskikh.com/ege-informatika/zadanie-1/",
              "https://python.podlevskikh.com/ru/ege-informatika/zadanie-1/"]
        self.assertEqual(G.pick_pages("python", py, 2), py[1::-1])
        ph = ["https://physics.podlevskikh.com/topics/waves", "https://physics.podlevskikh.com/experiments",
              "https://physics.podlevskikh.com/experiments/pendulum", "https://physics.podlevskikh.com/topics/mechanics"]
        self.assertEqual(G.pick_pages("physics", ph, 2), [ph[3], ph[2]])

    def test_expected_prefill(self):
        self.assertEqual(G.expected_prefill(GOOD), {"src": "exam", "exam": "ege", "subject": "physics", "task": 24})
        self.assertEqual(G.expected_prefill(T + "/x/?exam=inf&task=7&utm_source=python.podlevskikh.com"),
                         {"src": "python", "exam": "ege", "subject": "informatics", "task": 7})
        self.assertEqual(G.expected_prefill(T + "/x/?exam=zzz&task=abc&utm_content=zadanie-5&source=calc")["task"], 5)
        self.assertEqual(G.expected_prefill(T + "/x/?exam=zzz&task=99")["exam"], "")


class TestLinkSelection(unittest.TestCase):
    HEAD = T + "/ege-physics/?source=exam&utm_source=exam.podlevskikh.com"
    EXAM = T + "/ege-physics/?exam=ege&subject=physics&source=exam"
    TASK = T + "/ege-physics/?exam=ege&subject=physics&task=24&source=exam"
    UTM = T + "/ege-physics/?utm_source=exam.podlevskikh.com"

    def test_specificity(self):
        self.assertEqual(G.link_specificity(self.TASK), "task")
        self.assertEqual(G.link_specificity(self.EXAM), "exam")
        self.assertEqual(G.link_specificity(self.HEAD), "utm")
        self.assertEqual(G.link_specificity(T + "/x/?utm_content=zadanie-5&source=calc"), "task")

    def test_task_button_beats_header(self):
        c = [{"i": 0, "href": self.HEAD}, {"i": 1, "href": self.EXAM}, {"i": 2, "href": self.TASK}]
        self.assertEqual(G.order_by_specificity(c)[0]["href"], self.TASK)

    def test_only_utm_stays_utm_and_ties_keep_dom_order(self):
        c = [{"i": 0, "href": self.UTM}, {"i": 1, "href": self.HEAD}]
        self.assertEqual([x["i"] for x in G.order_by_specificity(c)], [0, 1])
        self.assertEqual(G.link_specificity(G.order_by_specificity(c)[0]["href"]), "utm")

    def test_judge_fails_on_task_mismatch(self):
        facts = {"intake": {"visible": True, "taskNumber": "7", "taskExam": "ege-physics", "h3": "Задание 24"},
                 "lead": {"lead_task": "24", "lead_exam": "ege-physics", "lead_src": "exam"}}
        p = G.judge_prefill(self.TASK, facts)
        self.assertTrue(any("номер задания в форме '7', в ph 24" in x for x in p), p)
        facts["intake"]["taskNumber"] = "24"
        self.assertEqual(G.judge_prefill(self.TASK, facts), [])

    def test_judge_fails_when_task_field_absent(self):
        facts = {"intake": None, "zayavka": {"visible": True, "exam": "ege-physics", "options": []}, "lead": {}}
        self.assertTrue(any("поля номера задания" in x for x in G.judge_prefill(self.TASK, facts)))


FIX2 = {
    "hdrtask": page(btn("%s/ege-physics/?source=exam&utm_source=exam.podlevskikh.com" % T) + btn(GOOD)),
    "utmonly": page(btn("%s/ege-physics/?source=exam&utm_source=exam.podlevskikh.com" % T)),
}
FIXTURES.update({H + k: v for k, v in FIX2.items()})


class TestChosenLinkInGate(unittest.TestCase):
    def test_picks_task_link_and_reports(self):
        res = run(("hdrtask", "utmonly"), VIEWS[:1])
        e = {x["page"]: x for x in res["checked"]}
        a = e[H + "hdrtask"]
        self.assertEqual(a["chosen_link_specificity"], "task")
        self.assertEqual(str(a["prefilled_task"]), "24")
        self.assertEqual(G.P.qs(a["href"]).get("task"), "24")
        self.assertEqual(problems(res, "hdrtask"), [])
        self.assertEqual(e[H + "utmonly"]["chosen_link_specificity"], "utm")
        self.assertIsNone(e[H + "utmonly"]["prefilled_task"])

    def test_task_mismatch_is_fail(self):
        # tutor-фикстура без предзаполнения номера: ph task=24, поле не заполнено -> FAIL
        fx = dict(FIXTURES)
        fx[H + "np2"] = page(btn("%s/ege-physics-np/?%s" % (T, PH)))
        res = G.run_gate([("exam", H + "np2")], VIEWS[:1], "local", fx, TUTOR_FX, render_wait=0.6)
        self.assertEqual(res["verdict"], "FAIL")
        self.assertEqual(res["checked"][0]["chosen_link_specificity"], "task")


class TestOfflineGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t0 = time.monotonic()
        cls.pos = run(("good", "hidden"), VIEWS)   # хороший путь и «скрыта на мобильном» - на всех 3 viewport
        cls.alt = run(("blank", "js"), [VIEWS[0], VIEWS[2]])   # target=_blank и кнопка от JS - на крайних (самом узком и самом широком)
        cls.neg = run(("noph", "nolink", "covered", "e404", "stripped", "noprefill", "wrongexam"), VIEWS[:1])
        cls.secs = time.monotonic() - t0

    def test_good_paths_pass_on_all_viewports(self):
        for name, res, views in (("good", self.pos, G.VIEWS), ("blank", self.alt, (G.VIEWS[0], G.VIEWS[2])),
                                 ("js", self.alt, (G.VIEWS[0], G.VIEWS[2]))):
            for v in views:
                self.assertEqual(problems(res, name, v), [], (name, v))
                rows = [e for e in res["checked"] if e["page"] == H + name and e["view"] == v]
                self.assertEqual(len(rows), 1, (name, v))
                self.assertTrue(rows[0]["ok"], rows[0])
                self.assertTrue(rows[0]["arrived"].startswith(T + "/ege-physics/"), rows[0])
                self.assertEqual(G.P.qs(rows[0]["arrived"]).get("task"), "24")   # ph доехал без изменений

    def test_hidden_button_caught_on_all_viewports(self):
        for v in G.VIEWS:
            p = problems(self.pos, "hidden", v)
            self.assertEqual(len(p), 1, (v, p))
            self.assertIn("не видна", p[0])

    def test_no_traffic_leaks(self):
        self.assertTrue(any("exam.podlevskikh.com/lead" in b for b in self.pos["blocked_out"]), self.pos["blocked_out"])
        self.assertGreater(self.pos["stats_swallowed"], 0)

    def _one(self, name, *words):
        p = problems(self.neg, name)
        self.assertEqual(len(p), 1, (name, p))
        for w in words:
            self.assertIn(w, p[0], name)

    def test_no_ph(self):
        self._one("noph", "без ph")

    def test_no_link(self):
        self._one("nolink", "нет ни одной ссылки на tutor")

    def test_covered_button(self):
        self._one("covered", "перекрыта")

    def test_tutor_404(self):
        self._one("e404", "HTTP 404")

    def test_ph_stripped_by_redirect(self):
        p = problems(self.neg, "stripped")
        self.assertTrue(any("ph потерян" in x and "task" in x for x in p), p)

    def test_form_without_prefill(self):
        p = problems(self.neg, "noprefill")
        self.assertTrue(any("#task-intake осталась скрытой" in x for x in p), p)

    def test_wrong_exam_in_ph_is_caught(self):
        # ph говорит ОГЭ, а посадочная ЕГЭ: форма #zayavka предзаполнена ЕГЭ -> человек подаст заявку не на тот экзамен
        p = problems(self.neg, "wrongexam")
        self.assertTrue(any("zayavka" in x and "oge-physics" in x for x in p), p)


def _dns_ok():
    try:
        socket.gethostbyname("tutor.podlevskikh.com")
        socket.gethostbyname("exam.podlevskikh.com")
        return True
    except OSError:
        return False


@unittest.skipUnless(os.environ.get("TUTOR_MOBILE_PATH_LIVE") == "1", "живой прогон: TUTOR_MOBILE_PATH_LIVE=1")
class TestLiveMobilePath(unittest.TestCase):
    def test_live_sources_to_tutor(self):
        if not _dns_ok():
            self.skipTest("нет DNS: сеть недоступна")
        try:
            pages = G.gather_pages(G.SITES, 3)
            res = G.run_gate(pages, VIEWS, "local")
        except G.Infra as e:
            self.skipTest("инфраструктура: %s" % e)
        if res["verdict"] == "INFRA":
            self.skipTest("инфраструктура: %s" % res["infra"][:3])
        self.assertEqual(res["gaps"], [], "\n" + "\n".join("%s · %s · %s · %s" % (
            g["site"], g["page"], g["view"], g["problem"]) for g in res["gaps"]))


if __name__ == "__main__":
    unittest.main()
