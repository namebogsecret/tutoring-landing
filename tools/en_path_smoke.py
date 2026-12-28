#!/usr/bin/env python3
"""Смоук английского пути на проде: python3 tools/en_path_smoke.py [BASE_URL]
Только GET, заявок не шлёт. Ждать пересборки Pages (pages/builds/latest = built <HEAD gh-pages>), потом запускать.
Код выхода: 0 — всё на месте, 1 — страница не та или не открылась."""
import sys
import urllib.error
import urllib.request

B = (sys.argv[1] if len(sys.argv) > 1 else "https://tutor.podlevskikh.com").rstrip("/")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CHECKS = (   # адрес, что обязано быть, чего быть не должно
    ("/a-level-physics-tutor/", ('id="zq-form"', 'data-page="a-level-physics-tutor"'), ("Tutor's page (RU)",)),
    ("/", ('id="zq-form"', 'href="/a-level-physics-tutor/"'), ("hero-ru-entry", "На русском</div>")),
    ("/assets/zayavka.js", ('"a-level-physics-tutor"',), ()),
)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-GB,en;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except OSError as e:
        return 0, str(e)


bad = 0
for path, need, ban in CHECKS:
    code, body = get(B + path)
    why = [] if code == 200 else ["код %s" % code]
    if code == 200:
        why = ["нет %s" % x for x in need if x not in body] + ["лишнее %s" % x for x in ban if x in body]
    bad += bool(why)
    print("FAIL" if why else "OK  ", path, "; ".join(why))
sys.exit(1 if bad else 0)
