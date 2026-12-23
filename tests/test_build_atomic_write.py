# -*- coding: utf-8 -*-
"""Регресс флака гейта 23.12: build.py перезаписывал answers/*/index.html и assets/ai-task-paste.js
на месте (open 'w' → усечение до 0 байт), и соседний воркер xdist читал полуфайл
(test_answers_schema_tool::test_real_tree_json «нет Course или Service»). Запись теперь атомарная."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402


class TestWriteAtomic(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.p = os.path.join(self.d.name, "index.html")

    def test_same_content_untouched(self):
        self.assertTrue(build.write_atomic(self.p, "<html>a</html>"))
        st = os.stat(self.p)
        self.assertFalse(build.write_atomic(self.p, "<html>a</html>"))
        st2 = os.stat(self.p)
        self.assertEqual((st.st_ino, st.st_mtime_ns), (st2.st_ino, st2.st_mtime_ns))

    def test_changed_content_replaced_not_truncated(self):
        build.write_atomic(self.p, "old")
        fd = open(self.p, encoding="utf-8")   # «читатель», открывший файл до перезаписи
        self.addCleanup(fd.close)
        ino = os.stat(self.p).st_ino
        build.write_atomic(self.p, "new content")
        self.assertEqual(fd.read(), "old")    # in-place open('w') отдал бы читателю пустоту
        self.assertNotEqual(os.stat(self.p).st_ino, ino)
        with open(self.p, encoding="utf-8") as f:
            self.assertEqual(f.read(), "new content")
        self.assertEqual(os.listdir(self.d.name), ["index.html"])   # tmp не остаётся

    def test_build_uses_atomic_writes(self):
        src = open(os.path.join(ROOT, "build.py"), encoding="utf-8").read()
        body = src.split("def write_atomic", 1)[1].split("\ndef ", 1)[1]
        self.assertNotIn('open(out, "w"', body)
        self.assertNotIn('open(path, "w"', body)


if __name__ == "__main__":
    unittest.main()
