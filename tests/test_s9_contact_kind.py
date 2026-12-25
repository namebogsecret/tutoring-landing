# -*- coding: utf-8 -*-
"""Регресс 25.12 (verify S9): ввод, который клиент принимал, а сервер отвергал (и наоборот). Разбор — в node."""
import json
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [
    ("+7 999 123\u201145\u201167", "tel", "+7 999 123-45-67"),
    ("\u202a+7\u202f999 123\u201345-67\u202c", "tel", "+7 999 123-45-67"),
    ("\u200e@Name_1\u200e", "tg", "@Name_1"),
    ("ivan@mail.ru.", "email", "ivan@mail.ru"),
    ("ivan@mail.ru,", "email", "ivan@mail.ru"),
    ("  a.b+c@x-y.com ", "email", "a.b+c@x-y.com"),
    ("ivan@\u043f\u043e\u0447\u0442\u0430.\u0440\u0444", "", None),
    ("a..b@x.ru", "", None),
    (".a@x.ru", "", None),
    ("tel:+7 999 123-45-67", "", None),
    ("tel:+79991234567", "tel", "tel:+79991234567"),
    ("9991234567", "", None),
]


@unittest.skipUnless(shutil.which("node"), "нет node")
class TestContactKind(unittest.TestCase):
    def test_table(self):
        src = open(os.path.join(ROOT, "assets", "zayavka.js"), encoding="utf-8").read()
        funcs = [re.search(r"\n  function %s\(v\) \{.*?\n  \}" % n, src, re.S).group(0) for n in ("cleanContact", "contactKind")]
        js = "".join(funcs) + "\nconsole.log(JSON.stringify(%s.map(function(v){v=cleanContact(v);return [contactKind(v),v]})))" % json.dumps([c[0] for c in CASES])
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        for (raw, kind, sent), (k, v) in zip(CASES, out):
            with self.subTest(raw=ascii(raw)):
                self.assertEqual(k, kind)
                if sent is not None:
                    self.assertEqual(v, sent)


if __name__ == "__main__":
    unittest.main()
