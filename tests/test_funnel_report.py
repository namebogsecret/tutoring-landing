# -*- coding: utf-8 -*-
"""tools/funnel_report.py (чистые функции + CLI офлайн) и source_site в assets/zayavka.js (исполнение в node со стабами)."""
import json
import pytest
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import funnel_report as fr  # noqa: E402


class ParseSourceSite(unittest.TestCase):
    def test_cases(self):
        cases = [
            ("tutor", "tutor", None, None), ("tutor/ege-physics", "tutor", "ege-physics", None),
            ("tutor/ege-physics/t24", "tutor", "ege-physics", 24), ("tutor/home/t7", "tutor", "home", 7),
            ("tutor/ege-physics/t0", "tutor", "ege-physics", None), ("tutor/ege-physics/t100", "tutor", "ege-physics", None),
            ("exam", "exam", None, None), ("", None, None, None), (None, None, None, None), (5, None, None, None),
            ("tutor//t", "tutor", None, None), ("tutor/x/tabc", "tutor", "x", None), ("tutor/X", "tutor", None, None),
            ("tutor/a/t1/z", "tutor", None, None), ("tutor/a\x00b", None, None, None), ("tutor/" + "a" * 80, None, None, None),
        ]
        for s, site, page, task in cases:
            self.assertEqual(fr.parse_source_site(s), {"site": site, "page": page, "task": task}, repr(s))


class ClassifyOrigin(unittest.TestCase):
    def test_cases(self):
        cases = [
            ("physics.podlevskikh.com", "physics"), ("PHYSICS.Podlevskikh.COM", "physics"), ("exam.podlevskikh.com", "exam"),
            ("calculators.podlevskikh.com", "calc"), ("calc", "calc"), ("google", "other"), (None, "direct"), ("", "direct"),
            ("   ", "direct"), ("a b", "other"), ("a\x07b", "other"), ("%ZZ", "other"), ("%E0%A4%A", "other"),
            ("x" * 101, "other"), ("physics.podlevskikh.com\n", "other"), ("physics%2Epodlevskikh.com", "physics"),
            (123, "other"), ("%2525", "other"),
        ]
        for s, want in cases:
            self.assertEqual(fr.classify_origin(s, None, None), want, repr(s))


class ClickPath(unittest.TestCase):
    def test_cases(self):
        self.assertIsNone(fr.parse_click_path("/ege-physics/"))
        self.assertIsNone(fr.parse_click_path(None))
        self.assertIsNone(fr.parse_click_path(""))
        self.assertEqual(fr.parse_click_path("cta-to-tutor-calc-ege")["origin"], "calc")
        self.assertEqual(fr.parse_click_path("cta-to-tutor-next-calc-ege")["slug"], "ege")
        self.assertEqual(fr.parse_click_path("cta-to-tutor-topic-page-exam-x")["origin"], "exam")
        self.assertEqual(fr.parse_click_path("physics.podlevskikh.com/cta-to-tutor-zadanie-7")["origin"], "physics")
        self.assertEqual(fr.parse_click_path("cta-to-tutor-answers-foo")["origin"], "other")


END = date(2026, 12, 14)
CLICKS = [["cta-to-tutor-calc-a", True, 3, 10], ["physics.podlevskikh.com/cta-to-tutor-x", True, 1, 4],
          ["cta-to-tutor-answers-z", True, 2, 2], ["/blog/", False, 9, 9], ["bad"], "junk", ["cta-to-tutor-calc-b", True, "x", 1]]
LEADS = [
    {"ts": "2026-12-12 10:00:00", "source_site": "tutor/ege-physics/t24", "utm_source": "physics.podlevskikh.com"},
    {"ts": "2026-12-01T10:00:00Z", "source_site": "tutor/ege-physics", "utm_source": None},
    {"ts": "2026-12-14T00:00:01", "source_site": "tutor/ege-math", "utm_source": None},  # вне окна
    {"ts": "2026-10-01", "source_site": "tutor", "utm_source": None},  # старше 28д
    {"ts": "мусор", "source_site": "tutor"}, "junk",
    ["2026-12-10T00:00:00", "tutor", "ege", "physics", "calc", None, None],
]


class BuildTable(unittest.TestCase):
    def test_table(self):
        t = fr.build_table(CLICKS, LEADS, END)
        o = t["origins"]
        self.assertEqual((o["calc"]["c7"], o["calc"]["c28"], o["calc"]["l7"], o["calc"]["l28"]), (3, 10, 1, 1))
        self.assertEqual((o["physics"]["c28"], o["physics"]["l7"], o["physics"]["conv"]), (4, 1, "25.0%"))
        self.assertEqual((o["other"]["c7"], o["exam"]["conv"]), (2, "—"))
        self.assertEqual((o["direct"]["l7"], o["direct"]["l28"]), (0, 1))
        self.assertEqual(t["pages"][("ege-physics", 24)], [1, 1])
        self.assertEqual(t["pages"][("ege-physics", None)], [0, 1])
        self.assertEqual(t["pages"][(None, None)], [1, 1])
        self.assertIn("| physics | 1 | 4 | 1 | 1 |", fr.render_md(t, END))

    def test_empty(self):
        md = fr.render_md(fr.build_table([], [], END), END)
        self.assertIn("| direct | 0 | 0 | 0 | 0 | — | — |", md)


class Cli(unittest.TestCase):
    def test_cli_offline(self):
        with tempfile.TemporaryDirectory() as d:
            c, l = os.path.join(d, "c.json"), os.path.join(d, "l.json")
            json.dump(CLICKS, open(c, "w"))
            json.dump(LEADS, open(l, "w"))
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "funnel_report.py"), "--end", "2026-12-14",
                                "--clicks-json", c, "--leads-json", l], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("| calc | 3 | 10 | 1 | 1 |", r.stdout)
            self.assertIn("ege-physics | 24 |", r.stdout)
            out = os.path.join(d, "o.md")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "funnel_report.py"), "--end", "2026-12-14",
                                "--clicks-json", c, "--leads-json", l, "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("| источник |", open(out, encoding="utf-8").read())

    def test_bad_end(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "funnel_report.py"), "--end", "завтра"],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)


NODE = r"""
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8"), cases = JSON.parse(process.argv[2]), out = [];
for (const c of cases) {
  const sent = [], el = {};
  const mk = (id) => (el[id] = el[id] || { value: "", checked: false, hidden: false, listeners: {}, textContent: "",
    getAttribute: (k) => (k === "data-exam" ? c.exam : null), addEventListener(t, f) { this.listeners[t] = f; }, focus() {}, appendChild() {} });
  for (const id of ["zayavka", "zayavka-form", "zv-exam", "zv-role", "zv-email", "zv-consent", "zv-send", "zv-msg", "zv-done", "zayavka-open"]) mk(id);
  el["zv-email"].value = "a@b.co"; el["zv-consent"].checked = true; el["zv-role"].value = "ученик";
  vm.runInNewContext(code, {
    decodeURIComponent, encodeURIComponent, JSON, RegExp, Object, parseInt,
    location: { search: c.search, pathname: c.path || "/" },
    document: { readyState: "complete", referrer: c.referrer || "", getElementById: (id) => el[id] || null, createElement: () => ({}), createTextNode: () => ({}) },
    window: {}, fetch: (u, o) => { sent.push(JSON.parse(o.body)); return { then() {} }; },
  });
  el["zayavka-form"].listeners.submit({ preventDefault() {} });
  out.push(sent[0]);
}
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(shutil.which("node"), "нет node")
class ZayavkaJs(unittest.TestCase):
    def run_js(self, cases):
        r = subprocess.run(["node", "-e", NODE, os.path.join(ROOT, "assets", "zayavka.js"), json.dumps(cases)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_source_site(self):
        P = "ege-physics"
        cases = [
            ({"exam": P, "search": "?task=24&utm_source=physics.podlevskikh.com"}, "tutor/ege-physics/t24"),
            ({"exam": P, "search": "?utm_content=zadanie-7"}, "tutor/ege-physics/t7"),
            ({"exam": P, "search": "?utm_content=task-12"}, "tutor/ege-physics/t12"),
            ({"exam": P, "search": "?task=<script>"}, "tutor/ege-physics"),
            ({"exam": P, "search": "?task=0"}, "tutor/ege-physics"),
            ({"exam": P, "search": "?task=100"}, "tutor/ege-physics"),
            ({"exam": P, "search": "?task=1e3"}, "tutor/ege-physics"),
            ({"exam": P, "search": "?task=-1"}, "tutor/ege-physics"),
            ({"exam": P, "search": "?task=%ZZ&utm_content=zadanie-3"}, "tutor/ege-physics/t3"),
            ({"exam": P, "search": ""}, "tutor/ege-physics"),
            ({"exam": "oge-math", "search": "?task=5"}, "tutor/oge-math/t5"),
            ({"exam": "zzz", "search": "", "path": "/Exam-Prep_Online/x"}, "tutor/exam-preponline"),
            ({"exam": "", "search": "?task=9", "path": "/"}, "tutor/home/t9"),
            ({"exam": "", "search": "", "path": "/" + "a" * 100 + "/"}, "tutor/" + "a" * 58),
            ({"exam": "", "search": "?task=99", "path": "/" + "a" * 100 + "/"}, "tutor/" + "a" * 54 + "/t99"),
        ]
        res = self.run_js([c for c, _ in cases])
        for (c, want), b in zip(cases, res):
            self.assertEqual(b["source_site"], want, c)
            self.assertLessEqual(len(b["source_site"]), 64)

    def test_referral_utm(self):
        c = [{"exam": "ege-math", "search": "", "referrer": "https://physics.podlevskikh.com/x/?a=1"},
             {"exam": "ege-math", "search": "", "referrer": "https://tutor.podlevskikh.com/a/"},
             {"exam": "ege-math", "search": "", "referrer": "https://evil.com/podlevskikh.com"},
             {"exam": "ege-math", "search": "?utm_source=google", "referrer": "https://exam.podlevskikh.com/"}]
        r = self.run_js(c)
        self.assertEqual((r[0]["utm_source"], r[0]["utm_medium"]), ("physics.podlevskikh.com", "referral"))
        for b in r[1:3]:
            self.assertNotIn("utm_source", b)
        self.assertEqual(r[3]["utm_source"], "google")
        self.assertNotIn("utm_medium", r[3])


if __name__ == "__main__":
    unittest.main()


@pytest.mark.parametrize("path,origin", [
    ("physics.podlevskikh.com/cta-to-tutor", "physics"),
    ("calc.podlevskikh.com/cta-to-tutor", "calc"),
    ("vuzy.podlevskikh.com/cta-to-tutor", "other"),
])
def test_bare_cta_label_counts(path, origin):
    r = fr.parse_click_path(path)
    assert r == {"origin": origin, "slug": ""}


def test_cta_lookalike_not_counted():
    assert fr.parse_click_path("physics.podlevskikh.com/cta-to-tutorial") is None


class LeadPhInfOgeMath(unittest.TestCase):
    """S9 21.12: заявки со справочника exam «задание N» режутся по ph exam-inf / oge-math (по exam/subject заявки)."""

    def test_lead_ph(self):
        self.assertEqual(fr.lead_ph("exam", "ege", "informatics"), "exam-inf")
        self.assertEqual(fr.lead_ph("exam", "oge", "math"), "oge-math")
        self.assertEqual(fr.lead_ph("exam", "ege-informatics", None), "exam-inf")
        self.assertEqual(fr.lead_ph("exam", "OGE", "Math"), "oge-math")
        self.assertIsNone(fr.lead_ph("calc", "oge", "math"))      # другой источник — не этот путь
        self.assertIsNone(fr.lead_ph("exam", "ege", "math"))      # профмат — не в ph-срезе задачи
        self.assertIsNone(fr.lead_ph("exam", None, None))

    def test_table_and_md(self):
        end = date(2026, 12, 21)
        leads = [
            {"ts": "2026-12-19T10:00:00Z", "source_site": "tutor/ege-informatics/t5", "exam": "ege", "subject": "informatics",
             "utm_source": "exam.podlevskikh.com", "utm_medium": "zadanie", "utm_campaign": "zadanie-informatics"},
            {"ts": "2026-12-01T10:00:00Z", "source_site": "tutor/oge-math/t3", "exam": "oge", "subject": "math",
             "utm_source": "exam.podlevskikh.com", "utm_medium": "zadanie", "utm_campaign": "zadanie-oge-math"},
            {"ts": "2026-12-19T10:00:00Z", "source_site": "tutor/oge-math", "exam": "oge", "subject": "math",
             "utm_source": "calc.podlevskikh.com"},
        ]
        t = fr.build_table([], leads, end)
        self.assertEqual(t["ph"], {"exam-inf": [1, 1], "oge-math": [0, 1]})
        md = fr.render_md(t, end)
        self.assertIn("| exam-inf | 1 | 1 |", md)
        self.assertIn("| oge-math | 0 | 1 |", md)
