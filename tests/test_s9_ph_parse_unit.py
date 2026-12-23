# -*- coding: utf-8 -*-
"""Юнит-тесты разбора ph-параметров ссылки (parsePh/normSource в assets/ai-task-paste.js) без браузера: node + один вызов на пачку кейсов.
Запуск:  python3 -m pytest -q tests/test_s9_ph_parse_unit.py
"""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = os.path.join(ROOT, "assets", "ai-task-paste.js")
MOD = os.path.join(ROOT, "assets", "ph-parse.js")
NODE = shutil.which("node")
DRIVER = ("const m=require(process.argv[1]);const cases=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "process.stdout.write(JSON.stringify(cases.map(c=>{try{return {ok:m.parsePh(c.q,c.p,c.t)}}catch(e){return {err:String(e)}}})));")
KEYS = ("exam", "subject", "task", "source")
# реальные метки из FROM (источник -> то, что приходит в utm_source/source)
SOURCES = ["physics", "exam", "calc", "python"]
BASE = {"exam": "ege", "subject": "physics", "task": "7"}
XSS = "<script>alert(1)</script>"
LONG = "a" * 10000

CASES = {}   # имя -> (query, pageExam, pageTask)


def case(name, q, p=None, t=None):
    CASES[name] = (q, p, t)


def qs(d):
    from urllib.parse import urlencode
    return "?" + urlencode(d, errors="surrogatepass")


for src in SOURCES:
    for key in ("source", "utm_source"):
        d = dict(BASE); d[key] = src
        case("full-%s-%s" % (key, src), qs(d))
    d = dict(BASE, source=src + "-home"); case("full-label-%s" % src, qs(d))
    d = dict(BASE, utm_source=src + ".podlevskikh.com"); case("full-host-%s" % src, qs(d))
for k in BASE:   # каждый ключ по отдельности пропал
    d = dict(BASE, source="physics"); d.pop(k); case("missing-" + k, qs(d))
d = dict(BASE); case("missing-source", qs(d))
case("missing-all-but-source", "?source=calc")
case("empty-string", "")
case("question-only", "?")
case("no-prefix", "exam=oge&subject=math&task=3&source=exam")
case("object", {"exam": "oge", "subject": "math", "task": 3, "source": "exam"})
case("object-null", {"exam": None, "task": None})
case("inf", "?exam=inf&task=12&utm_source=python")
for i, v in enumerate([XSS, "../../etc/passwd", " ege ", "e g e", "ege‮", "\ud800ege", "ege\udc00", "еge", "%", "%E0%A4%A", "%00", "\u0000", "e‎ge"]):
    for k in ("exam", "subject", "task", "source", "utm_source", "utm_content"):
        case("junk%d-%s" % (i, k), qs(dict(BASE, **{k: v})))
for i, v in enumerate(["\ud800ege", "ege\udc00", "\ud800", "x\u202ey", "a\u0000b", XSS]):   # сырые (не %-кодированные) значения через объект
    case("junko%d" % i, dict(BASE, source=v, utm_source=v))
case("junk-raw-pct", "?exam=%zz&subject=%&task=%E0%A4%A&source=%ff&utm_source=%")
for v in ["0", "-1", "41", "99", "1e3", "7abc", "007", "07", "1.5", " 7", "７", "+7", "4２", "1" * 10000]:
    case("task-%s" % v[:12], qs(dict(BASE, task=v, source="physics")))
    case("task-%s-pt" % v[:12], qs(dict(BASE, task=v, source="physics")), "ege-physics", "9")
case("page-task", "?source=physics", "ege-physics", "9")
case("page-task-junk", "?source=physics", "ege-physics", "99")
case("page-exam-bad", "?source=physics", "<x>", "9")
for k in ("exam", "subject", "task", "source", "utm_source", "utm_content", "utm_campaign"):
    case("long-" + k, qs(dict(BASE, **{k: LONG})))
case("long-all", qs({k: LONG for k in ("exam", "subject", "task", "source", "utm_source", "utm_content", "utm_campaign")}))
case("long-unicode", qs(dict(BASE, source="\U0001F600" * 10000, utm_source="д" * 10000)))
case("long-query", "?" + "x=1&" * 50000 + "exam=ege&task=5")
case("long-object", {"exam": LONG, "task": LONG, "source": LONG, "subject": LONG})
case("garbage-source-valid-utm", qs(dict(BASE, source=XSS, utm_source="physics")))
case("garbage-source-valid-utm-label", qs(dict(BASE, source="???", utm_source="calc-postuplenie")))
case("valid-source-wins", qs(dict(BASE, source="exam", utm_source="physics")))
case("garbage-both", qs(dict(BASE, source=XSS, utm_source="<b>")))
case("garbage-source-only", qs(dict(BASE, source=XSS)))
case("fallback-zadanie", "?utm_content=zadanie-12&source=physics")
case("fallback-oge-zadanie", "?utm_content=oge-zadanie-5&source=physics")
case("fallback-task-missing", qs({"exam": "ege", "subject": "physics", "source": "physics", "utm_content": "zadanie-9"}))
case("fallback-task-junk", qs({"exam": "ege", "subject": "physics", "task": "x", "utm_content": "zadanie-9"}))
case("fallback-bad-num", "?utm_content=zadanie-99")
case("fallback-bad-form", "?utm_content=zadanie-1x")
case("fallback-upper", "?utm_content=OGE-ZADANIE-4")
case("task-wins-over-fallback", "?task=3&utm_content=zadanie-9")
# приоритет экзамена: параметр exam > экзамен страницы > экзамен из utm_content
case("prio-page-over-utm", "?utm_content=oge-zadanie-5", "ege-physics")
case("prio-explicit-over-page", "?exam=oge", "ege-physics")
case("prio-explicit-both", "?exam=oge&subject=math", "ege-physics")
case("prio-utm-no-page", "?utm_content=oge-zadanie-5")
case("prio-page-oge-utm-ege", "?utm_content=zadanie-5", "oge-math")
# source=vk не метка сайта-источника, utm_source=exam — наша метка: берётся utm_source (текущее поведение)
case("vk-vs-exam", "?source=vk&utm_source=exam")
case("vk-alone", "?source=vk")
case("upper-subject", "?exam=EGE&subject=PHYSICS&task=7&source=physics")
case("from-source", "?source=physics&utm_campaign=camp&utm_content=cont")
case("from-campaign", "?source=%D0%B4%D0%B4&utm_campaign=camp-1&utm_content=cont")
case("from-content", "?utm_content=cont-2")
case("from-long", "?utm_campaign=" + "a" * 60)
case("from-toolong", "?utm_campaign=" + "a" * 61 + "&utm_content=ok")
case("from-bad", "?utm_campaign=A_B")
case("uexam-ok", "?exam=oge&subject=math&task=3")
case("uexam-half", "?exam=oge&task=3")
case("utask-page-only", "?exam=ege", "ege-physics", "9")
case("utask-fallback", "?utm_content=zadanie-12")
case("utask-link", "?task=7", "ege-physics", "9")
case("pg-bad", "?exam=ege", "nope", "9")
case("pg-proto", "?exam=ege", "constructor", "9")


@pytest.fixture(scope="module")
def R():
    if not NODE:
        pytest.skip("node не найден")
    names = list(CASES)
    payload = json.dumps([{"q": CASES[n][0], "p": CASES[n][1], "t": CASES[n][2]} for n in names])
    # суррогаты в json.dumps экранируются \udXXX: JSON.parse в node их принимает
    r = subprocess.run([NODE, "-e", DRIVER, JS], input=payload.encode("ascii"), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    out = json.loads(r.stdout.decode("utf-8"))
    return dict(zip(names, out))


def ok(R, name):
    r = R[name]
    assert "ok" in r, "%s: исключение %s" % (name, r.get("err"))
    return r["ok"]


def test_loads_without_dom_and_exports():
    if not NODE:
        pytest.skip("node не найден")
    r = subprocess.run([NODE, "-e", "const m=require(process.argv[1]);console.log(typeof m.parsePh,typeof m.normSource,typeof globalThis.parsePh)", JS],
                       capture_output=True, timeout=30)
    assert r.stdout.decode().split() == ["function", "function", "undefined"], r.stderr.decode()


@pytest.mark.parametrize("src", SOURCES)
@pytest.mark.parametrize("key", ["source", "utm_source"])
def test_all_keys_present(R, src, key):
    assert ok(R, "full-%s-%s" % (key, src)) == dict(ok(R, "full-%s-%s" % (key, src)), exam="ege", subject="physics", task=7, source=src)


@pytest.mark.parametrize("src", SOURCES)
def test_source_labels_normalised(R, src):
    assert ok(R, "full-label-" + src)["source"] == src
    assert ok(R, "full-host-" + src)["source"] != "" and ok(R, "full-host-" + src)["source"].startswith(src)


@pytest.mark.parametrize("key,field,expect", [("exam", "exam", ""), ("subject", "subject", ""), ("task", "task", 0), ("source", "source", "")])
def test_each_key_missing(R, key, field, expect):
    r = ok(R, "missing-" + key)
    assert r[field] == expect
    for k in KEYS:   # остальные ключи на месте
        if k != field:
            assert r[k] == {"exam": "ege", "subject": "physics", "task": 7, "source": "physics"}[k]


def test_missing_source_and_empty(R):
    assert ok(R, "missing-source")["source"] == ""
    for n in ("empty-string", "question-only"):
        r = ok(R, n)
        assert {k: r[k] for k in KEYS} == {"exam": "", "subject": "", "task": 0, "source": ""}
    assert ok(R, "missing-all-but-source")["source"] == "calc"


def test_query_forms(R):
    exp = {"exam": "oge", "subject": "math", "task": 3, "source": "exam"}
    for n in ("no-prefix", "object"):
        r = ok(R, n)
        assert {k: r[k] for k in KEYS} == exp
    assert ok(R, "object-null")["task"] == 0
    r = ok(R, "inf")
    assert (r["exam"], r["subject"], r["task"], r["source"]) == ("ege", "informatics", 12, "python")


def test_junk_never_leaks_and_never_throws(R):
    for n in [n for n in CASES if n.startswith("junk")]:
        r = ok(R, n)
        assert r["exam"] in ("", "ege", "oge"), n
        assert r["subject"] in ("", "physics", "math", "informatics"), n
        assert isinstance(r["task"], int) and 0 <= r["task"] <= 40, n
        s = r["source"]
        assert len(s) <= 40, (n, s)   # source — свободная метка (в разметку идёт только через value/textContent), но не длиннее 40
        assert not any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF or c in "‎‏‪‫‬‭‮⁦⁧⁨⁩" for c in s), (n, s)
    for i in range(6):
        s = ok(R, "junko%d" % i)["source"]
        assert not any(0xD800 <= ord(c) <= 0xDFFF or ord(c) < 32 or c == "\u202e" for c in s), (i, s)
    r = ok(R, "junk-raw-pct")
    assert {k: r[k] for k in KEYS} == {"exam": "", "subject": "", "task": 0, "source": ""}


def test_junk_in_one_key_keeps_others(R):
    for i in range(13):
        r = ok(R, "junk%d-task" % i)
        assert (r["exam"], r["subject"]) == ("ege", "physics")
        r = ok(R, "junk%d-exam" % i)
        assert r["task"] == 7 and r["subject"] == "physics"
    assert ok(R, "junk0-exam")["exam"] == ""
    assert ok(R, "junk0-source")["srcLabel"] == ""   # разметочные символы — метки нет
    assert ok(R, "junk0-source")["source"] == ""   # источник наружу только из закрытого списка FROM: разметка не проходит


@pytest.mark.parametrize("v,expect", [("0", 0), ("-1", 0), ("41", 0), ("99", 0), ("1e3", 0), ("7abc", 0), ("007", 0), ("07", 7), ("1.5", 0), ("+7", 0), ("1" * 10000, 0)])
def test_task_range(R, v, expect):
    assert ok(R, "task-%s" % v[:12])["task"] == expect


def test_task_junk_falls_back_to_page_task(R):
    for v in ["0", "-1", "41", "99", "1e3", "7abc"]:
        r = ok(R, "task-%s-pt" % v)
        assert r["task"] == 9 and r["utask"] == 0
    assert ok(R, "page-task")["task"] == 9
    assert ok(R, "page-task")["exam"] == "ege"
    assert ok(R, "page-task-junk")["task"] == 0
    assert ok(R, "page-exam-bad")["exam"] == ""


def test_long_values(R):
    for n in [n for n in CASES if n.startswith("long-")]:
        r = ok(R, n)
        for k, v in r.items():
            if isinstance(v, str):
                assert len(v) <= 60, (n, k, len(v))
        assert r["exam"] in ("", "ege", "oge") and r["task"] <= 40
    assert len(ok(R, "long-source")["source"]) <= 40
    assert len(ok(R, "long-unicode")["source"]) <= 40
    r = ok(R, "long-query")
    assert (r["exam"], r["task"]) == ("ege", 5)


def test_garbage_source_yields_to_valid_utm_source(R):
    assert ok(R, "garbage-source-valid-utm")["source"] == "physics"
    assert ok(R, "garbage-source-valid-utm-label")["source"] == "calc"
    assert ok(R, "valid-source-wins")["source"] == "exam"
    assert ok(R, "garbage-both")["source"] == ""   # нет метки сайта-источника: пусто, мусор не пробрасывается
    assert ok(R, "garbage-source-only")["source"] == ""


def test_exam_priority(R):
    r = ok(R, "prio-page-over-utm")   # страница ege-physics + utm_content=oge-zadanie-5 -> ege (utm только для страниц без своего экзамена)
    assert (r["exam"], r["subject"], r["task"], r["pgkey"]) == ("ege", "physics", 5, "ege-physics")
    r = ok(R, "prio-explicit-over-page")   # явный ?exam=oge перебивает страницу, предмет берётся со страницы
    assert (r["exam"], r["subject"], r["pgkey"]) == ("oge", "physics", "ege-physics")
    r = ok(R, "prio-explicit-both")
    assert (r["exam"], r["subject"]) == ("oge", "math")
    r = ok(R, "prio-utm-no-page")
    assert (r["exam"], r["subject"], r["pgkey"]) == ("oge", "", "")
    r = ok(R, "prio-page-oge-utm-ege")
    assert (r["exam"], r["subject"]) == ("oge", "math")


def test_source_vs_utm_source_non_site_label(R):
    assert ok(R, "vk-vs-exam")["source"] == "exam"   # нефирменный source уступает фирменному utm_source
    assert ok(R, "vk-alone")["source"] == ""   # не наш сайт — source не из FROM
    assert ok(R, "vk-alone")["srcLabel"] == "vk"   # но метка остаётся текстом строки «Источник:» в заявке


def test_subject_exam_lowercased(R):
    r = ok(R, "upper-subject")
    assert (r["exam"], r["subject"], r["task"]) == ("ege", "physics", 7)


def test_from_uexam_utask_pgkey(R):
    assert ok(R, "from-source")["from"] == "physics"
    assert ok(R, "from-campaign")["from"] == "camp-1"   # source не подходит под [a-z0-9-] -> следующий ключ
    assert ok(R, "from-content")["from"] == "cont-2"
    assert ok(R, "from-long")["from"] == "a" * 60
    assert ok(R, "from-toolong")["from"] == "ok"   # 61 символ — мимо, берётся следующий
    assert ok(R, "from-bad")["from"] == ""
    assert ok(R, "empty-string")["from"] == ""
    assert ok(R, "uexam-ok")["uexam"] == "oge-math"
    assert ok(R, "uexam-half")["uexam"] == ""
    assert ok(R, "empty-string")["uexam"] == ""
    assert ok(R, "full-source-physics")["utask"] == 7
    assert ok(R, "utask-fallback")["utask"] == 12
    r = ok(R, "utask-page-only")
    assert (r["utask"], r["task"]) == (0, 9)
    r = ok(R, "utask-link")
    assert (r["utask"], r["task"]) == (7, 7)
    assert ok(R, "prio-page-over-utm")["pgkey"] == "ege-physics"
    assert ok(R, "pg-bad")["pgkey"] == "" and ok(R, "pg-proto")["pgkey"] == ""
    assert ok(R, "full-source-physics")["pgkey"] == ""


PREFILL_DRIVER = r"""
const fs=require('fs');
let src=fs.readFileSync(process.argv[1],'utf8');
src=src.replace('module.exports = { parsePh: parsePh,','module.exports = { prefill: prefill, parsePh: parsePh,');
const cases=JSON.parse(fs.readFileSync(0,'utf8'));
const out=cases.map(c=>{
  const mod={exports:{}};
  const loc={search:c.search,pathname:c.path};
  const form=c.noform?null:{getAttribute:n=>(c.attrs&&n in c.attrs)?c.attrs[n]:null};
  new Function('module','location','require',src)(mod,loc,p=>require(require('path').resolve(require('path').dirname(process.argv[1]),p)));
  return mod.exports.prefill(form);
});
process.stdout.write(JSON.stringify(out));
"""


def run_prefill(cases):
    if not NODE:
        pytest.skip("node не найден")
    r = subprocess.run([NODE, "-e", PREFILL_DRIVER, JS], input=json.dumps(cases).encode("ascii"), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    return json.loads(r.stdout.decode("utf-8"))


def test_prefill_wrapper_page_over_data_exam_and_data_task():
    r = run_prefill([
        {"search": "?source=physics", "path": "/oge-math/", "attrs": {"data-exam": "ege-physics", "data-task": "9"}},   # адрес приоритетнее data-exam
        {"search": "?source=physics", "path": "/exam-prep-online/", "attrs": {"data-exam": "ege-physics", "data-task": "9"}},   # адрес не посадочный — data-exam
        {"search": "", "path": "/exam-prep-online/", "attrs": {"data-exam": "bogus", "data-task": "9"}},   # мусорный data-exam отбрасывается
        {"search": "", "path": "/x/", "attrs": {"data-task": "x9"}},   # мусорный data-task
        {"search": "", "path": "/", "noform": True},   # формы нет
    ])
    assert (r[0]["exam"], r[0]["subject"], r[0]["task"], r[0]["pgkey"]) == ("oge", "math", 9, "oge-math")
    assert (r[1]["exam"], r[1]["subject"], r[1]["task"], r[1]["pgkey"]) == ("ege", "physics", 9, "ege-physics")
    assert (r[2]["exam"], r[2]["pgkey"], r[2]["task"]) == ("", "", 9)
    assert (r[3]["task"], r[3]["pgkey"]) == (0, "")
    assert (r[4]["exam"], r[4]["task"], r[4]["pgkey"]) == ("", 0, "")


def test_utm_content_fallback(R):
    r = ok(R, "fallback-zadanie")
    assert (r["task"], r["exam"]) == (12, "ege")
    r = ok(R, "fallback-oge-zadanie")
    assert (r["task"], r["exam"]) == (5, "oge")
    assert ok(R, "fallback-task-missing")["task"] == 9
    assert ok(R, "fallback-task-junk")["task"] == 9
    assert ok(R, "fallback-bad-num")["task"] == 0
    assert ok(R, "fallback-bad-form")["task"] == 0
    r = ok(R, "fallback-upper")
    assert (r["task"], r["exam"]) == (4, "oge")
    assert ok(R, "task-wins-over-fallback")["task"] == 3
