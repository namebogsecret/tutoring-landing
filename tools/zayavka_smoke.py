#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Смоук #zayavka на 360x800: ~/.venv/playwright/bin/python tools/zayavka_smoke.py
Локальный http.server из корня репо; exam.podlevskikh.com/lead и stats.* перехватываются, наружу запросов нет."""
import functools
import http.server
import json
import os
import threading
import urllib.parse

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math"]
META = {"ege-physics": ("ege", "physics"), "ege-math": ("ege", "math"), "ege-informatics": ("ege", "informatics"),
        "oge-physics": ("oge", "physics"), "oge-math": ("oge", "math")}
fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print("FAIL", what)


class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Q, directory=ROOT))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_port
    with sync_playwright() as pw:
        br = pw.chromium.launch()

        def newpage(status, leads, hits):
            ctx = br.new_context(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
            pg = ctx.new_page()

            def route(rt):
                u = urllib.parse.urlsplit(rt.request.url)
                if u.hostname == "exam.podlevskikh.com" and u.path == "/lead":
                    if rt.request.method == "POST":
                        leads.append(json.loads(rt.request.post_data))
                        return rt.fulfill(status=status, content_type="application/json",
                                          headers={"Access-Control-Allow-Origin": "*"}, body='{"ok":true}')
                    return rt.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*",
                                                           "Access-Control-Allow-Headers": "content-type",
                                                           "Access-Control-Allow-Methods": "POST"})
                if u.hostname == "stats.podlevskikh.com":
                    p = urllib.parse.parse_qs(u.query).get("p")
                    hits.append(p[0] if p else u.path)
                    return rt.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*"})
                if u.hostname == "127.0.0.1":
                    return rt.continue_()
                return rt.abort()
            ctx.route("**/*", route)
            return ctx, pg

        for slug in PAGES:
            leads, hits = [], []
            ctx, pg = newpage(200, leads, hits)
            pg.goto("%s/%s/" % (base, slug), wait_until="load")
            check(pg.evaluate("document.documentElement.scrollWidth") == 360, slug + " scrollWidth")
            r = pg.evaluate("(()=>{const r=document.getElementById('zq-send').getBoundingClientRect();return [r.top,r.bottom,r.height]})()")
            check(r[0] >= 0 and r[1] <= 800 and r[2] >= 44, "%s quick send button in first screen %s" % (slug, r))
            check(pg.input_value("#zv-exam") == slug, slug + " preselect")
            pg.click("#zayavka-open")
            pg.fill("#zv-email", "smoke@example.com")
            pg.select_option("#zv-role", "родитель")
            pg.check("#zv-consent")
            pg.click("#zv-send")
            pg.wait_for_selector("#zv-done:not([hidden])", timeout=5000)
            check(len(leads) == 1, slug + " lead sent once")
            if leads:
                b, (ex, sub) = leads[0], META[slug]
                check(b.get("source_site") == "tutor/" + slug and b.get("exam") == ex and b.get("subject") == sub
                      and b.get("role") == "родитель" and b.get("consent") is True, "%s body %s" % (slug, b))
            check(not pg.is_visible("#zayavka-form"), slug + " form hidden after success")
            pg.wait_for_timeout(300)
            check(any(h.endswith("/cta-zayavka-send-" + slug) for h in hits), "%s send event %s" % (slug, hits))
            check(any(h.endswith("/cta-zayavka-open-" + slug) for h in hits), "%s open event" % slug)
            ctx.close()

        # consent обязателен: без галочки запроса нет
        leads, hits = [], []
        ctx, pg = newpage(200, leads, hits)
        pg.goto(base + "/ege-math/", wait_until="load")
        pg.fill("#zv-email", "smoke@example.com")
        pg.click("#zv-send")
        check(not leads and pg.is_visible("#zv-msg"), "no consent -> no request")
        ctx.close()

        # ?exam=oge-math предвыбирает; мусорное значение игнорируется
        leads, hits = [], []
        ctx, pg = newpage(200, leads, hits)
        pg.goto(base + "/ege-physics/?exam=oge-math", wait_until="load")
        check(pg.input_value("#zv-exam") == "oge-math", "?exam=oge-math preselect")
        pg.goto(base + "/ege-physics/?exam=evil", wait_until="load")
        check(pg.input_value("#zv-exam") == "ege-physics", "?exam=evil ignored")
        ctx.close()

        # битый %-экзамен в URL не роняет скрипт: форма видна, экзамен страницы
        leads, hits = [], []
        ctx, pg = newpage(200, leads, hits)
        pg.goto(base + "/ege-physics/?exam=%E0%A4%A#zayavka", wait_until="load")
        check(pg.is_visible("#zayavka-form") and pg.input_value("#zv-exam") == "ege-physics", "bad %-escape in ?exam")
        ctx.close()

        # невалидные utm (управляющие символы, обрезанный суррогат, битый %) не уходят; заявка уходит
        leads, hits = [], []
        ctx, pg = newpage(200, leads, hits)
        emoji = urllib.parse.quote("a" * 63 + "\U0001F600")
        pg.goto(base + "/ege-math/?utm_source=a%0Ab&utm_campaign=%00&utm_medium=" + emoji + "&utm_content=%E0%A4%A", wait_until="load")
        pg.fill("#zv-email", "smoke@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_selector("#zv-done:not([hidden])", timeout=5000)
        check(leads and not [k for k in leads[0] if k.startswith("utm_")], "bad utm dropped %s" % (leads,))
        ctx.close()

        # 500 -> ошибка + mailto + событие, кнопка снова активна
        leads, hits = [], []
        ctx, pg = newpage(500, leads, hits)
        pg.goto(base + "/oge-math/?utm_source=smoke", wait_until="load")
        pg.fill("#zv-email", "smoke@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        pg.wait_for_selector("#zv-msg:not([hidden]) a[href^='mailto:vladimir@podlevskikh.com']", timeout=5000)
        check(pg.is_visible("#zayavka-form") and not pg.is_disabled("#zv-send"), "form kept after error")
        check(leads and leads[0].get("utm_source") == "smoke", "utm passed")
        pg.wait_for_timeout(300)
        check(any(h.endswith("/cta-zayavka-error-oge-math") for h in hits), "error event %s" % hits)
        ctx.close()
        br.close()
    srv.shutdown()
    print("FAILED: %d" % len(fails))
    raise SystemExit(1 if fails else 0)


main()
