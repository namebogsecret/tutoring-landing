# -*- coding: utf-8 -*-
"""Блок «Свой недельный план» на /ege-physics/, /ege-math/, /ege-informatics/: ссылка на prep-plan с exam и utm, событие клика."""
import os, re, unittest
from urllib.parse import urlparse, parse_qs
import html as H_

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = {
    "ege-physics": ("physics.podlevskikh.com", "ege", "/plan-podgotovki"),
    "ege-math": ("exam.podlevskikh.com", "ege-math", "/plan"),
    # /ru/: без префикса python отдаёт английскую версию русскому читателю
    "oge-math": ("exam.podlevskikh.com", "oge-math", "/plan"),
    "oge-physics": ("physics.podlevskikh.com", "oge", "/plan-podgotovki"),
    "ege-informatics": ("python.podlevskikh.com", "ege-informatics", "/ru/ege-informatika/"),
}


def rd(p):
    with open(os.path.join(H, p), encoding="utf-8") as f:
        return f.read()


class TestWeeklyPlanBlock(unittest.TestCase):
    def test_block_in_src_and_build(self):
        for slug, (host, exam, path_) in CASES.items():
            for path in (f"src/{slug}.html", f"{slug}/index.html"):
                d = rd(path)
                self.assertEqual(d.count('id="svoy-plan"'), 1, path)
                m = re.search(r'<a[^>]*data-plan-src="%s"[^>]*href="([^"]+)"' % slug, d)
                self.assertIsNotNone(m, path)
                u = urlparse(H_.unescape(m.group(1)))
                q = parse_qs(u.query)
                self.assertEqual(u.netloc, host)
                self.assertEqual(u.path, path_)
                self.assertEqual(q["exam"], [exam])
                self.assertEqual(q["utm_source"], ["tutor"])
                self.assertEqual(q["utm_medium"], ["exam-page"])
                self.assertEqual(q["utm_campaign"], ["weekly-plan-" + slug])
                self.assertIn('href="#svoy-plan"', d)

    def test_no_stopwords(self):
        for slug in CASES:
            blk = re.search(r'id="svoy-plan">(.*?)</div>', rd(f"{slug}/index.html"), re.S).group(1)
            for w in ("Записаться", "Бесплатная диагностика", "Кипр", "I Can", "без обязательств"):
                self.assertNotIn(w, blk)

    def test_site_js_event(self):
        js = rd("assets/site.js")
        self.assertIn('name="plan-from-"+a.getAttribute("data-plan-src")', js)
        # ветка стоит раньше общей «out-<хост>», иначе событие ушло бы как /out-physics...
        self.assertLess(js.index("plan-from-"), js.index('path="/out-"'))


if __name__ == "__main__":
    unittest.main()
