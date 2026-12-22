#!/usr/bin/env python3
"""Герметичная сеть для браузерных тестов (pytest ставит её в КАЖДЫЙ контекст Playwright через tests/conftest.py).

Зачем: e2e-тесты грузили шрифты Google и статику stats.podlevskikh.com из интернета на каждой странице.
Под нагрузкой сервера это давало случайные Page.goto/click Timeout 30000 и «плавающую» ширину вёрстки
(804.8 > 800, когда шрифт не успел), а полный dev-gate tutor шёл 30-48 минут — ни одна задача не доезжала до main.

Правила:
  * свои хосты (127.0.0.1/localhost) — как есть (route.fallback);
  * статика (шрифты Google, count.js и виджеты stats.*) — из дискового кэша; в сеть максимум один раз на URL
    за жизнь кэша, при неудаче — пустой ответ (резервный шрифт), URL пишется в MISSES;
  * хиты статистики и любые другие внешние запросы в сеть НЕ уходят: переход на чужой сайт — HTML-заглушка,
    прочее — пустой 204 с CORS;
  * обработчик ставится первым, поэтому собственные route() тестов главнее; тест, которому нужна сеть,
    отдаёт запрос сюда через route.fallback(), а не route.continue_().
Переменные: TUTOR_E2E_LIVE_NET=1 — не ставить перехват вовсе; TUTOR_E2E_OFFLINE=1 — в сеть не ходить даже за кэшем;
TUTOR_E2E_NET_CACHE — каталог кэша (по умолчанию ~/.cache/tutor-e2e-net).
"""
import hashlib
import json
import os
import urllib.parse
import urllib.request

ACTIVE = False
MISSES = []
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "[::1]"}
ASSET_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}
STATS_HOST = "stats.podlevskikh.com"
STATS_STATIC = ("/count.js", "/fb/static/feedback-widget.js", "/a/static/network-footer.js")
UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/126.0.0.0 Mobile Safari/537.36")
STUB_HTML = "<!doctype html><meta charset=utf-8><title>внешняя страница (заглушка теста)</title>"
CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS"}
_GUESS = {".css": "text/css", ".js": "application/javascript", ".woff2": "font/woff2", ".woff": "font/woff",
          ".ttf": "font/ttf"}


def cache_dir():
    return os.environ.get("TUTOR_E2E_NET_CACHE") or os.path.expanduser("~/.cache/tutor-e2e-net")


def _paths(url):
    k = hashlib.sha256(url.encode("utf-8")).hexdigest()
    d = cache_dir()
    return os.path.join(d, k + ".body"), os.path.join(d, k + ".json")


def is_cacheable(url):
    u = urllib.parse.urlsplit(url)
    return u.hostname in ASSET_HOSTS or (u.hostname == STATS_HOST and u.path in STATS_STATIC)


def guess_type(url):
    path = urllib.parse.urlsplit(url).path
    if urllib.parse.urlsplit(url).hostname == "fonts.googleapis.com":
        return "text/css"
    return _GUESS.get(os.path.splitext(path)[1], "application/octet-stream")


def cached(url, timeout=10):
    """(body: bytes, content_type) из кэша; нет в кэше — одна попытка скачать и сохранить; неудача — None."""
    body_p, meta_p = _paths(url)
    try:
        with open(body_p, "rb") as f:
            body = f.read()
        with open(meta_p, encoding="utf-8") as f:
            return body, json.load(f).get("content_type") or guess_type(url)
    except (OSError, ValueError):
        pass
    if os.environ.get("TUTOR_E2E_OFFLINE") == "1":
        return None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            body = r.read()
            ctype = (r.headers.get("Content-Type") or guess_type(url)).split(";")[0].strip()
    except Exception:
        return None
    os.makedirs(cache_dir(), exist_ok=True)
    for p, data in ((body_p, body), (meta_p, json.dumps({"url": url, "content_type": ctype}).encode("utf-8"))):
        tmp = "%s.%d.tmp" % (p, os.getpid())
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, p)
    return body, ctype


def handler(route):
    req = route.request
    u = urllib.parse.urlsplit(req.url)
    if u.scheme not in ("http", "https") or u.hostname in LOCAL_HOSTS:
        return route.fallback()
    if req.method == "GET" and is_cacheable(req.url):
        got = cached(req.url)
        if got is not None:
            return route.fulfill(status=200, body=got[0], content_type=got[1], headers=dict(CORS, **{"X-Hermetic": "cache"}))
        MISSES.append(req.url)
        return route.fulfill(status=200, body=b"", content_type=guess_type(req.url), headers=dict(CORS, **{"X-Hermetic": "miss"}))
    if req.is_navigation_request():
        return route.fulfill(status=200, body=STUB_HTML, content_type="text/html; charset=utf-8", headers={"X-Hermetic": "stub"})
    return route.fulfill(status=204, body=b"", headers=dict(CORS, **{"X-Hermetic": "blocked"}))


def install():
    """Перехват во всех контекстах/страницах Playwright этого процесса. Повторный вызов безопасен."""
    global ACTIVE
    if ACTIVE or os.environ.get("TUTOR_E2E_LIVE_NET") == "1":
        return ACTIVE
    from playwright.sync_api._generated import Browser

    orig_ctx, orig_page = Browser.new_context, Browser.new_page

    def new_context(self, *a, **k):
        ctx = orig_ctx(self, *a, **k)
        ctx.route("**/*", handler)
        return ctx

    def new_page(self, *a, **k):
        pg = orig_page(self, *a, **k)
        pg.context.route("**/*", handler)
        return pg

    Browser.new_context, Browser.new_page = new_context, new_page
    ACTIVE = True
    return ACTIVE
