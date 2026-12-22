# -*- coding: utf-8 -*-
"""S9 A/B формулировки CTA (assets/cta-ab.js): node-тесты логики, разметка data-offer-cta, поле ab в POST /lead (zayavka.js)."""
import glob
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANDINGS = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics"]


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


class CtaAb(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "нет node")
    def test_node(self):
        r = subprocess.run(["node", "--test", os.path.join(ROOT, "tests", "js", "cta_ab.test.js")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_landings_markup(self):
        for p in LANDINGS:
            s = rd(p, "index.html")
            self.assertEqual(s.count("data-offer-cta"), 3, p)   # герой, #zv-send, #task-mail
            self.assertEqual(s.count("Разобрать это задание"), 3, p)
            self.assertIn('id="zv-send" data-offer-cta>', s, p)
            self.assertIn('id="task-mail" data-offer-cta>', s, p)
            self.assertLess(s.index("/assets/cta-ab.js"), s.index("/assets/zayavka.js"), p)

    def test_every_task_form_has_script_before_it(self):
        for f in glob.glob("**/index.html", root_dir=ROOT, recursive=True):
            s = rd(f)
            if 'id="task-mail"' in s:
                self.assertIn("data-offer-cta", s, f)
                self.assertIn("/assets/cta-ab.js", s, f)
                later = [s.index(x) for x in ("/assets/zayavka.js", "/assets/ai-task-paste.js") if x in s]
                self.assertLess(s.index("/assets/cta-ab.js"), min(later), f)

    def test_lead_post_carries_ab(self):
        js = rd("assets", "zayavka.js")
        self.assertIn("body.ab = window.tutorAb.ab", js)
        self.assertRegex(js, r"cta-wording-\[ab\]")


if __name__ == "__main__":
    unittest.main()
