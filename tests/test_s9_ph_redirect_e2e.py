# -*- coding: utf-8 -*-
"""S9 21.12: регресс «ph пути не теряется при редиректе» + сквозной путь «посадочная → tutor → заявка» по каждому экзамену
(ЕГЭ информатика, ОГЭ математика, ветка Python) на 360×800 и 1280×800.
ph = параметры пути source/exam/subject/task + utm_source: по ним воронка (funnel-daily, ph exam-inf / oge-math / py-inf)
режет клики и заявки. Редирект, который съел query, молча превращает заявку в «без источника» — поэтому гоняем вход
через три реальных пути потери: (1) адрес без хвостового «/» (GitHub Pages отвечает 301 — здесь SimpleHTTP 301),
(2) двойной переход 301→301 (http→https/www→apex на фронте), (3) контроль: редирект, который query ЕСТЬ режет, тест обязан
увидеть как потерю ph. Плюс статика: на страницах tutor нет JS/meta-редиректов, способных съесть query.
Наружу ничего не уходит (POST /lead, mailto, stats перехвачены). Chromium обязателен (venv ~/.venv/playwright)."""
import os
import re
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_e2e_path as E  # noqa: E402
    import test_s9_exam_inf_ogemath_e2e as X  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PH_KEYS = ("source", "exam", "subject", "task", "utm_source")
PY_PATH = "/ege-informatics/python/"


def py_link(n):
    """Ссылка со страницы задания ветки Python (python.podlevskikh.com) на посадочную Python-ветки."""
    q = [("exam", "inf"), ("source", "python"), ("task", str(n)), ("utm_source", "python.podlevskikh.com"),
         ("utm_medium", "ege-stuck"), ("utm_campaign", "ege-stuck-%d" % n)]
    return PY_PATH + "?" + urllib.parse.urlencode(q)


def ph_of(url):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    return {k: q[k][0] for k in PH_KEYS if k in q}


def no_slash(link):
    p, q = link.split("?", 1)
    return p.rstrip("/") + "?" + q


class TestStaticNoRedirects(unittest.TestCase):
    def test_no_client_redirects_on_landings(self):
        bad = re.compile(r"http-equiv=[\"']?refresh|location\.(replace|assign)\(|location\.href\s*=|history\.(replaceState|pushState)", re.I)
        for rel in ("ege-informatics/index.html", "ege-informatics/python/index.html", "oge-math/index.html",
                    "assets/ai-task-paste.js", "assets/zayavka.js", "assets/site.js"):
            s = open(os.path.join(ROOT, rel), encoding="utf-8").read()
            self.assertIsNone(bad.search(s), rel)


class TestPhSurvivesRedirect(E.TestE2EPath):
    def hop_ctx(self, view, hop):
        """Контекст + маршрут /hop/*: отвечает 301 на цель из ?to= (hop='keep') или без query (hop='drop')."""
        ctx, hits, leads = self.ctx(view)

        def route(rt):
            u = urllib.parse.urlsplit(rt.request.url)
            to = urllib.parse.parse_qs(u.query)["to"][0]
            if hop == "drop":
                to = to.split("?", 1)[0]
            return rt.fulfill(status=301, headers={"Location": self.base + to}, body="")
        ctx.route(re_hop(), route)
        return ctx, hits, leads

    def assert_ph(self, pg, link, where):
        self.assertEqual(ph_of(pg.url), ph_of(self.base + link), where)

    def check_form(self, pg, exam_id, n, where):
        pg.locator("#task-intake").scroll_into_view_if_needed()
        self.assertEqual(pg.input_value("#task-number"), str(n), where)
        hidden = {k: pg.input_value('#task-intake input[name="%s"]' % k) for k in ("lead_src", "lead_exam", "lead_task")}
        self.assertEqual(hidden["lead_task"], str(n), where)
        self.assertEqual(hidden["lead_exam"], exam_id, where)

    def run_via(self, view, link, exam_id, n, src, via):
        name = view[0]
        where = (name, exam_id, n, via)
        if via == "direct":
            first = link
        elif via == "no-slash":
            first = no_slash(link)
        else:   # двойной 301: наш хоп (как http→https/www→apex) → серверный 301 «без слэша → со слэшем» → страница
            first = "/hop/a?" + urllib.parse.urlencode({"to": no_slash(link)})
        ctx, hits, leads = self.hop_ctx(view, "keep")
        pg = self.page(ctx, first, name)
        self.assert_ph(pg, link, where)                       # query дошёл до конечной страницы
        self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-" + src], where)
        self.check_form(pg, exam_id, n, where)
        self.no_hscroll(pg, view[1], where)
        pg.fill("#task-intake textarea", "Не понимаю, как решать это задание: проверьте мой ход решения.")
        pg.locator("#task-mail").scroll_into_view_if_needed()
        pg.click("#task-mail")
        pg.wait_for_timeout(600)
        self.assertEqual(self.ev(hits, "path-form"), ["path-form-" + src], where)
        self.assertEqual(self.ev(hits, "lead-"), ["lead-%s-%s-z%d" % (src, exam_id, n)], where)

    def test_exam_paths_all_views_all_redirects(self):
        for view in E.VIEWS:
            for exam_id, n in (("ege-informatics", 13), ("oge-math", 20)):
                for via in ("direct", "no-slash", "double-301"):
                    with self.subTest(view=view[0], exam=exam_id, n=n, via=via):
                        self.run_via(view, X.exam_link(exam_id, n), exam_id, n, "exam", via)

    def test_python_branch_all_views_all_redirects(self):
        for view in E.VIEWS:
            for via in ("direct", "no-slash", "double-301"):
                with self.subTest(view=view[0], via=via):
                    self.run_via(view, py_link(25), "ege-informatics", 25, "python", via)

    def test_control_dropping_redirect_is_detected(self):
        """Контроль чувствительности: если редирект режет query — ph пропадает, и проверка это ловит."""
        link = X.exam_link("oge-math", 20)
        ctx, hits, leads = self.hop_ctx(E.VIEWS[0], "drop")
        pg = self.page(ctx, "/hop/a?" + urllib.parse.urlencode({"to": link}), "ctl")
        self.assertEqual(ph_of(pg.url), {})
        self.assertNotEqual(ph_of(pg.url), ph_of(self.base + link))
        self.assertEqual(self.ev(hits, "path-arrival"), [])
        self.assertEqual(self.ev(hits, "lead-"), [])      # заявка без ph не приписывается пути ложно


def re_hop():
    return re.compile(r".*/hop/a\?.*")


# унаследованные сценарии test_s9_e2e_path здесь не повторяем — их гоняет свой файл
for _k in [k for k in vars(E.TestE2EPath) if k.startswith("test_")]:
    setattr(TestPhSurvivesRedirect, _k, None)

if __name__ == "__main__":
    unittest.main()
