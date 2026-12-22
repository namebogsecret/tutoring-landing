# -*- coding: utf-8 -*-
"""S9 22.12: сквозной путь по НАСТОЯЩИМ href CTA к репетитору со страниц заданий сайтов-источников (physics / exam /
python / calc; снимок ссылок 2026-12-22 — tests/fixtures/ph_live_links.json) и регресс потери ph-параметров.
Путь: локальная копия страницы источника (route на хост источника) с <a> с настоящим текстом и НАСТОЯЩИМ href →
КЛИК → tutor (route на tutor.podlevskikh.com отвечает 302 на локальный сервер с тем же путём и query; слэш-вариант python
сохраняется как есть) → предзаполненная форма → контакт в #zayavka → перехваченный POST /lead. Наружу ничего не уходит.
Ограничение calc: страниц заданий у calc нет, CTA ведёт на главную tutor (без формы и без скриптов атрибуции) — тест
фиксирует, что источник/номер не придумываются и заявки не возникает. Chromium обязателен (venv ~/.venv/playwright)."""
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import test_s9_e2e_path as E  # noqa: E402
except ImportError:
    if __name__ == "__main__":
        print("SKIP: playwright не установлен")
        sys.exit(0)
    raise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures", "ph_live_links.json")
LINKS = json.load(open(FIX, encoding="utf-8"))
TUTOR = "https://tutor.podlevskikh.com"
HOST = {"physics": "physics.podlevskikh.com", "exam": "exam.podlevskikh.com", "python": "python.podlevskikh.com",
        "calc": "calculators.podlevskikh.com"}
LANDINGS = ("/", "/ege-physics/", "/ege-informatics/", "/ege-math/", "/oge-physics/", "/oge-math/", "/oge-informatics/")
PH_KEYS = ("source", "exam", "subject", "task", "utm_source")
XSS = "<img src=x onerror=window.__x=1>"
# ссылки, из которых по контракту строится полная заявка (у calc номера/экзамена нет)
FULL = [l for l in LINKS if l["source"] != "calc"]
CALC = [l for l in LINKS if l["source"] == "calc"]


def lid(l):
    return l["id"]


def parts(href):
    u = urllib.parse.urlsplit(href)
    return u.path, urllib.parse.parse_qsl(u.query, keep_blank_values=True)


def link_with(href, key, mode, value=None):
    """Ссылка с испорченным ph-ключом: del / val (значение подставлено); остальные параметры и порядок сохранены."""
    path, q = parts(href)
    out = []
    for k, v in q:
        if k != key:
            out.append((k, v))
        elif mode == "val":
            out.append((k, value))
    return path + "?" + urllib.parse.urlencode(out)


def exp_of(l):
    """Ожидание из самой ссылки: (exam-слаг формы, номер, источник)."""
    q = dict(parts(l["href"])[1])
    return q["exam"] + "-" + q["subject"], int(q["task"]), q["source"]


class TestLiveLinks(E.TestE2EPath):
    # ---------- фикстура ----------
    def test_fixture_format(self):
        self.assertEqual({l["source"] for l in LINKS}, set(HOST))
        for l in LINKS:
            self.assertTrue(l["href"].startswith(TUTOR), l["id"])
            self.assertEqual(l["snapshot_date"], "2026-12-22")
            self.assertEqual(urllib.parse.urlsplit(l["page_url"]).hostname, HOST[l["source"]], l["id"])
            path, q = parts(l["href"])
            qd = dict(q)
            self.assertTrue(path in LANDINGS or path in ("", "/", "/ege-informatics", "/ege-physics"), (l["id"], path))
            if l["source"] != "calc":
                self.assertIn(path.rstrip("/") + "/", LANDINGS, l["id"])
                self.assertIn("task", qd, l["id"])
                self.assertEqual(qd.get("source"), l["source"], l["id"])
                self.assertEqual(qd.get("utm_source"), HOST[l["source"]], l["id"])
            else:
                self.assertEqual(qd.get("utm_source"), "calculators", l["id"])
                self.assertTrue(l.get("note"), l["id"])
                self.assertFalse({"exam", "task", "source"} & set(qd), l["id"])
        self.assertTrue(any(l["href"].startswith(TUTOR + "/ege-informatics?") for l in LINKS))   # слэш-вариант python

    # ---------- инфраструктура ----------
    def open_source(self, view, l):
        """Контекст + страница-источник с настоящей ссылкой; tutor-хост перенаправлен на локальный сервер."""
        ctx, hits, leads = self.ctx(view)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("mailto:*", lambda rt: rt.abort())
        self.addCleanup(lambda: self.assertEqual(errs, [], l["id"]))
        html = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
                '<title>src</title><body><p>Страница задания</p><a id="cta" href="%s">%s</a></body>'
                % (l["href"].replace("&", "&amp;"), l["link_text"]))
        pg.route(l["page_url"], lambda rt: rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))

        def tutor(rt):
            u = urllib.parse.urlsplit(rt.request.url)
            rt.fulfill(status=302, headers={"Location": self.base + (u.path or "/") + ("?" + u.query if u.query else "")}, body="")
        pg.route(TUTOR + "/**", tutor)
        pg.route(TUTOR + "?**", tutor)
        pg.route(TUTOR, tutor)
        return pg, hits, leads, errs

    def click_through(self, view, l):
        pg, hits, leads, errs = self.open_source(view, l)
        pg.goto(l["page_url"])
        self.assertEqual(pg.inner_text("#cta"), l["link_text"])
        self.assertEqual(pg.get_attribute("#cta", "href"), l["href"])        # настоящий href, не переписан
        with pg.expect_navigation():
            pg.click("#cta")
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(300)
        return pg, hits, leads

    def state(self, pg):
        """Снимок формы заявки репетитору: что реально видит человек и что уйдёт."""
        return pg.evaluate("""() => {
          const v = s => { const e = document.querySelector(s); return e ? e.value : null; };
          const h = n => { const e = document.querySelector('#task-intake input[name="' + n + '"]'); return e ? e.value : null; };
          return { h3: (document.querySelector('#task-intake h3') || {}).textContent || null,
                   num: v('#task-number'), exam: v('#task-exam'), zexam: v('#zv-exam'),
                   src: h('lead_src'), lexam: h('lead_exam'), ltask: h('lead_task'), lfrom: h('lead_from'),
                   arrival: (document.querySelector('#task-arrival') || {}).textContent || null,
                   x: window.__x === undefined, injected: !!document.querySelector('img[src="x"]'),
                   zayavka: !!document.querySelector('#zayavka-form'), intake: !!document.querySelector('#task-intake') }; }""")

    def send_lead(self, pg, leads, role="родитель", hits=None, event=True):
        pg.locator("#zayavka").scroll_into_view_if_needed()
        pg.fill("#zv-email", "test@example.com")
        pg.check("#zv-consent")
        pg.select_option("#zv-role", role)
        n = len(leads)
        pg.click("#zv-send")
        for _ in range(30):
            if len(leads) > n:
                break
            pg.wait_for_timeout(100)
        self.assertEqual(len(leads), n + 1)
        # событие lead-* уходит асинхронно, после ответа сервера
        for _ in range(50 if (event and hits is not None) else 8):
            if event and hits is not None and any("/cta-lead-" in h and "lead-sent-" not in h for h in hits):
                break
            pg.wait_for_timeout(40)
        return leads[-1]

    def fast(self, view, path, shared=None):
        """shared = (ctx, hits, leads) от self.ctx(view): один контекст на ссылку, счётчики сбрасываются, localStorage чистый"""
        if shared:
            ctx, hits, leads = shared
            del hits[:], leads[:]
        else:
            ctx, hits, leads = self.ctx(view)
        pg = ctx.new_page()
        self.addCleanup(pg.close)
        pg.add_init_script("try{localStorage.clear()}catch(e){}")
        pg.route(re.compile(r"https://fonts\.(googleapis|gstatic)\.com/.*"), lambda rt: rt.abort())   # шрифты не нужны, ускоряет load
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("mailto:*", lambda rt: rt.abort())
        pg.goto(self.base + (path[len(TUTOR):] if path.startswith(TUTOR) else path))
        pg.wait_for_load_state("load")
        pg.wait_for_timeout(120)
        return pg, hits, leads, errs

    def full_checks(self, st, body, hits, l, where, leads_n=1, utm="host"):
        """Что ОБЯЗАНО доехать от полной живой ссылки до заявки. На сломанной ссылке эти проверки падают (см. контроль)."""
        slug, n, src = exp_of(l)
        self.assertEqual(st["src"], src, where)
        self.assertEqual((st["lexam"], st["ltask"]), (slug, str(n)), where)
        self.assertEqual((st["num"], st["exam"]), (str(n), slug), where)
        self.assertEqual(st["h3"], "Репетитор по заданию %d %s" % (n, "ЕГЭ по физике" if "physics" in slug else "ЕГЭ по информатике"), where)
        self.assertIn(HOST[src], st["arrival"] or "", where)
        self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-" + src], where)
        self.assertEqual(body["source_site"], "tutor/%s/t%d" % (slug, n), where)
        self.assertEqual((body["exam"], body["subject"]), tuple(slug.split("-")), where)
        if utm == "host":
            utm = HOST[src]
        self.assertEqual(body.get("utm_source"), utm, where)
        self.assertEqual(self.ev(hits, "lead-"), ["lead-%s-%s-z%d" % (src, slug, n)] * leads_n, where)

    # ---------- основной путь: клик по настоящей ссылке ----------
    def test_click_to_lead_physics_exam_python(self):
        for view in E.VIEWS:
            for l in FULL:
                with self.subTest(view=view[0], link=lid(l)):
                    slug, n, src = exp_of(l)
                    pg, hits, leads = self.click_through(view, l)
                    self.assertEqual(urllib.parse.urlsplit(pg.url).query, urllib.parse.urlsplit(l["href"]).query)
                    st = self.state(pg)
                    self.no_hscroll(pg, view[1], lid(l))
                    # письмо-путь: форма задания → mailto (перехвачен) → path-form + lead-*
                    pg.fill("#task-intake textarea", "Не понимаю, как решать это задание: проверьте мой ход.")
                    pg.locator("#task-mail").scroll_into_view_if_needed()
                    pg.click("#task-mail")
                    pg.wait_for_timeout(400)
                    mail = urllib.parse.parse_qs(urllib.parse.urlsplit(pg.get_attribute("#task-mail", "href")).query).get("body", [""])[0]
                    self.assertIn("№%d" % n, mail, lid(l))
                    self.assertIn("Источник: %s" % HOST[src], mail, lid(l))
                    self.assertEqual(self.ev(hits, "path-form"), ["path-form-" + src], lid(l))
                    self.assertEqual(self.ev(hits, "lead-"), ["lead-%s-%s-z%d" % (src, slug, n)], lid(l))
                    # заявка-путь: контакт в #zayavka → POST (перехвачен)
                    body = self.send_lead(pg, leads)
                    pg.wait_for_timeout(600)
                    self.assertEqual(body["role"], "родитель")
                    self.assertNotIn("source", body)      # контракт: zayavka.js поля source не шлёт — источник это utm_source + source_site
                    self.full_checks(st, body, hits, l, lid(l), leads_n=2)   # письмо-путь и заявка-путь считаются отдельно
                    print("EVENTS", lid(l), self.ev(hits, "lead-"), self.ev(hits, "path"))

    def test_python_no_slash_survives_redirect(self):
        """слэш-вариант python (/ege-informatics?...) проходит серверный 301 с сохранением query"""
        l = next(x for x in LINKS if x["id"] == "python-z2-top")
        self.assertIn("/ege-informatics?", l["href"])
        pg, hits, leads = self.click_through(E.VIEWS[0], l)
        self.assertTrue(urllib.parse.urlsplit(pg.url).path.endswith("/ege-informatics/"), pg.url)
        self.assertEqual(self.state(pg)["src"], "python")

    # ---------- calc ----------
    def test_calc_links_no_task_pages(self):
        """calc: страниц заданий нет, CTA ведёт на главную tutor. Контракт: посадочная открывается без ошибок, источник/номер
        не придумываются; формы заявки на главной нет, поэтому заявка с этой ссылки не создаётся (utm_source=calculators до
        POST не доходит — нечему его слать). Ограничение зафиксировано в ГРАБЛИ/todo S2."""
        for view in E.VIEWS:
            for l in CALC:
                with self.subTest(view=view[0], link=lid(l)):
                    pg, hits, leads = self.click_through(view, l)
                    self.assertEqual(urllib.parse.urlsplit(pg.url).path, "/")
                    self.assertEqual(urllib.parse.parse_qs(urllib.parse.urlsplit(pg.url).query)["utm_source"], ["calculators"])
                    st = self.state(pg)
                    self.assertFalse(st["zayavka"] or st["intake"])
                    self.assertIsNone(st["arrival"])
                    self.assertEqual((st["src"], st["lexam"], st["ltask"], st["num"]), (None, None, None, None))
                    self.assertEqual(self.ev(hits, "path"), [])
                    self.assertEqual(self.ev(hits, "lead-"), [])
                    self.assertEqual(leads, [])
                    self.no_hscroll(pg, view[1], lid(l))

    def test_calc_utm_does_not_invent_source_on_landing(self):
        """calc-ссылка с utm_source=calculators, открытая на посадочной (как если бы CTA вела на неё): источник calc не
        придумывается из utm без source (calculators* → не в FROM), номера и экзамена в заявке нет; utm_source уходит как есть"""
        view = E.VIEWS[0]
        pg, hits, leads, errs = self.fast(view, "/ege-physics/?utm_source=calculators&utm_medium=cta")
        st = self.state(pg)
        self.assertEqual((st["num"], st["ltask"]), (None, ""))
        body = self.send_lead(pg, leads, hits=hits, event=False)
        self.assertEqual(body["source_site"], "tutor/ege-physics")
        self.assertEqual((body["utm_source"], body["utm_medium"]), ("calculators", "cta"))
        self.assertNotIn("task", body)
        self.assertEqual(errs, [])
        print("CALC", st["src"], st["arrival"], self.ev(hits, "path"), self.ev(hits, "lead-"))

    # ---------- регресс потери параметров ----------
    # матрица дорогая (~2.5 с на вариант): полная — на трёх источниках в mobile и на python в desktop; у physics «-summary»
    # (utm_content=zadanie-1-summary, запасного номера нет) и exam-physics — только task/source, где поведение отличается
    VAR_IDS = ("physics-z1-mini", "exam-inf-z1", "python-z2-top")
    PARTIAL = {"physics-z1-summary": ("task", "source"), "exam-physics-z1": ("task", "source")}
    DESKTOP_IDS = ("python-z2-top",)

    @staticmethod
    def variants(keys=PH_KEYS):
        out = []
        for key in keys:
            out += [(key, "del", None), (key, "val", "zzz"), (key, "val", ""), (key, "val", XSS)]
            if key == "task":
                out += [(key, "val", v) for v in ("0", "99", "-1", "1e9", "abc")]
        return out

    def check_variant(self, l, key, mode, val, st, body, hits, errs, where):
        slug, n, src = exp_of(l)
        self.assertEqual(errs, [], where)                              # форма не падает
        self.assertTrue(st["x"], where)                                # XSS не исполнился
        self.assertFalse(st["injected"], where)                        # и не попал в DOM как разметка
        blob = json.dumps([st["h3"], st["num"], st["exam"], st["src"], st["lexam"], st["arrival"]], ensure_ascii=False)
        self.assertNotIn("onerror", blob, where)
        self.assertRegex(st["lfrom"] or "", r"^[a-z0-9-]{0,60}$", where)   # hidden lead_from: только закрытый алфавит
        for k in ("source_site", "exam", "subject"):
            self.assertNotIn("<", str(body[k]), where)
        if key == "task":
            uc = dict(parts(l["href"])[1]).get("utm_content", "")
            fb = bool(re.match(r"^zadanie-\d{1,2}$", uc))
            digits = mode == "val" and bool(re.match(r"^\d{1,2}$", val))
            if fb and not digits:                     # номер берётся из utm_content=zadanie-N (physics)
                return self.full_checks(st, body, hits, l, where)
            # номера нет: поле «Номер задания» и «-z<N>» отсутствуют, источник и экзамен остаются (деградация, не потеря заявки)
            self.assertEqual((st["num"], st["exam"], st["ltask"], st["h3"]), (None, None, "", "Ваша задача"), where)
            self.assertEqual((st["src"], st["lexam"]), (src, slug), where)
            self.assertEqual(self.ev(hits, "path-arrival"), ["path-arrival-" + src], where)
            self.assertEqual(self.ev(hits, "lead-"), ["lead-%s-%s" % (src, slug)], where)
            # POST: «99» (две цифры) zayavka.js пропускает в source_site (до 99), остальное — без номера
            self.assertEqual(body["source_site"], "tutor/%s%s" % (slug, "/t99" if (mode == "val" and val == "99") else ""), where)
            return None
        if key == "utm_source":
            exp = None if (mode == "del" or val == "") else val[:64]
            return self.full_checks(st, body, hits, l, where, utm=exp)
        return self.full_checks(st, body, hits, l, where)          # source/exam/subject: ссылка и страница держат заявку

    def run_variants(self, view, ids, partial=None):
        for l in LINKS:
            keys = PH_KEYS if l["id"] in ids else (partial or {}).get(l["id"])
            if not keys:
                continue
            shared = self.ctx(view)
            for key, mode, val in self.variants(keys):
                href = link_with(l["href"], key, mode, val)
                where = (view[0], lid(l), key, mode, val)
                with self.subTest(where=where):
                    pg, hits, leads, errs = self.fast(view, href, shared)
                    st = self.state(pg)
                    body = self.send_lead(pg, leads, hits=hits)
                    pg.close()
                    self.check_variant(l, key, mode, val, st, body, hits, errs, where)

    def test_param_loss_mobile(self):
        self.run_variants(E.VIEWS[0], self.VAR_IDS, self.PARTIAL)

    def test_param_loss_desktop(self):
        self.run_variants(E.VIEWS[1], self.DESKTOP_IDS)

    # ---------- контроль: тест отличает сломанную ссылку от полной ----------
    def test_control_broken_link_is_distinguishable(self):
        for view in E.VIEWS:
            for l in [x for x in FULL if x["id"] in self.DESKTOP_IDS + ("exam-physics-z1",)]:
                with self.subTest(view=view[0], link=lid(l)):
                    path, _ = parts(l["href"])
                    # полная ссылка: проверки источника проходят
                    pg, hits, leads, errs = self.fast(view, l["href"])
                    st, body = self.state(pg), self.send_lead(pg, leads, hits=hits)
                    self.full_checks(st, body, hits, l, lid(l))
                    # «сломанная» ссылка: только путь, без ph вообще
                    pg2, hits2, leads2, errs2 = self.fast(view, path)
                    st2, body2 = self.state(pg2), self.send_lead(pg2, leads2, hits=hits2, event=False)
                    with self.assertRaises(AssertionError):
                        self.full_checks(st2, body2, hits2, l, lid(l))
                    # и фиксируем, что именно у сломанной: заявка есть, но без источника/номера/событий пути
                    slug = exp_of(l)[0]
                    self.assertEqual((st2["src"], st2["lexam"], st2["ltask"]), ("site", slug, ""))
                    self.assertIsNone(st2["arrival"])
                    self.assertEqual((st2["num"], st2["exam"]), (None, None))
                    self.assertEqual(body2["source_site"], "tutor/" + slug)
                    self.assertNotIn("utm_source", body2)
                    self.assertEqual(self.ev(hits2, "path"), [])
                    self.assertEqual(self.ev(hits2, "lead-"), [])
                    self.assertEqual(errs + errs2, [])
