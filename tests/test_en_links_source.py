# -*- coding: utf-8 -*-
"""EN-страницы (кроме /answers/): футер и «Method» ведут на существующие английские URL; метка источника у заявки."""
import glob, os, re, shutil, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def target(url):
    path, _, anchor = url.replace("https://tutor.podlevskikh.com", "").partition("#")
    rel = path.split("?")[0].lstrip("/")
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return rel, anchor


class TestEnLinks(unittest.TestCase):
    def assert_english(self, url, where):
        rel, anchor = target(url)
        self.assertTrue(os.path.exists(os.path.join(ROOT, rel)), (where, url))
        html = read(rel)
        self.assertRegex(html, r'<html[^>]*lang="en', (where, url))
        if anchor:
            self.assertIn('id="%s"' % anchor, html, (where, url))

    def test_footer_and_method(self):
        seen = 0
        for f in glob.glob("**/*.html", root_dir=ROOT, recursive=True):
            html = read(f)
            if f.startswith(("answers" + os.sep, "src" + os.sep)) or not re.search(r'<html[^>]*lang="en', html):
                continue
            for foot in re.findall(r"<footer.*?</footer>", html, re.S):
                # исключение: подписанная колонка «На русском» на главной (hreflang="ru")
                foot = re.sub(r'<a lang="ru" hreflang="ru"[^>]*>', "", foot) if f == "index.html" else foot
                for url in re.findall(r'href="(/[^"]*)"', foot):
                    seen += 1
                    self.assert_english(url, f)
            for url in re.findall(r'<a href="([^"]*)">Method</a>', html):
                if f == "index.html":
                    url = "/" + url
                else:
                    self.assertEqual(url, "/en/physics-tutor-online/#kak", f)
                self.assert_english(url, f)
        self.assertGreater(seen, 20)

    def test_start_block_en_urls(self):
        js = read("assets/start-block.js")
        urls = []
        for block in re.findall(r"\n    en: \{\n(.*?)\n    \}", js, re.S):
            urls += re.findall(r'(?:tutorUrl|url): "([^"]+)"', block)
        self.assertGreaterEqual(len(urls), 5)
        for u in urls:
            self.assert_english(u, "start-block.js")

    @unittest.skipUnless(shutil.which("node"), "нет node")
    def test_node(self):
        r = subprocess.run(["node", "--test", os.path.join(ROOT, "tests", "js", "intake_source.test.js")],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
