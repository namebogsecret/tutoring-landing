# -*- coding: utf-8 -*-
"""S9 23.12: контракт ЧИСТОГО модуля assets/ph-parse.js (разбор ph-параметров ссылки → предзаполнение формы заявки).
Без браузера: node + один вызов на пачку. Проверяется: whitelist на выходе (фаззинг), повторные/мусорные/длинные параметры,
контракт с реальными ph-ссылками справочников exam/physics/python/calc, подключение модуля на каждой странице с ai-task-paste.js.
Запуск:  python3 -m pytest -q tests/test_s9_ph_module.py
"""
import glob
import json
import os
import random
import re
import shutil
import subprocess
from urllib.parse import quote, urlencode, urlsplit

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "assets", "ph-parse.js")
NODE = shutil.which("node")
DRIVER = ("const m=require(process.argv[1]);const cs=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "process.stdout.write(JSON.stringify(cs.map(c=>{try{return {ok:m.parsePh(c[0],c[1],c[2])}}catch(e){return {err:String(e)}}})));")
EXAMS = {"", "ege", "oge"}
SUBJECTS = {"", "physics", "math", "informatics"}
SOURCES = {"", "physics", "exam", "calc", "python"}
PAGES = {"", "ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics"}
XSS = "<script>alert(1)</script>"


def run(cases):
    if not NODE:
        pytest.skip("node не найден")
    r = subprocess.run([NODE, "-e", DRIVER, MOD], input=json.dumps(cases).encode("ascii"), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    out = json.loads(r.stdout.decode("utf-8"))
    for c, o in zip(cases, out):
        assert "ok" in o, "исключение на %r: %s" % (c[0], o.get("err"))
    return [o["ok"] for o in out]


def assert_whitelisted(r, q=""):
    assert r["exam"] in EXAMS, (q, r)
    assert r["subject"] in SUBJECTS, (q, r)
    assert r["source"] in SOURCES, (q, r)
    assert isinstance(r["task"], int) and 0 <= r["task"] <= 40, (q, r)
    assert r["pgkey"] in PAGES, (q, r)
    assert re.fullmatch(r"[a-z0-9-]{0,60}", r["from"]), (q, r)
    assert len(r["srcLabel"]) <= 80 and not re.search(r"[<>\"'`&\\/=(){}\[\];:%@]", r["srcLabel"]), (q, r)
    assert r["uexam"] in {"", "ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics"}, (q, r)
    assert 0 <= r["utask"] <= 40


def test_fuzz_output_always_whitelisted():
    rnd = random.Random(2312)
    keys = ["exam", "subject", "task", "source", "utm_source", "utm_content", "utm_campaign", "utm_medium", "ph", "x"]
    vals = ["ege", "oge", "inf", "physics", "math", "informatics", "exam", "calc", "python", "calculators", "zadanie-5", "oge-zadanie-9",
            "7", "40", "41", "0", "-3", XSS, "javascript:alert(1)", "../../x", "'; DROP TABLE leads;--", "{{7*7}}", "${7*7}",
            "\"><img src=x onerror=alert(1)>", "%00", "%", "‮", "a" * 5000, "д" * 500, "constructor", "__proto__", "toString", "hasOwnProperty", ""]
    cases = []
    for _ in range(600):
        q = "?" + "&".join("%s=%s" % (rnd.choice(keys), quote(rnd.choice(vals), safe="")) for _ in range(rnd.randint(1, 9)))
        cases.append([q, rnd.choice(sorted(PAGES) + ["__proto__", "constructor", XSS, None]), rnd.choice(["", "7", "99", XSS, None, "constructor"])])
    for c, r in zip(cases, run(cases)):
        assert_whitelisted(r, c[0])


@pytest.mark.parametrize("name", ["__proto__", "constructor", "toString", "hasOwnProperty", "prototype"])
def test_prototype_keys_are_not_whitelisted(name):
    r = run([["?exam=%s&subject=%s&source=%s&utm_source=%s&task=%s" % ((name,) * 5), name, name]])[0]
    assert (r["exam"], r["subject"], r["source"], r["task"], r["pgkey"]) == ("", "", "", 0, "")


def test_repeated_params_first_wins():
    """Повторный параметр: берётся первый; второй (в т.ч. «подброшенный» в конец ссылки) значения не меняет."""
    rs = run([["?exam=ege&exam=oge&subject=physics&subject=math&task=3&task=30&source=physics&source=exam"],
              ["?exam=ege&exam=" + XSS + "&task=5&task=" + XSS + "&source=exam&source=" + XSS],
              ["?exam=" + XSS + "&exam=ege&source=" + XSS + "&source=physics&utm_source=exam"],
              ["?task=&task=7&exam=&exam=oge"]])
    assert (rs[0]["exam"], rs[0]["subject"], rs[0]["task"], rs[0]["source"]) == ("ege", "physics", 3, "physics")
    assert (rs[1]["exam"], rs[1]["task"], rs[1]["source"]) == ("ege", 5, "exam")
    # первое значение мусорное: оно НЕ заменяется вторым (иначе поведение зависело бы от порядка вставки), источник берётся из utm_source
    assert (rs[2]["exam"], rs[2]["source"]) == ("", "exam")
    assert (rs[3]["exam"], rs[3]["task"]) == ("", 0)
    for r in rs:
        assert_whitelisted(r)


def test_many_repeats_and_long_query_do_not_hang():
    q = "?" + "&".join(["exam=ege", "task=5", "source=physics", "junk=" + "z" * 50] * 20000)
    r = run([[q, None, None], ["?exam=ege&task=5&" + "a=b&" * 200000 + "source=physics", None, None]])
    assert (r[0]["exam"], r[0]["task"], r[0]["source"]) == ("ege", 5, "physics")
    assert r[1]["task"] == 5   # хвост после мусора разобран


@pytest.mark.parametrize("field", ["exam", "subject", "task", "source", "utm_source", "utm_content", "utm_campaign"])
def test_long_value_is_dropped_not_truncated_into_whitelist(field):
    base = {"exam": "ege", "subject": "physics", "task": "7", "source": "physics"}
    rs = run([["?" + urlencode(dict(base, **{field: "a" * 100000})), None, None], ["?" + urlencode(dict(base, **{field: "ege" + "x" * 100000})), None, None]])
    for r in rs:
        assert_whitelisted(r)
    if field in ("exam", "subject", "task"):   # длинное значение — не «ege…»: префикс не угадывается
        assert rs[1][field] in ("", 0)


# ---- контракт с реальными ph-ссылками справочников (формат зафиксирован разведкой 22.12) ----
LINKS = [
    ("physics", "https://tutor.podlevskikh.com/oge-physics/?exam=oge&subject=physics&task=21&source=physics&utm_source=physics&utm_content=zadanie-21",
     ("oge", "physics", 21, "physics")),
    ("physics", "https://tutor.podlevskikh.com/ege-physics/?exam=ege&subject=physics&task=7&source=physics", ("ege", "physics", 7, "physics")),
    ("exam", "https://tutor.podlevskikh.com/ege-informatics/?utm_source=exam&utm_medium=razbor&utm_content=razbor-task-5&exam=ege&subject=informatics&task=5&source=exam",
     ("ege", "informatics", 5, "exam")),
    ("exam", "https://tutor.podlevskikh.com/oge-math/?exam=oge&subject=math&task=12&source=exam", ("oge", "math", 12, "exam")),
    ("python", "https://tutor.podlevskikh.com/ege-informatics/?exam=inf&task=2&utm_source=python&utm_medium=tutor-cta", ("ege", "informatics", 2, "python")),
    ("python", "https://tutor.podlevskikh.com/ege-informatics/?utm_source=python.podlevskikh.com", ("", "", 0, "python")),
    ("calc", "https://tutor.podlevskikh.com/?utm_source=calculators", ("", "", 0, "calc")),
    ("calc", "https://tutor.podlevskikh.com/oge-informatics/?utm_source=calc-postuplenie&exam=oge&subject=informatics", ("oge", "informatics", 0, "calc")),
]


@pytest.mark.parametrize("site,href,want", LINKS, ids=[l[1][-40:] for l in LINKS])
def test_real_ph_links_prefill(site, href, want):
    u = urlsplit(href)
    r = run([["?" + u.query, None, None]])[0]
    assert (r["exam"], r["subject"], r["task"], r["source"]) == want
    assert_whitelisted(r)


def test_ph_contract_tool_sources_known_to_module():
    """Метки сайтов контракт-инструмента (tools/ph_contract.py) = закрытый список FROM модуля: новый сайт без правки модуля не пройдёт."""
    import sys
    sys.path.insert(0, ROOT)
    from tools import ph_contract as pc
    rs = run([["?source=%s-home" % s, None, None] for s in pc.SITES])
    assert [r["source"] for r in rs] == list(pc.SITES)
    assert set(pc.VALID_EXAMS) == {"ege", "oge"}


# ---- подключение модуля ----
def _pages_with_paste():
    out = []
    for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True):
        t = open(p, encoding="utf-8").read()
        if "/assets/ai-task-paste.js" in t:
            out.append((p, t))
    return out


def test_every_page_loads_module_before_paste_script():
    pages = _pages_with_paste()
    assert len(pages) >= 100
    bad = []
    for p, t in pages:
        i, j = t.find('src="/assets/ph-parse.js"'), t.find('src="/assets/ai-task-paste.js"')
        if i < 0 or i > j or t.count('src="/assets/ph-parse.js"') != 1:
            bad.append(os.path.relpath(p, ROOT))
    assert not bad, "нет/неверный порядок ph-parse.js: %s" % bad[:10]


def test_generators_emit_module_tag():
    for f in ("answer_pages.py", "razbor_zapros.py", "task_pages.py"):
        t = open(os.path.join(ROOT, f), encoding="utf-8").read()
        assert "/assets/ph-parse.js" in t, f


def test_paste_script_degrades_without_module():
    """Без window.TpPh и без require ai-task-paste.js не падает при загрузке (страница работает без предзаполнения)."""
    if not NODE:
        pytest.skip("node не найден")
    js = open(os.path.join(ROOT, "assets", "ai-task-paste.js"), encoding="utf-8").read()
    r = subprocess.run([NODE, "-e", "const s=require('fs').readFileSync(0,'utf8');new Function('module','require','window','document',s)(undefined,undefined,undefined,undefined);console.log('ok')"],
                       input=js.encode("utf-8"), capture_output=True, timeout=30)
    assert r.returncode == 0 and b"ok" in r.stdout, r.stderr.decode("utf-8", "replace")[-500:]
