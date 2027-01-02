#!/usr/bin/env python3
"""Смоук пути calc/physics -> tutor -> заявка (S17): ~/.venv/playwright/bin/python tools/source_form_smoke.py [BASE_URL]
360x800 и 1366x768; stats и POST /lead перехвачены, в живую базу ничего не уходит. Код выхода 1 = обрыв."""
import json
import re
import sys

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

B = (sys.argv[1] if len(sys.argv) > 1 else "https://tutor.podlevskikh.com").rstrip("/")
UA = "Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"
C = "utm_source=calc.podlevskikh.com&utm_medium=header&source=calc.podlevskikh.com"
F = "utm_source=physics.podlevskikh.com&utm_medium=header"
HOME = "/?subject=physics&exam=ege-oge&source=physics-home&" + F
SOURCES = (   # адрес, значение select, exam и subject в заявке
    (f"/ege-math/?{C}&exam=ege&subject=math", "ege-math", "ege", "math"),
    (f"/ege-physics/?{C}&exam=ege&subject=physics", "ege-physics", "ege", "physics"),
    (f"/ege-informatics/?{C}&exam=oge&subject=informatics", "oge-informatics", "oge", "informatics"),
    (f"/ege-physics/?{F}&utm_content=plan-podgotovki", "ege-physics", "ege", "physics"),
    (f"/oge-physics/?exam=oge&subject=physics&task=2&source=physics&{F}", "oge-physics", "oge", "physics"),
    (f"/physics-tutor-online/?{F}&utm_content=oge-physics", "oge-physics", "oge", "physics"),
    (HOME, "", None, "physics"),
    ("/oge-math/?exam=oge&subject=math&source=exam&utm_source=exam.podlevskikh.com", "oge-math", "oge", "math"),
    ("/ege-informatics/?exam=ege&subject=informatics&source=python&utm_source=python.podlevskikh.com",
     "ege-informatics", "ege", "informatics"),
    # автор-карточка network-footer.js: /physics-tutor-online/?from=<сайт>, экзамен неизвестен; главная для vuzy — русская
    *((f"/physics-tutor-online/?from={site}", "", None, None) for site in ("calc", "physics", "python", "my", "vuzy")),
    ("/repetitor-po-ekzamenu/", "", None, None),
    ("/?utm_source=vuzy&utm_medium=netband", "", None, None),
    # блок physics /en: экзамен и тема из utm_campaign; страницы без своего экзамена
    ("/en/physics-tutor-online/?utm_source=physics.podlevskikh.com&utm_medium=header&utm_campaign=physics-en-a-level-physics-"
     "projectile-motion&utm_content=en-physics", "alevel", "alevel", "physics"),
    ("/en/physics-tutor-online/?utm_source=physics.podlevskikh.com&utm_medium=prep-plan&utm_campaign=physics-freefall&utm_content="
     "en-physics", "", None, "physics"),
    ("/russian-tutor-abroad/", "", None, None),
    ("/exam-prep-online/", "", None, None),
)
STUB = {"script": "application/javascript", "stylesheet": "text/css", "document": "text/html"}
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*"}
bad = []


def ok(cond, m):
    print("ok  " if cond else "FAIL", m, flush=True)
    cond or bad.append(m)


def run(b, size, path, value, exam, subject):
    leads, errs = [], []
    c = b.new_context(viewport={"width": size[0], "height": size[1]}, user_agent=UA, locale="ru-RU")
    c.set_default_timeout(90000)

    def h(r):
        q = r.request
        if q.url.startswith(B + "/"):
            return r.continue_()
        if q.url.endswith("/lead"):
            if q.method == "POST":
                leads.append(json.loads(q.post_data))
            return r.fulfill(status=200, body='{"ok":true}', content_type="application/json", headers=CORS)
        r.fulfill(status=200, body="", content_type=STUB.get(q.resource_type, "text/plain"))

    c.route(re.compile("."), h)
    for n in (1, 2, 3):
        pg = c.new_page()
        errs.clear()
        pg.on("pageerror", lambda e: errs.append(str(e)))
        try:
            pg.goto(B + path, wait_until="load")
            break
        except PWTimeout:
            pg.close()
            if n == 3:
                raise
    p, contact = ("zv", "#zv-email") if path.startswith(("/physics-tutor-online/", "/repetitor-po-ekzamenu/")) else ("zq", "#zq-contact")
    pg.wait_for_selector(f"#{p}-send:enabled")
    pg.wait_for_timeout(1500)
    name = f"{size[0]} {path.split('?')[0]} [{value or 'экзамен обсудим'}]"
    ok(pg.input_value(f"#{p}-exam") == value, name + " экзамен подставлен")
    low = max(pg.evaluate("s => document.querySelector(s).getBoundingClientRect().bottom + scrollY", s)
              for s in (f"#{p}-exam", contact, f"#{p}-send", f"#{p}-next"))
    ok(low <= size[1], f"{name} форма и «Что дальше» в первом экране: {low:.0f}")
    pg.fill(contact, "@smoke_test")
    pg.check(f"#{p}-consent")
    pg.click(f"#{p}-send")
    pg.wait_for_selector(f"#{p}-done", state="visible")
    got = leads[0] if leads else {}
    ok(len(leads) == 1 and (got.get("exam"), got.get("subject"), got.get("contact")) == (exam, subject, "@smoke_test"),
       f"{name} заявка: {len(leads)} {got}")
    camp = re.search(r"utm_campaign=([^&]+)", path)
    if camp:
        ok((got.get("utm_source"), got.get("utm_campaign")) == ("physics.podlevskikh.com", camp[1]), f"{name} источник и кампания в заявке")
        ok(pg.inner_text("#zq-title") == ("Request: A-Level Physics, projectile motion" if value else "Request: physics, free fall"),
           f"{name} тема в заголовке")
    ok(not errs, f"{name} js: {errs}")
    c.close()


with sync_playwright() as pw:
    br = pw.chromium.launch()
    for vp in ((360, 800), (1366, 768)):
        for row in SOURCES:
            run(br, vp, *row)
    br.close()
print("ИТОГ:", "RED" if bad else "GREEN", bad)
sys.exit(bool(bad))
