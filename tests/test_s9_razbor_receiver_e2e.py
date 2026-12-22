# -*- coding: utf-8 -*-
"""S9 22.12: /razbor/ в браузере 360x800 (тесты по КОНТРАКТУ, до реализации). Допущения о разметке (implementer обязан соблюсти):
  #razbor-card   - карточка по метке (отсутствует или НЕ видна без метки/при мусоре); внутри:
  #razbor-title  - текст «Репетитор по <ЕГЭ|ОГЭ> <предмет>» (+ «задание N» только при валидном task 1..40; для базы ЕГЭ математики есть «баз»);
  #razbor-landing - <a href="/<посадочная>/..."> (pathname = посадочная), клик -> событие cta-razbor-<exam-key> (hit path .../cta-razbor-<key>);
  #razbor-choice - нейтральный выбор экзамена (виден без метки/при мусоре, ссылки на посадочные);
  #zayavka / #zv-exam / #zv-email / #zv-consent / #zv-send - форма zayavka.js; предвыбор в #zv-exam = ключ из EXAMS;
  метка хранится в localStorage "tpPathSrc" = "<src>|<ms>|<exam-key>|<task>|<from>" (формат ai-task-paste.js, TTL 30 мин, src из physics|exam|calc|python).
Наружу ничего не уходит: POST /lead перехвачен. Chromium обязателен (venv ~/.venv/playwright)."""
import functools
import http.server
import json
import os
import re
import socketserver
import sys
import threading
import time
import urllib.parse

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import task_intake_smoke as S  # noqa: E402

FROM = {"physics": "physics.podlevskikh.com", "exam": "exam.podlevskikh.com",
        "calc": "calc.podlevskikh.com", "python": "python.podlevskikh.com"}
SOURCES = list(FROM)
# key: (query exam/subject/level, landing, kind, subject stem, payload exam, payload subject)
EX = {
    "ege-physics": ("exam=ege&subject=physics", "/ege-physics/", "егэ", "физик", "ege", "physics"),
    "ege-math": ("exam=ege&subject=math", "/ege-math/", "егэ", "математик", "ege", "math"),
    "ege-math-base": ("exam=ege&subject=math&level=base", "/ege-math-baza/", "егэ", "математик", "ege", "math-base"),
    "ege-informatics": ("exam=ege&subject=informatics", "/ege-informatics/", "егэ", "информатик", "ege", "informatics"),
    "ege-russian": ("exam=ege&subject=russian", "/ege-russian/", "егэ", "русск", "ege", "russian"),
    "oge-physics": ("exam=oge&subject=physics", "/oge-physics/", "огэ", "физик", "oge", "physics"),
    "oge-math": ("exam=oge&subject=math", "/oge-math/", "огэ", "математик", "oge", "math"),
    "oge-informatics": ("exam=oge&subject=informatics", "/oge-informatics/", "огэ", "информатик", "oge", "informatics"),
}
KEYS = list(EX)
TASK = {k: 3 + 2 * i for i, k in enumerate(KEYS)}   # 3,5,...,17
LEAD = "https://exam.podlevskikh.com/lead"


@pytest.fixture(scope="module")
def env():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    handler.log_message = lambda *a, **k: None
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    base = "http://127.0.0.1:%d" % httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    for p in S.STATIC:
        S._cache["https://stats.podlevskikh.com" + p] = b""
    pw = S.sync_playwright().start()
    browser = pw.chromium.launch()
    try:
        yield {"base": base, "browser": browser}
    finally:
        browser.close()
        pw.stop()
        httpd.shutdown()
        httpd.server_close()


class Sess:
    """Один контекст (общее localStorage между страницами), перехват заявки, ошибки JS."""
    def __init__(self, env):
        self.base = env["base"]
        self.hits, self.leads, self.errs = [], [], []
        self.ctx = S.context(env["browser"], self.base, self.hits)
        self.ctx.route(LEAD, self._lead)
        self.pg = self.ctx.new_page()
        self.pg.on("pageerror", lambda e: self.errs.append("pageerror: %s" % e))
        self.pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
                   and "net::" not in m.text and self.errs.append("console: %s" % m.text))

    def _lead(self, rt):
        if rt.request.method == "OPTIONS":
            return rt.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "content-type",
                                                   "Access-Control-Allow-Methods": "POST"})
        self.leads.append(json.loads(rt.request.post_data or "{}"))
        return rt.fulfill(status=200, body='{"ok":true}', content_type="application/json", headers={"Access-Control-Allow-Origin": "*"})

    def go(self, path):
        self.pg.goto(self.base + path)
        S.settle(self.pg)
        return self.pg

    def submit(self):
        pg = self.pg
        n = len(self.leads)
        pg.locator("#zayavka").scroll_into_view_if_needed()
        pg.fill("#zv-email", "test@example.com")
        pg.check("#zv-consent")
        pg.click("#zv-send")
        for _ in range(40):
            if len(self.leads) > n:
                break
            pg.wait_for_timeout(100)
        assert len(self.leads) == n + 1, "заявка не ушла (перехват пуст)"
        return self.leads[-1]

    def close(self):
        self.ctx.close()


@pytest.fixture
def sess(env):
    made = []

    def make():
        s = Sess(env)
        made.append(s)
        return s
    yield make
    for s in made:
        s.close()


def card_visible(pg):
    return pg.locator("#razbor-card").count() > 0 and pg.locator("#razbor-card").first.is_visible()


def url_for(key, source, task=True, exam_fmt="std"):
    q = EX[key][0]
    if exam_fmt == "inf" and key == "ege-informatics":
        q = "exam=inf"
    parts = [q, "source=" + source]
    if task:
        parts.append("task=%d" % TASK[key])
    return "/razbor/?" + "&".join(parts)


def assert_clean(s, where=""):
    assert s.errs == [], (where, s.errs)


# (1) все экзамены x с task/без x источники --------------------------------------------------------------------------
CASES = [(k, t, SOURCES[(i + int(t)) % 4]) for i, k in enumerate(KEYS) for t in (True, False)]


@pytest.mark.parametrize("key,with_task,source", CASES)
def test_card_preselect_payload(sess, key, with_task, source):
    s = sess()
    pg = s.go(url_for(key, source, with_task))
    q, landing, kind, stem, pex, psub = EX[key]
    assert card_visible(pg)
    title = pg.inner_text("#razbor-title").lower()
    assert "репетитор по" in title and kind in title and stem in title, title
    if key == "ege-math-base":
        assert "баз" in title
    if key == "ege-math":
        assert "баз" not in title
    if with_task:
        assert re.search(r"задани\w* %d\b" % TASK[key], title), title
    else:
        assert "задани" not in title
    assert urllib.parse.urlsplit(pg.get_attribute("#razbor-landing", "href")).path == landing
    assert pg.input_value("#zv-exam") == key
    assert_clean(s, key)
    body = s.submit()
    assert (body["exam"], body["subject"]) == (pex, psub)
    assert body["utm_source"] == FROM[source]
    ss = body["source_site"]
    assert re.fullmatch(r"tutor/[a-z0-9-]+(/t\d+)?", ss) and len(ss) <= 64, ss
    if with_task:
        assert ss.endswith("/t%d" % TASK[key]), ss
    else:
        assert not re.search(r"/t\d+$", ss), ss
    assert_clean(s, key)


@pytest.mark.parametrize("source", SOURCES)
def test_each_source_marks_payload(sess, source):
    s = sess()
    s.go(url_for("oge-math", source))
    body = s.submit()
    assert body["utm_source"] == FROM[source] and body["source_site"].endswith("/t%d" % TASK["oge-math"])


def test_python_branch_exam_inf(sess):
    s = sess()
    pg = s.go(url_for("ege-informatics", "python", True, "inf"))
    assert card_visible(pg) and "информатик" in pg.inner_text("#razbor-title").lower()
    assert pg.input_value("#zv-exam") == "ege-informatics"
    body = s.submit()
    assert (body["exam"], body["subject"]) == ("ege", "informatics") and body["utm_source"] == FROM["python"]
    assert_clean(s)


def test_explicit_utm_kept(sess):
    s = sess()
    s.go(url_for("ege-physics", "physics") + "&utm_source=physics.podlevskikh.com&utm_medium=netband&utm_campaign=c1")
    body = s.submit()
    assert (body["utm_source"], body["utm_medium"], body["utm_campaign"]) == ("physics.podlevskikh.com", "netband", "c1")


@pytest.mark.parametrize("key", KEYS)
def test_card_click_event_and_landing(sess, key):
    s = sess()
    pg = s.go(url_for(key, "exam"))
    pg.locator("#razbor-landing").scroll_into_view_if_needed()
    with pg.expect_navigation():
        pg.click("#razbor-landing")
    S.settle(pg)
    assert urllib.parse.urlsplit(pg.url).path == EX[key][1]
    ev = [h for h in s.hits if "/cta-razbor-" in h]
    assert len(ev) == 1 and ev[0].endswith("/cta-razbor-" + key), s.hits
    assert_clean(s, key)


# (2) без метки и мусор ---------------------------------------------------------------------------------------------
def neutral_ok(s, path):
    pg = s.go(path)
    assert not card_visible(pg), path
    assert pg.locator("#razbor-choice").first.is_visible(), path
    assert pg.locator("#razbor-choice a[href^='/']").count() >= 6, path
    assert pg.evaluate("window.__xss === undefined"), path
    assert pg.evaluate("document.querySelectorAll('[onerror],[onload],img[src=x],svg[onload]').length") == 0, path
    assert pg.evaluate("document.documentElement.scrollWidth") <= 360, path
    assert_clean(s, path)
    body = s.submit()
    assert "utm_source" not in body and "utm_medium" not in body, (path, body)
    assert not re.search(r"/t\d+$", body["source_site"]) and len(body["source_site"]) <= 64, body
    assert len(json.dumps(body)) < 600 and "<" not in json.dumps(body), body


XSS = urllib.parse.quote("<img src=x onerror=window.__xss=1>")
XSS2 = urllib.parse.quote('"><script>window.__xss=1</script>')
XSS3 = urllib.parse.quote("<svg onload=window.__xss=1>")
GARBAGE = [
    "/razbor/",
    "/razbor/?",
    "/razbor/?exam=zzz&subject=qqq&task=abc",
    "/razbor/?exam=ege&subject=nope",
    "/razbor/?exam=ege",
    "/razbor/?subject=physics&task=7",
    "/razbor/?task=abc&exam=&subject=",
    "/razbor/?exam=" + "a" * 50000 + "&subject=" + "b" * 5000 + "&task=" + "9" * 3000,
    "/razbor/?source=" + "x" * 10000 + "&utm_source=" + "y" * 10000,
    "/razbor/?exam=" + XSS + "&subject=" + XSS2 + "&source=" + XSS3 + "&task=" + XSS,
    "/razbor/?utm_source=" + XSS + "&utm_campaign=" + XSS2 + "&utm_medium=" + XSS3,
    "/razbor/?exam=%ZZ&subject=%E0%A4%A&task=%00",
    "/razbor/?exam=ege&exam=oge&subject=physics&subject=" + XSS,
    "/razbor/?__proto__=1&constructor=2&exam=constructor&subject=hasOwnProperty",
]


@pytest.mark.parametrize("path", GARBAGE, ids=[str(i) for i in range(len(GARBAGE))])
def test_garbage_is_neutral_and_direct(sess, path):
    neutral_ok(sess(), path)


@pytest.mark.parametrize("bad", ["abc", "0", "-5", "100", "1e2", "<b>1</b>", "1.5", "%00"])
def test_bad_task_with_valid_exam_has_no_task(sess, bad):
    s = sess()
    pg = s.go("/razbor/?exam=ege&subject=physics&source=physics&task=" + urllib.parse.quote(bad, safe="%"))
    assert card_visible(pg)
    assert "задани" not in pg.inner_text("#razbor-title").lower()
    body = s.submit()
    assert not re.search(r"/t\d+$", body["source_site"]), body
    assert_clean(s, bad)


def test_text_of_params_not_in_dom(sess):
    s = sess()
    pg = s.go("/razbor/?exam=ege&subject=physics&task=7&source=physics&utm_campaign=" + XSS + "&utm_content=" + XSS2)
    assert pg.evaluate("window.__xss === undefined")
    assert pg.evaluate("document.querySelectorAll('[onerror],img[src=x]').length") == 0
    assert "onerror=window.__xss" not in pg.evaluate("document.body.innerHTML")   # голое "onerror" есть в общем скрипте записи сессий (s.onerror=...)
    assert_clean(s)


# (3) сохранение метки ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("key", KEYS)
def test_mark_survives_navigation_to_landing_without_query(sess, key):
    s = sess()
    source = SOURCES[KEYS.index(key) % 4]
    s.go(url_for(key, source))
    m = s.pg.evaluate("localStorage.getItem('tpPathSrc')").split("|")
    assert m[0] == source and m[2] == key and m[3] == str(TASK[key]), m
    assert 0 <= time.time() * 1000 - int(m[1]) < 60000
    other = "/ege-math/" if key != "ege-math" else "/oge-physics/"
    s.go(other)
    body = s.submit()
    assert body["utm_source"] == FROM[source], body
    assert body["source_site"].endswith("/t%d" % TASK[key]), body
    assert_clean(s, key)


def test_mark_survives_refresh_without_query(sess):
    s = sess()
    s.go(url_for("oge-informatics", "calc"))
    s.go("/razbor/")
    assert s.pg.input_value("#zv-exam") == "oge-informatics"
    body = s.submit()
    assert (body["exam"], body["subject"]) == ("oge", "informatics")
    assert body["utm_source"] == FROM["calc"] and body["source_site"].endswith("/t%d" % TASK["oge-informatics"]), body
    assert_clean(s)


def test_new_query_overrides_old_mark(sess):
    s = sess()
    s.go(url_for("ege-physics", "physics"))
    s.go(url_for("oge-math", "exam"))
    s.go("/ege-russian/")
    body = s.submit()
    assert body["utm_source"] == FROM["exam"] and body["source_site"].endswith("/t%d" % TASK["oge-math"]), body


def test_stale_mark_not_applied(sess):
    s = sess()
    s.go("/razbor/")
    old = int(time.time() * 1000) - 31 * 60 * 1000
    s.pg.evaluate("v => localStorage.setItem('tpPathSrc', v)", "physics|%d|ege-physics|24|physics" % old)
    s.go("/razbor/")
    assert not card_visible(s.pg)
    body = s.submit()
    assert "utm_source" not in body and not re.search(r"/t\d+$", body["source_site"]), body


def test_garbage_does_not_store_mark(sess):
    s = sess()
    s.go("/razbor/?exam=zzz&task=abc&source=" + XSS3)
    assert s.pg.evaluate("localStorage.getItem('tpPathSrc')") in (None, "")
    s.go("/ege-math/")
    body = s.submit()
    assert "utm_source" not in body, body


def test_garbage_does_not_overwrite_good_mark(sess):
    s = sess()
    s.go(url_for("ege-physics", "physics"))
    before = s.pg.evaluate("localStorage.getItem('tpPathSrc')")
    s.go("/razbor/?exam=zzz&task=abc")
    after = s.pg.evaluate("localStorage.getItem('tpPathSrc')")
    assert after == before or (after or "").split("|")[0] == "physics"
    assert_clean(s)


# (4) смоук 360x800 ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", ["/razbor/", url_for("ege-russian", "python"), url_for("ege-math-base", "calc", False)])
def test_smoke_mobile(sess, path):
    s = sess()
    pg = s.go(path)
    assert pg.viewport_size == {"width": 360, "height": 800}
    assert pg.evaluate("document.documentElement.scrollWidth") <= 360
    pg.locator("#zayavka").scroll_into_view_if_needed()
    assert pg.locator("#zayavka-form").is_visible() and pg.locator("#zv-send").is_visible()
    assert pg.locator("#razbor-card").is_visible() == ("?" in path)
    assert_clean(s, path)
