# -*- coding: utf-8 -*-
"""S9 22.12: сквозной контракт ph-меток «разобрать с репетитором» по сайтам exam/physics/python/calc → приёмник tutor.

(а) TestPhContractLogic — оффлайн-юниты логики tools/ph_contract.py на HTML-фикстурах (идут в `make test`/dev-gate).
(б) TestPhContractLive — ИСЧЕРПЫВАЮЩИЙ живой прогон по sitemap'ам (HTTP-only, ~1-3 мин, ~750 страниц). НЕ гоняется по
    умолчанию (сетевые флаки не должны ронять гейт): включение  TUTOR_PH_CONTRACT_LIVE=1.  Запуск:
      TUTOR_PH_CONTRACT_LIVE=1 python3 -m pytest -q tests/test_ph_contract_all_sites.py -k Live
    Падает сводным списком «сайт · страница · что не так» (не на первой ошибке). Нет DNS → SKIP.
    Для стража без pytest: python3 tools/ph_contract.py --json"""
import os
import socket
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import ph_contract as pc  # noqa: E402

T = "https://tutor.podlevskikh.com/"


def a(qs, attrs='data-cta="x"'):
    return '<a href="%s?%s" %s>t</a>' % (T, qs.replace("&", "&amp;"), attrs)


GOOD = a("exam=ege&subject=informatics&task=13&source=exam&utm_source=exam.podlevskikh.com")
EXAM13 = "https://exam.podlevskikh.com/zadanie/ege-informatics/13"


class TestPhContractLogic(unittest.TestCase):
    def gaps(self, site, url, html):
        return pc.check_page(site, url, pc.parse_tutor_links(html))[0]

    def test_ok(self):
        self.assertEqual(self.gaps("exam", EXAM13, GOOD), [])

    def test_amp_unescaped_and_external_ignored(self):
        links = pc.parse_tutor_links(GOOD + '<a href="https://example.com/?task=1">x</a>')
        self.assertEqual(len(links), 1)
        self.assertEqual(pc.qs(links[0]["href"])["task"], "13")

    def test_missing_event_attr(self):
        g = self.gaps("exam", EXAM13, GOOD.replace(' data-cta="x"', ""))
        self.assertTrue(any("data-атрибута" in x for x in g), g)

    def test_each_event_attr_accepted(self):
        for at in pc.EVENT_ATTRS:
            self.assertEqual(self.gaps("exam", EXAM13, a("exam=ege&subject=informatics&task=13&source=exam", at + ('="exam-ege-inf-zadanie"' if at == "data-tp" else '="v"'))), [])

    def test_task_mismatch(self):
        g = self.gaps("exam", EXAM13, a("exam=ege&subject=informatics&task=14&source=exam"))
        self.assertTrue(any("нет ссылки" in x for x in g), g)

    def test_subject_and_exam_mismatch(self):
        self.assertTrue(self.gaps("exam", EXAM13, a("exam=oge&subject=informatics&task=13&source=exam")))
        self.assertTrue(self.gaps("exam", EXAM13, a("exam=ege&subject=math&task=13&source=exam")))

    def test_unknown_exam_key(self):
        g = self.gaps("exam", "https://exam.podlevskikh.com/zadanie/ege-chemistry/3", GOOD)
        self.assertTrue(any("новый экзамен без словаря" in x for x in g), g)

    def test_no_source(self):
        g = self.gaps("exam", EXAM13, GOOD + '<a href="%s?utm_medium=x">l</a>' % T)
        self.assertTrue(any("без источника" in x for x in g), g)

    def test_brand_link_is_warning_not_fail(self):
        for h in ("https://tutor.podlevskikh.com", "https://tutor.podlevskikh.com/"):
            f, w = pc.check_page("exam", EXAM13, pc.parse_tutor_links(GOOD + '<a href="%s">b</a>' % h))
            self.assertEqual((f, w), ([], ["brand_links"]))

    def test_entry_exam_nonstd_is_warning_but_task_exam_strict(self):
        f, w = pc.check_link("physics", {"href": T + "?subject=physics&exam=ege-oge&source=physics-home", "attrs": {}})
        self.assertEqual((f, w), ([], ["entry_exam_nonstd"]))
        f, w = pc.check_link("physics", {"href": T + "?subject=physics&exam=ege-oge&task=3&source=physics", "attrs": {}})
        self.assertTrue(f)
        f, w = pc.check_link("exam", {"href": T + "?exam=ege&subject=chem&task=3&source=exam", "attrs": {}})
        self.assertTrue(any("subject" in x for x in f), f)

    def test_data_tp_format(self):
        q = "exam=ege&subject=informatics&task=13&source=exam"
        ok = pc.check_link("exam", {"href": T + "?" + q, "attrs": {"data-tp": "exam-ege-inf-zadanie"}})
        self.assertEqual(ok[0], [])
        bad = pc.check_link("exam", {"href": T + "?" + q, "attrs": {"data-tp": "Header_CTA"}})
        self.assertTrue(any("формат data-tp" in x for x in bad[0]), bad)
        py = pc.check_link("python", {"href": T + "?exam=ege&subject=informatics&task=2&source=python",
                                      "attrs": {"data-tp": "weird", "data-tp-place": "stuck"}})
        self.assertEqual(py[0], [])
        nodata = pc.check_link("exam", {"href": T + "?" + q, "attrs": {"data-cta": "x"}})
        self.assertEqual(nodata[0], [])

    def test_source_normalisation(self):
        self.assertEqual(pc.norm_source(T + "?source=calc.podlevskikh.com"), "calc")
        self.assertEqual(pc.norm_source(T + "?utm_source=python.podlevskikh.com"), "python")
        self.assertEqual(pc.norm_source(T + "?source=physics-home"), "physics")
        self.assertIsNone(pc.norm_source(T + "?utm_medium=next-step"))

    def test_source_must_match_site(self):
        g = self.gaps("exam", EXAM13, a("exam=ege&subject=informatics&task=13&source=physics"))
        self.assertTrue(g)

    def test_task_range_and_exam_combo(self):
        self.assertTrue(pc.check_link("exam", {"href": T + "?exam=ege&subject=math&task=99&source=exam", "attrs": {}})[0])
        self.assertTrue(pc.check_link("physics", {"href": T + "?exam=ege-oge&subject=physics&task=1&source=physics", "attrs": {}})[0])
        self.assertFalse(pc.check_link("exam", {"href": T + "?exam=ege&subject=math&task=40&source=exam", "attrs": {}})[0])

    def test_landing_exam_must_match_mark_exam(self):
        bad = {"href": T + "ege-informatics/?exam=oge&subject=informatics&source=calc", "attrs": {}}
        self.assertTrue(any("экзамен лендинга" in x for x in pc.check_link("calc", bad)[0]))
        ok = {"href": T + "oge-informatics/?exam=oge&subject=informatics&source=calc", "attrs": {}}
        self.assertEqual(pc.check_link("calc", ok)[0], [])

    def test_calc_landing_needs_exam_subject_source(self):
        bad = {"href": T + "ege-physics/?utm_source=calc.podlevskikh.com&utm_medium=next-step", "attrs": {}}
        self.assertTrue(any("лендинг" in x for x in pc.check_link("calc", bad)[0]))
        ok = {"href": T + "ege-physics/?exam=ege&subject=physics&source=calc", "attrs": {}}
        self.assertEqual(pc.check_link("calc", ok)[0], [])

    def test_page_expect(self):
        self.assertEqual(pc.page_expect("physics", "https://physics.podlevskikh.com/zadanie-3-oge-po-fizike"), ("oge", "physics", 3))
        self.assertEqual(pc.page_expect("python", "https://python.podlevskikh.com/ru/ege-informatika/zadanie-2/"), ("ege", "informatics", 2))
        self.assertEqual(pc.page_expect("exam", "https://exam.podlevskikh.com/zadanie/ege-math-base/7"), ("ege", "math", 7))
        self.assertIsNone(pc.page_expect("calc", "https://calc.podlevskikh.com/"))

    def test_new_page_without_link_fails(self):
        g = self.gaps("physics", "https://physics.podlevskikh.com/zadanie-9-ege-po-fizike", "<html>нет ссылок</html>")
        self.assertTrue(any("нет ссылки" in x for x in g), g)

    def test_landing_intake(self):
        self.assertTrue(pc.check_landing('<form id="task-intake">'))
        self.assertFalse(pc.check_landing("<form id='lead'>"))

    def test_sitemap_parse_and_coverage(self):
        xml = "<urlset><url><loc>https://a/zadanie/ege-math/1</loc></url><url><loc> https://a/x?a=1&amp;b=2 </loc></url></urlset>"
        self.assertEqual(pc.parse_sitemap(xml), ["https://a/zadanie/ege-math/1", "https://a/x?a=1&b=2"])
        self.assertTrue(pc.check_sitemap_coverage("exam", ["https://exam.podlevskikh.com/"]))
        self.assertEqual(pc.check_sitemap_coverage("calc", []), [])

    def test_fetch_skipped_and_coverage(self):
        orig = pc.fetch
        site_xml = "".join("<loc>https://exam.podlevskikh.com/p%d</loc>" % i for i in range(10))

        def mk(bad):
            def f(url, timeout=20):
                if url.endswith("sitemap.xml"):
                    return 200, url, site_xml
                n = int(url.rsplit("p", 1)[1])
                return (429, url, "") if n < bad else (200, url, "<html></html>")
            return f
        try:
            pc.fetch = mk(1)  # 1 из 10 = 10% — не больше порога
            r = pc.collect(2, sites=("exam",))
            self.assertEqual(len(r["warnings"]["fetch_skipped"]), 1)
            self.assertFalse([g for g in r["gaps"] if "покрытие" in g["problem"]])
            pc.fetch = mk(2)  # 20% — FAIL покрытие
            r = pc.collect(2, sites=("exam",))
            self.assertTrue([g for g in r["gaps"] if "покрытие" in g["problem"]])
        finally:
            pc.fetch = orig

    def test_format_gaps(self):
        self.assertEqual(pc.format_gaps([pc.gap("exam", "u", "p")]), "exam · u · p")


def _online():
    try:
        socket.getaddrinfo(pc.TUTOR, 443)
        return True
    except OSError:
        return False


class TestPhContractLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.environ.get("TUTOR_PH_CONTRACT_LIVE") != "1" or os.environ.get("TUTOR_LIVE_SMOKE") == "0":
            raise unittest.SkipTest("живой контракт выключен: TUTOR_PH_CONTRACT_LIVE=1 включает")
        if not _online():
            raise unittest.SkipTest("нет DNS/сети")

    def test_all_sites(self):
        res = pc.collect()
        self.assertGreater(res["checked_pages"], 100, "sitemap'ы почти пусты — сбор сломан")
        self.assertEqual(res["gaps"], [], "\nпробелов %d (страниц %d, ссылок %d):\n%s" % (
            len(res["gaps"]), res["checked_pages"], res["links"], pc.format_gaps(res["gaps"])))


if __name__ == "__main__":
    unittest.main()
