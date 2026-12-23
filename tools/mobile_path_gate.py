# -*- coding: utf-8 -*-
"""S9 24.12: мобильный сквозной гейт «живая страница-источник -> кнопка репетитора -> tutor (ph) -> форма заявки».

Живой человек на телефоне: открывает справочник/тренажёр на exam/python/physics.podlevskikh.com, тапает кнопку
репетитора и попадает на tutor.podlevskikh.com с ph (source/exam/subject/task/utm_source); форма заявки должна быть
предзаполнена, достижима и не вылезать за экран. tools/ph_contract.py проверяет то же ТОЛЬКО по HTML (не видит кнопки,
которые рисует JS, и не знает, доезжает ли тап); этот гейт гоняет настоящий Chromium (Playwright) на 3 мобильных viewport.

  ~/.venv/playwright/bin/python tools/mobile_path_gate.py --json
  ... --sites exam,python --views 390x844 --tutor local|live --pages-per-site 3 --pages URL,URL

Коды выхода: 0 зелёный, 1 есть разрывы пути, 2 инфраструктура (нет сети/браузера/sitemap) - не разрыв.
Тестовый трафик в счётчики не попадает: stats/goatcounter/метрики подменяются пустым ответом, любой не-GET запрос
(POST /lead и т.п.) перехватывается и наружу не уходит, форма не отправляется никогда (в том числе на live).
--tutor local (по умолчанию): tutor.podlevskikh.com отдаётся из дерева репозитория (как GitHub Pages: /path -> 301 /path/,
каталог -> index.html, query сохраняется); live: настоящий tutor, но всё равно без отправок.
"""
import argparse
import json
import mimetypes
import os
import re
import sys
import time
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ph_contract as P  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITES = ("exam", "python", "physics")
VIEWS = ("360x800", "390x844", "412x915")
PH_KEYS = ("source", "exam", "subject", "task", "utm_source")
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Mobile Safari/537.36")
STAT_HOSTS = ("stats.podlevskikh.com", "mc.yandex.ru", "mc.yandex.com", "www.google-analytics.com",
              "www.googletagmanager.com", "google-analytics.com", "googletagmanager.com")
SUBJECTS = ("physics", "math", "informatics")
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"}


class Infra(Exception):
    """Нет сети/браузера/sitemap: это не разрыв пути, отдельный класс (код выхода 2)."""


# ---------- чистая логика ----------
def parse_view(s):
    m = re.match(r"^(\d{3,4})x(\d{3,4})$", s.strip())
    if not m:
        raise ValueError("viewport должен быть WxH, получено %r" % s)
    return int(m.group(1)), int(m.group(2))


def site_of(url):
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    first = h.split(".")[0]
    return first if first in P.SITES else h


def pick_pages(site, urls, n):
    """Детерминированные представители «справочника» и «тренажёра/задания» из sitemap, round-robin по группам, до n штук."""
    def paths(rx, key=None):
        out = []
        for u in sorted(set(urls)):
            m = re.match(rx, urllib.parse.urlsplit(u).path)
            if m:
                out.append((int(m.group(1)) if m.groups() and m.group(1).isdigit() else 0, u))
        out.sort(key=lambda t: (t[0], t[1]))
        return [u for _, u in out]
    if site == "exam":
        groups = [paths(r"^/zadanie/%s/(\d+)/?$" % k) for k in ("ege-informatics", "oge-math", "ege-physics")]
    elif site == "python":
        groups = [paths(r"^/ege-informatika/zadanie-(\d+)/?$"), paths(r"^/ege-informatika/vse-zadaniya/?$"),
                  paths(r"^/ege-informatika/?$")]
    elif site == "physics":
        groups = [paths(r"^/topics/[^/]+/?$"), paths(r"^/experiments/[^/]+/?$"), paths(r"^/zadanie-(\d+)-(?:ege|oge)-po-fizike/?$")]
    else:
        groups = []
    out, i = [], 0
    while len(out) < n and any(i < len(g) for g in groups):
        for g in groups:
            if i < len(g) and len(out) < n:
                out.append(g[i])
        i += 1
    return out


def has_ph(href):
    q = P.qs(href)
    return any(q.get(k) for k in PH_KEYS)


def expected_prefill(href):
    """Что обязана показать форма tutor по ph ссылки (по правилам ph-parse.js): {src, exam, subject, task}; пусто = не требуется."""
    q = P.qs(href)
    exam, subj = q.get("exam", "").strip().lower(), q.get("subject", "").strip().lower()
    if exam == "inf":
        exam, subj = "ege", "informatics"
    exam = exam if exam in P.VALID_EXAMS else ""
    subj = subj if subj in SUBJECTS else ""
    t = q.get("task", "").strip()
    if not re.match(r"^\d{1,2}$", t):
        m = re.match(r"^(oge-)?zadanie-(\d{1,2})$", q.get("utm_content", "").lower())
        t = m.group(2) if m else ""
    task = int(t) if t else 0
    task = task if 1 <= task <= 40 else 0
    return {"src": P.norm_source(href) or "", "exam": exam, "subject": subj, "task": task}


SPEC_RANK = {"task": 0, "exam": 1, "utm": 2}


def link_specificity(href):
    """Насколько ссылка конкретна: task (есть номер задания) > exam (есть экзамен/предмет) > utm (остальной ph). Разбор - expected_prefill."""
    q = P.qs(href)
    e = expected_prefill(href)
    if e["task"]:
        return "task"
    if e["exam"] or e["subject"] or q.get("exam") or q.get("subject"):
        return "exam"
    return "utm"


def order_by_specificity(cands):
    """ph-ссылки от самой специфичной к менее; при равенстве порядок DOM (sorted стабилен)."""
    return sorted(cands, key=lambda c: SPEC_RANK[link_specificity(c["href"])])


def judge_prefill(href, facts):
    """facts - то, что собрал браузер со страницы tutor (FORM_JS). -> список текстов проблем."""
    exp, probs = expected_prefill(href), []
    it, zv, lead = facts.get("intake"), facts.get("zayavka"), facts.get("lead") or {}
    if not ((it and it.get("visible")) or (zv and zv.get("visible"))):
        return ["на странице tutor нет видимой формы заявки (#task-intake / #zayavka-form)"]
    key = "%s-%s" % (exp["exam"], exp["subject"]) if exp["exam"] and exp["subject"] else ""
    if exp["task"] and not (it and it.get("visible")):
        probs.append("в ph есть task=%d, но поля номера задания (#task-intake/#task-number) в форме нет" % exp["task"])
    if it and not it.get("visible") and (exp["task"] or exp["src"]):
        probs.append("форма #task-intake осталась скрытой: скрипт предзаполнения (ph-parse/ai-task-paste) не сработал")
    if it and it.get("visible"):
        if exp["task"]:
            n = it.get("taskNumber")
            if n is None:
                probs.append("форма #task-intake не предзаполнена номером задания %d (нет #task-number)" % exp["task"])
            elif str(n) != str(exp["task"]):
                probs.append("номер задания в форме %r, в ph %d" % (n, exp["task"]))
            if str(exp["task"]) not in (it.get("h3") or "") :
                probs.append("заголовок формы %r не содержит номер задания %d" % (it.get("h3"), exp["task"]))
            if lead.get("lead_task") not in (str(exp["task"]),):
                probs.append("скрытое lead_task=%r, в ph task=%d" % (lead.get("lead_task"), exp["task"]))
        if key and exp["task"] and it.get("taskExam") not in (None, key):
            probs.append("экзамен в форме %r, в ph %s" % (it.get("taskExam"), key))
        if key and lead.get("lead_exam") not in (key,):
            probs.append("скрытое lead_exam=%r, в ph %s" % (lead.get("lead_exam"), key))
        if exp["src"] and lead.get("lead_src") != exp["src"]:
            probs.append("скрытое lead_src=%r, в ph источник %s" % (lead.get("lead_src"), exp["src"]))
    if zv and zv.get("visible") and key and zv.get("exam") != key and key in (zv.get("options") or []):
        probs.append("форма #zayavka предзаполнена экзаменом %r, в ph %s" % (zv.get("exam"), key))
    return probs


# ---------- браузерная часть ----------
FORM_JS = """() => {
  const vis = e => { if (!e) return false; const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return !e.hidden && s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0; };
  const form = document.querySelector('#task-intake'), zf = document.querySelector('#zayavka-form');
  const val = (f, n) => { const e = f && f.querySelector('input[name="' + n + '"]'); return e ? e.value : null; };
  const num = document.querySelector('#task-number'), sel = document.querySelector('#task-exam'), zx = document.querySelector('#zv-exam');
  const h3 = form && form.querySelector('h3');
  return {
    intake: form ? {visible: vis(form), taskNumber: num ? num.value : null, taskExam: sel ? sel.value : null,
                    h3: h3 ? h3.textContent : ''} : null,
    zayavka: zf ? {visible: vis(zf), exam: zx ? zx.value : null, options: zx ? [...zx.options].map(o => o.value) : []} : null,
    lead: form ? {lead_src: val(form, 'lead_src'), lead_exam: val(form, 'lead_exam'), lead_task: val(form, 'lead_task'),
                  lead_from: val(form, 'lead_from')} : {},
    scrollWidth: document.documentElement.scrollWidth, vw: innerWidth
  };
}"""

# достижимость контрола после прокрутки к нему: виден, внутри ширины экрана, не перекрыт
REACH_JS = """(sel) => {
  const e = document.querySelector(sel); if (!e) return {missing: true};
  e.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  const r = e.getBoundingClientRect(), vw = innerWidth, vh = innerHeight, cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  const top = document.elementFromPoint(Math.min(Math.max(cx, 0), vw - 1), Math.min(Math.max(cy, 0), vh - 1));
  const fr = (e.closest('form') || e).getBoundingClientRect();
  return {w: Math.round(r.width), h: Math.round(r.height), left: Math.round(r.left), right: Math.round(r.right), vw: vw,
          formRight: Math.round(fr.right), formLeft: Math.round(fr.left),
          covered: !!top && !(e === top || e.contains(top)), cover: top ? top.tagName + (top.id ? '#' + top.id : '') + (top.className && top.className.baseVal === undefined ? '.' + String(top.className).split(' ')[0] : '') : ''};
}"""

CAND_JS = """() => { const out = [];
  document.querySelectorAll('a[href]').forEach((a, i) => { let u; try { u = new URL(a.href); } catch (e) { return; }
    if (u.hostname === 'tutor.podlevskikh.com' || u.hostname.endsWith('.tutor.podlevskikh.com')) {
      a.setAttribute('data-mpg-i', String(i)); out.push({i: i, href: a.href, target: a.target || ''}); } });
  return out; }"""

TAP_JS = """(i) => {
  const a = document.querySelector('[data-mpg-i="' + i + '"]'); if (!a) return {gone: true};
  a.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  const r = a.getBoundingClientRect(), vw = innerWidth, vh = innerHeight, cx = r.left + r.width / 2, cy = r.top + r.height / 2;
  if (r.width < 2 || r.height < 2) return {ok: false, why: 'нулевой размер (display:none / свёрнуто)'};
  if (cx < 0 || cx >= vw || cy < 0 || cy >= vh) return {ok: false, why: 'вне экрана (центр ' + Math.round(cx) + ',' + Math.round(cy) + ' при ' + vw + 'x' + vh + ')'};
  const top = document.elementFromPoint(cx, cy);
  if (!top || !(a === top || a.contains(top))) return {ok: false, why: 'перекрыта элементом ' + (top ? top.tagName + (top.id ? '#' + top.id : '') + '.' + String(top.className && top.className.baseVal === undefined ? top.className : '').split(' ')[0] : 'null') + ' или pointer-events:none'};
  return {ok: true, x: cx, y: cy};
}"""


class Run:
    """Состояние одного прогона: что перехвачено наружу (для самопроверки «ничего не утекло»)."""

    def __init__(self, tutor="local", fixtures=None, tutor_fixtures=None, render_wait=10.0, root=ROOT):
        self.tutor, self.fixtures, self.tutor_fixtures = tutor, fixtures or {}, tutor_fixtures or {}
        self.render_wait, self.root = render_wait, root
        self.blocked, self.stats = [], []


def _local_tutor(run, rt):
    u = urllib.parse.urlsplit(rt.request.url)
    path = urllib.parse.unquote(u.path) or "/"
    fx = run.tutor_fixtures.get(path)
    if fx:
        status, headers, body = fx
        return rt.fulfill(status=status, headers=headers, body=body)
    fs = os.path.realpath(os.path.join(run.root, path.lstrip("/")))
    if not (fs == run.root or fs.startswith(run.root + os.sep)):
        return rt.fulfill(status=403, body="forbidden")
    if os.path.isdir(fs):
        if not path.endswith("/"):   # GitHub Pages: /path -> 301 /path/ (query сохраняется)
            loc = "https://%s%s/%s" % (u.netloc, u.path, ("?" + u.query) if u.query else "")
            return rt.fulfill(status=301, headers={"Location": loc}, body="")
        fs = os.path.join(fs, "index.html")
    if os.path.isfile(fs):
        ctype = mimetypes.guess_type(fs)[0] or "application/octet-stream"
        with open(fs, "rb") as f:
            return rt.fulfill(status=200, headers={"Content-Type": ctype + ("; charset=utf-8" if ctype.startswith("text/") or "javascript" in ctype else "")}, body=f.read())
    nf = os.path.join(run.root, "404.html")
    body = open(nf, "rb").read() if os.path.isfile(nf) else b"404"
    return rt.fulfill(status=404, headers={"Content-Type": "text/html; charset=utf-8"}, body=body)


def install_routes(ctx, run):
    def handler(rt):
        req = rt.request
        u = urllib.parse.urlsplit(req.url)
        host = (u.hostname or "").lower()
        if req.method not in ("GET", "HEAD"):
            run.blocked.append((req.method, req.url))
            if req.method == "OPTIONS":
                return rt.fulfill(status=204, headers=CORS)
            return rt.fulfill(status=200, content_type="application/json", body='{"ok":true}', headers=CORS)
        if host in STAT_HOSTS or host.endswith("goatcounter.com"):
            run.stats.append(req.url)
            return rt.fulfill(status=200, content_type="application/javascript", body="", headers=CORS)
        key = req.url.split("#")[0]
        fx = run.fixtures.get(key)
        if fx is None:
            fx = run.fixtures.get(key.split("?")[0])
        if fx is not None:
            return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=fx)
        if host == P.TUTOR and run.tutor == "local":
            return _local_tutor(run, rt)
        if not (host == "podlevskikh.com" or host.endswith(".podlevskikh.com")):
            return rt.abort()   # шрифты/виджеты третьих лиц: на путь не влияют, а ждать их долго
        return rt.continue_()
    ctx.route("**/*", handler)


def _gap(site, page, view, problem):
    return {"site": site, "page": page, "view": view, "problem": problem}


def check_one(browser, run, site, url, view):
    """Один (страница, viewport). -> (entry, gaps, infra)."""
    vname = "%dx%d" % view
    gaps, infra = [], []
    entry = {"site": site, "page": url, "view": vname, "href": "", "arrived": "", "ok": False,
             "chosen_link_specificity": "", "prefilled_task": None}
    ctx = browser.new_context(viewport={"width": view[0], "height": view[1]}, user_agent=UA, is_mobile=True,
                              has_touch=True, device_scale_factor=2)
    try:
        install_routes(ctx, run)
        tutor_docs, errs, pages = [], [], []
        ctx.on("response", lambda r: tutor_docs.append(r) if (r.request.resource_type == "document" and
                                                               (urllib.parse.urlsplit(r.url).hostname or "") == P.TUTOR) else None)
        ctx.on("page", lambda p: pages.append(p))
        pg = ctx.new_page()
        try:
            resp = pg.goto(url, wait_until="load", timeout=35000)
        except Exception as e:   # noqa: BLE001
            infra.append(_gap(site, url, vname, "страница-источник не открылась: %s" % str(e).splitlines()[0][:160]))
            return entry, gaps, infra
        st = resp.status if resp else 0
        if st in (0, 429) or st >= 500:
            infra.append(_gap(site, url, vname, "страница-источник: HTTP %s" % st))
            return entry, gaps, infra
        if st != 200:
            gaps.append(_gap(site, url, vname, "страница-источник недоступна (HTTP %s)" % st))
            return entry, gaps, infra
        # кнопка: ждём, пока JS нарисует хоть одну ph-ссылку на tutor
        deadline, cands = time.monotonic() + run.render_wait, []
        while True:
            cands = pg.evaluate(CAND_JS)
            if any(has_ph(c["href"]) for c in cands) or time.monotonic() >= deadline:
                break
            pg.wait_for_timeout(400)
        ph = order_by_specificity([c for c in cands if has_ph(c["href"])])
        if not cands:
            gaps.append(_gap(site, url, vname, "на странице нет ни одной ссылки на tutor.podlevskikh.com"))
            return entry, gaps, infra
        if not ph:
            gaps.append(_gap(site, url, vname, "ссылки на tutor есть (%d), но без ph (source/exam/subject/task/utm_source): %s" % (
                len(cands), cands[0]["href"][:120])))
            return entry, gaps, infra
        target, why = None, []
        while True:   # лоадер/оверлей может сходить с экрана позже, чем появилась ссылка: ждём до дедлайна
            why = []
            for c in ph:
                r = pg.evaluate(TAP_JS, c["i"])
                if r.get("ok"):
                    target = (c, r)
                    break
                why.append(r.get("why", "исчезла из DOM"))
            if target or time.monotonic() >= deadline:
                break
            pg.wait_for_timeout(400)
            cands = pg.evaluate(CAND_JS)
            ph = order_by_specificity([c for c in cands if has_ph(c["href"])]) or ph
        if not target:
            gaps.append(_gap(site, url, vname, "кнопка репетитора не видна/не нажимается на мобильном: ph-ссылок %d, первая: %s (%s)" % (
                len(ph), why[0] if why else "?", ph[0]["href"][:100])))
            return entry, gaps, infra
        c, r = target
        entry["href"] = c["href"]
        entry["chosen_link_specificity"] = link_specificity(c["href"])
        before = len(pages)
        pg.touchscreen.tap(r["x"], r["y"])
        arrived = None
        for _ in range(80):   # до 8 с: либо новая вкладка (target=_blank), либо навигация в этой
            pg.wait_for_timeout(100)
            for p in pages[before:]:
                if (urllib.parse.urlsplit(p.url).hostname or "") == P.TUTOR:
                    arrived = p
            if arrived is None and (urllib.parse.urlsplit(pg.url).hostname or "") == P.TUTOR:
                arrived = pg
            if arrived:
                break
        if arrived is None:
            gaps.append(_gap(site, url, vname, "тап по кнопке не привёл на tutor (target=%r, остались на %s)" % (c["target"], pg.url[:100])))
            return entry, gaps, infra
        arrived.on("pageerror", lambda e: errs.append(str(e)))
        try:
            arrived.wait_for_load_state("load", timeout=20000)
        except Exception:   # noqa: BLE001
            pass
        try:   # скрипты предзаполнения срабатывают на load/таймерах: ждём появления формы, а не фиксированную паузу
            arrived.wait_for_function("() => { const f = document.querySelector('#task-intake, #zayavka-form'); return !f || !f.hidden; }", timeout=4000)
        except Exception:   # noqa: BLE001
            pass
        arrived.wait_for_timeout(400)
        entry["arrived"] = arrived.url
        # (а) ph доехал без изменений
        hq, aq = P.qs(c["href"]), P.qs(arrived.url)
        for k in PH_KEYS:
            if k in hq and aq.get(k) != hq[k]:
                gaps.append(_gap(site, url, vname, "ph потерян/изменён по пути: %s=%r -> %r (итоговый адрес %s)" % (k, hq[k], aq.get(k), arrived.url[:120])))
        # (б) 200, не 404
        status = tutor_docs[-1].status if tutor_docs else 0
        if status != 200:
            gaps.append(_gap(site, url, vname, "tutor ответил HTTP %s по %s" % (status, arrived.url[:120])))
        else:
            facts = arrived.evaluate(FORM_JS)
            tn = (facts.get("intake") or {}).get("taskNumber")
            entry["prefilled_task"] = tn if tn not in (None, "") else None
            # (в) предзаполнение
            gaps += [_gap(site, url, vname, "%s [tutor: %s]" % (p, urllib.parse.urlsplit(arrived.url).path)) for p in judge_prefill(c["href"], facts)]
            # (г) достижимость на мобильном
            vw = view[0]
            if facts["scrollWidth"] > vw + 1:
                gaps.append(_gap(site, url, vname, "страница tutor шире экрана: scrollWidth=%d > %d" % (facts["scrollWidth"], vw)))
            for label, form_key, btn in (("отправка по почте #task-mail", "intake", "#task-mail"), ("кнопка #zv-send", "zayavka", "#zv-send")):
                if not (facts.get(form_key) or {}).get("visible"):
                    continue
                m = arrived.evaluate(REACH_JS, btn)
                if m.get("missing"):
                    gaps.append(_gap(site, url, vname, "в форме нет контрола %s" % btn))
                elif m["w"] < 2 or m["h"] < 2 or m["left"] < -1 or m["right"] > vw + 1:
                    gaps.append(_gap(site, url, vname, "%s вне экрана/нулевая: x=%d..%d при ширине %d" % (label, m["left"], m["right"], vw)))
                elif m["covered"]:
                    gaps.append(_gap(site, url, vname, "%s перекрыта элементом %s" % (label, m["cover"])))
                elif m["formRight"] > vw + 1 or m["formLeft"] < -1:
                    gaps.append(_gap(site, url, vname, "форма с %s выходит за экран: %d..%d при ширине %d" % (label, m["formLeft"], m["formRight"], vw)))
        if errs:
            gaps.append(_gap(site, url, vname, "JS-ошибка на tutor: %s" % errs[0][:140]))
        entry["ok"] = not gaps
        return entry, gaps, infra
    finally:
        ctx.close()


def gather_pages(sites, per_site):
    out = []
    for s in sites:
        st, _, xml = P.fetch(P.SITEMAPS[s])
        if st != 200:
            raise Infra("sitemap %s недоступен (HTTP %s)" % (s, st))
        pages = pick_pages(s, P.parse_sitemap(xml), per_site)
        if not pages:
            raise Infra("в sitemap %s не нашлось ни одной страницы-представителя" % s)
        out += [(s, u) for u in pages]
    return out


def run_gate(pages, views, tutor="local", fixtures=None, tutor_fixtures=None, render_wait=10.0, root=ROOT):
    """pages: [(site, url)], views: [(w, h)]. -> dict {verdict, checked, gaps, infra, blocked_out, stats_swallowed}."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        raise Infra("playwright не установлен: %s" % e)
    run = Run(tutor, fixtures, tutor_fixtures, render_wait, root)
    checked, gaps, infra = [], [], []
    try:
        pw = sync_playwright().start()
        browser = pw.chromium.launch()
    except Exception as e:   # noqa: BLE001
        raise Infra("не запустился Chromium: %s" % str(e).splitlines()[0][:200])
    try:
        for site, url in pages:
            for view in views:
                e, g, i = check_one(browser, run, site, url, view)
                if e["href"] or e["arrived"] or g:
                    checked.append(e)
                gaps += g
                infra += i
    finally:
        browser.close()
        pw.stop()
    verdict = "FAIL" if gaps else ("INFRA" if infra else "PASS")
    return {"verdict": verdict, "checked": checked, "gaps": gaps, "infra": infra,
            "blocked_out": ["%s %s" % b for b in run.blocked], "stats_swallowed": len(run.stats)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="печатать JSON")
    ap.add_argument("--sites", default=",".join(SITES))
    ap.add_argument("--views", default=",".join(VIEWS))
    ap.add_argument("--tutor", choices=("local", "live"), default="local")
    ap.add_argument("--pages-per-site", type=int, default=3)
    ap.add_argument("--pages", default="", help="URL,URL: вместо выбора из sitemap")
    ap.add_argument("--render-wait", type=float, default=10.0, help="сколько секунд ждать, пока JS нарисует кнопку")
    a = ap.parse_args(argv)
    try:
        views = [parse_view(v) for v in a.views.split(",") if v.strip()]
        if a.pages:
            pages = [(site_of(u), u) for u in a.pages.split(",") if u.strip()]
        else:
            sites = [s.strip() for s in a.sites.split(",") if s.strip()]
            bad = [s for s in sites if s not in SITES]
            if bad:
                ap.error("неизвестные сайты: %s (допустимо %s)" % (bad, SITES))
            pages = gather_pages(sites, a.pages_per_site)
        res = run_gate(pages, views, a.tutor, render_wait=a.render_wait)
    except Infra as e:
        res = {"verdict": "INFRA", "checked": [], "gaps": [], "infra": [{"problem": str(e)}], "blocked_out": [], "stats_swallowed": 0}
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("verdict=%s проверено=%d разрывов=%d инфра=%d (внешних не-GET перехвачено %d, счётчиков проглочено %d)" % (
            res["verdict"], len(res["checked"]), len(res["gaps"]), len(res["infra"]), len(res["blocked_out"]), res["stats_swallowed"]))
        for g in res["gaps"]:
            print("%s · %s · %s · %s" % (g["site"], g["page"], g["view"], g["problem"]))
        for g in res["infra"]:
            print("INFRA: %s" % (g if "problem" not in g or "site" not in g else "%s · %s · %s · %s" % (g["site"], g["page"], g["view"], g["problem"])))
    return {"PASS": 0, "FAIL": 1, "INFRA": 2}[res["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
