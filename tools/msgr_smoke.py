#!/usr/bin/env python3
"""Смоук мессенджеров у #zayavka на 360x800: ~/.venv/playwright/bin/python tools/msgr_smoke.py [BASE_URL]
stats/lead/t.me/wa.me перехвачены, наружу ничего не уходит. Код выхода 1 = обрыв.
Под нагрузкой сервера ждём дольше и повторяем только навигацию; сами проверки не повторяются и не смягчаются."""
import sys
import urllib.parse as U

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

B = (sys.argv[1] if len(sys.argv) > 1 else "https://tutor.podlevskikh.com").rstrip("/")
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Mobile Safari/537.36")
P = {"ege-physics": "ЕГЭ физика", "ege-math": "ЕГЭ математика (профиль)", "ege-informatics": "ЕГЭ информатика",
     "oge-physics": "ОГЭ физика", "oge-math": "ОГЭ математика", "oge-informatics": "ОГЭ информатика"}
# пустой ответ обязан соответствовать типу ресурса: тело «ok» на месте скрипта давало «ok is not defined»
STUB = {"script": "application/javascript", "stylesheet": "text/css", "document": "text/html"}
NAV_MS, TRIES = 90000, 3
# положение элементов и прокрутки не меняется 500 мс: плавная прокрутка к якорю и .reveal закончились
STILL = """() => { const k = JSON.stringify([scrollY, ...['#zv-tg','#zv-wa'].map(s => {
  const e = document.querySelector(s); return e && e.getBoundingClientRect().y; })]);
  const t = performance.now(); if (window.__k !== k) { window.__k = k; window.__t = t; return false; }
  return t - window.__t >= 500; }"""
bad = []


def ok(c, m):
    print("ok  " if c else "FAIL", m, flush=True)
    c or bad.append(m)


def text(g, s):
    return U.parse_qs(U.urlsplit(g.get_attribute(s, "href")).query).get("text", [""])[0]


def main(p):
    b = p.chromium.launch()
    c = b.new_context(viewport={"width": 360, "height": 800}, user_agent=UA, locale="ru-RU",
                      has_touch=True, is_mobile=True)
    c.set_default_timeout(NAV_MS)
    ev = []

    def h(r):
        u = r.request.url
        if u.startswith(B + "/"):
            return r.continue_()
        if "stats.podlevskikh.com/count?" in u:
            ev.append(U.parse_qs(U.urlsplit(u).query).get("p", [""])[0].split("/", 1)[-1])
        r.fulfill(status=200, body="", content_type=STUB.get(r.request.resource_type, "text/plain"))

    c.route("**/*", h)

    def go(path):
        for n in range(1, TRIES + 1):
            g = c.new_page()
            errs = []
            g.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            try:
                r = g.goto(B + path, timeout=NAV_MS, wait_until="load")
                break
            except PWTimeout:
                print("повтор навигации", n, path, flush=True)
                g.close()
                if n == TRIES:
                    raise
        g.wait_for_timeout(1500)
        g.wait_for_function(STILL, polling=100)
        ok(r.status == 200 and not errs, f"{path} {r.status} js:{errs}")
        return g

    def click(g, s):
        n = len(ev)

        def got():
            return [x for x in ev[n:] if x.startswith(("cta-", "out-"))]

        g.click(s)
        for _ in range(100):        # ждём первое событие до 10 с
            if got():
                break
            g.wait_for_timeout(100)
        g.wait_for_timeout(1000)    # и ещё секунду: дубль обязан проявиться
        return got()

    for k, label in P.items():
        g = go(f"/{k}/#zayavka")
        for s, ch in (("#zv-tg", "telegram"), ("#zv-wa", "whatsapp")):
            q = g.locator(s).bounding_box()
            ok(q["y"] >= 0 and q["y"] + q["height"] <= 800 and q["height"] >= 44,
               f"{k} {s} виден: {q['y']:.0f}+{q['height']:.0f}")
            ok(text(g, s) == f"Здравствуйте! {label}.", f"{k} {s} «{text(g, s)}»")
            e = click(g, s)
            ok(e == [f"cta-messenger-{ch}-zayavka-{k}"], f"{k} {s} событие {e}")
        ok(g.evaluate("document.documentElement.scrollWidth") <= 360, f"{k} без прокрутки вбок")
        g.close()
    g = go("/repetitor-po-ekzamenu/?exam=ege&subject=physics&source=physics&task=5")
    print("ph:", text(g, "#zv-tg"), click(g, "#zv-tg"))
    ok("ЕГЭ физика" in text(g, "#zv-tg"), "ph экзамен")
    g.close()
    g = go("/")
    ok(text(g, "#zq-tg") != "", "главная: " + text(g, "#zq-tg"))
    g.close()
    b.close()


with sync_playwright() as pw:
    main(pw)
print("ИТОГ:", "RED" if bad else "GREEN", bad)
sys.exit(bool(bad))
