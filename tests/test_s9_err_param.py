# -*- coding: utf-8 -*-
"""S9: параметр err= (тип ошибки) в ph-контракте: разбор закрытым списком ERRS (node, без браузера) и предзаполнение формы (Chromium).
Запуск: ~/.venv/playwright/bin/python -m pytest -q tests/test_s9_err_param.py"""
import json
import os
import shutil
import subprocess
import sys
import urllib.parse

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "assets", "ph-parse.js")
NODE = shutil.which("node")
ERRS = {
    "calc": "вычисления/арифметика", "units": "единицы измерения", "formula": "не та формула/закон",
    "condition": "неверно понял условие", "theory": "пробел в теории", "sign": "знак/направление",
    "graph": "чтение графика/рисунка", "answer-format": "формат ответа", "code": "ошибка в коде (синтаксис)",
    "logic": "логика алгоритма", "time": "не хватило времени", "other": "другое",
}
DRIVER = ("const m=require(process.argv[1]);const c=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "process.stdout.write(JSON.stringify({errs:m.ERRS,r:c.map(q=>m.parsePh(q))}));")
Q = {
    "full": "?exam=ege&subject=physics&task=24&err=units&source=physics",
    "only-err": "?err=graph",
    "upper-space": "?err=CALC%20",
    "plus-space": "?err=+calc+",
    "mistake": "?mistake=units",
    "err-first": "?err=calc&err=logic",
    "err-over-mistake": "?err=sign&mistake=units",
    "bad-err-no-fallback": "?err=zzz&mistake=units",
    "script": "?err=%3Cscript%3Ealert(1)%3C/script%3E",
    "img": "?err=" + urllib.parse.quote("<img src=x onerror=alert(1)>"),
    "nul": "?err=%00",
    "bidi": "?err=calc%E2%80%AE",
    "semi": "?err=calc;drop",
    "long": "?err=" + "a" * 10000,
    "bad-pct": "?err=%E0%A4%A",
    "proto": "?err=constructor",
    "proto2": "?err=__proto__",
    "none": "?exam=ege&task=3",
    "empty": "?err=",
    "object": {"err": "time"},
}


@pytest.fixture(scope="module")
def R():
    if not NODE:
        pytest.skip("node не найден")
    names = list(Q)
    r = subprocess.run([NODE, "-e", DRIVER, MOD], input=json.dumps([Q[n] for n in names]).encode(), capture_output=True, timeout=60)
    assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
    out = json.loads(r.stdout.decode("utf-8"))
    return out["errs"], dict(zip(names, out["r"]))


def test_errs_list_exported(R):
    assert R[0] == ERRS


@pytest.mark.parametrize("k", sorted(ERRS))
def test_each_key_gives_label(k):
    if not NODE:
        pytest.skip("node не найден")
    r = subprocess.run([NODE, "-e", DRIVER, MOD], input=json.dumps(["?err=" + k]).encode(), capture_output=True, timeout=60)
    p = json.loads(r.stdout.decode("utf-8"))["r"][0]
    assert (p["err"], p["errLabel"]) == (k, ERRS[k])


@pytest.mark.parametrize("name,key", [("only-err", "graph"), ("upper-space", "calc"), ("plus-space", "calc"), ("mistake", "units"),
                                      ("err-first", "calc"), ("err-over-mistake", "sign"), ("full", "units"), ("object", "time")])
def test_valid(R, name, key):
    assert R[1][name]["err"] == key and R[1][name]["errLabel"] == ERRS[key]


@pytest.mark.parametrize("name", ["bad-err-no-fallback", "script", "img", "nul", "bidi", "semi", "long", "bad-pct", "proto", "proto2",
                                  "none", "empty"])
def test_junk_is_empty(R, name):
    assert R[1][name]["err"] == "" and R[1][name]["errLabel"] == ""


def test_only_err_does_not_invent_exam(R):
    p = R[1]["only-err"]
    assert (p["exam"], p["subject"], p["task"], p["source"]) == ("", "", 0, "")


def test_other_fields_unchanged(R):
    p = R[1]["full"]
    assert (p["exam"], p["subject"], p["task"], p["source"]) == ("ege", "physics", 24, "physics")


# ---------- e2e (Chromium 360x800); без playwright тесты красные под pytest ----------
import unittest  # noqa: E402

import test_s9_prefill as P  # noqa: E402


class TestErrPrefill(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        P.TestPrefill.setUpClass.__func__(cls)

    @classmethod
    def tearDownClass(cls):
        P.TestPrefill.tearDownClass.__func__(cls)

    def open(self, path):
        hits = []
        ctx = P.S.context(self.browser, self.base, hits)
        self.addCleanup(ctx.close)
        pg = ctx.new_page()
        self.dialogs, self.errs = [], []
        pg.on("dialog", lambda d: (self.dialogs.append(d.message), d.dismiss()))
        pg.on("pageerror", lambda e: self.errs.append(str(e)))
        pg.goto(self.base + path)
        P.S.settle(pg)
        self.assertEqual(self.errs, [], path)
        return pg, hits

    def body(self, pg):
        href = pg.get_attribute("#task-mail", "href")
        return urllib.parse.parse_qs(urllib.parse.urlsplit(href).query, keep_blank_values=True).get("body", [""])[0]

    @staticmethod
    def prefill_hits(hits):
        return [h.split("/cta-", 1)[1] for h in hits if "/cta-prefill-err-" in h]

    def test_physics_units(self):
        pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&err=units&source=physics")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.value"), "ege-physics")
        self.assertEqual(pg.input_value("#task-number"), "24")
        body = self.body(pg)
        self.assertIn("Тип ошибки: единицы измерения", body)
        self.assertIn("Задание: ЕГЭ физика, №24", body)
        self.assertEqual(pg.input_value('#task-intake input[name="err"]'), "units")
        self.assertEqual(self.prefill_hits(hits), ["prefill-err-units", "prefill-err-units-ege-physics"])
        pg.fill("#task-intake textarea", "моё условие")
        body = self.body(pg)
        self.assertTrue(body.startswith("моё условие\n\n"))
        self.assertEqual(body.count("Тип ошибки:"), 1)
        self.assertEqual(pg.input_value("#task-intake textarea"), "моё условие")

    def test_python_code(self):
        pg, hits = self.open("/ege-informatics/?exam=inf&task=7&err=code&source=python")
        self.assertEqual(pg.eval_on_selector("#task-exam", "e=>e.value"), "ege-informatics")
        self.assertEqual(pg.input_value("#task-number"), "7")
        self.assertIn("Тип ошибки: ошибка в коде (синтаксис)", self.body(pg))
        self.assertIn("prefill-err-code-ege-informatics", self.prefill_hits(hits))

    def test_only_err_on_landing(self):
        for path in ("/exam-prep-online/?err=sign", "/ege-math/?mistake=logic"):
            pg, hits = self.open(path)
            self.assertIn("Тип ошибки: ", self.body(pg), path)
            self.assertEqual(self.prefill_hits(hits)[0].split("-")[2] in ("sign", "logic"), True, path)

    def test_xss_ignored(self):
        for bad in ("<img src=x onerror=alert(1)>", "<script>alert(1)</script>", "units‮", "calc;drop"):
            pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=physics&err=" + urllib.parse.quote(bad))
            self.assertEqual(pg.locator("#task-intake img, main img[src='x']").count(), 0, bad)
            self.assertEqual(self.dialogs, [], bad)
            self.assertNotIn("Тип ошибки", self.body(pg), bad)
            self.assertEqual(pg.locator('#task-intake input[name="err"]').count(), 0, bad)
            self.assertEqual(self.prefill_hits(hits), [], bad)

    def test_no_err_no_hit(self):
        pg, hits = self.open("/ege-physics/?exam=ege&subject=physics&task=24&source=physics")
        self.assertNotIn("Тип ошибки", self.body(pg))
        self.assertEqual(self.prefill_hits(hits), [])

    def test_reload_hit_once_per_load(self):
        pg, hits = self.open("/ege-physics/?task=5&err=theory")
        self.assertEqual(len([h for h in self.prefill_hits(hits) if h == "prefill-err-theory"]), 1)

    def test_english_form_not_broken(self):
        pg, hits = self.open("/exam-prep-online/?lang=en&err=units")
        self.assertNotIn("Тип ошибки", self.body(pg))
        self.assertEqual(pg.locator("#task-number").count(), 0)
