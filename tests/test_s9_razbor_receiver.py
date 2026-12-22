# -*- coding: utf-8 -*-
"""S9 22.12: страница-приёмник /razbor/ (razbor/index.html), статика по КОНТРАКТУ (тесты написаны до реализации).
Контракт: форма #zayavka (zayavka.js) со всеми экзаменами из EXAMS, ссылки на 8 посадочных, нейтральный выбор экзамена
без метки, в sitemap, источник заявки tutor/razbor[/tN] разбирается funnel_report. Браузерная часть — test_s9_razbor_receiver_e2e.py."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import funnel_report as fr  # noqa: E402

LANDINGS = ["/ege-math/", "/ege-math-baza/", "/ege-informatics/", "/ege-physics/", "/ege-russian/",
            "/oge-math/", "/oge-physics/", "/oge-informatics/"]
STOP = re.compile(r"без обязательств|бесплатн|преподавател|praxis|кипр|лимассол|nyberg|i can|₽|\$", re.I)


def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def page():
    return rd("razbor", "index.html")


def exams_from_js():
    js = rd("assets", "zayavka.js")
    body = re.search(r"var EXAMS = \{(.*?)\n  \};", js, re.S).group(1)
    return re.findall(r'^\s*"([a-z-]+)":\s*\{', body, re.M)


def test_page_exists_and_canonical():
    doc = page()
    assert "https://tutor.podlevskikh.com/razbor/" in doc
    assert re.search(r"<h1\b", doc)


def test_form_has_all_exams_from_zayavka_js():
    doc = page()
    keys = exams_from_js()
    assert len(keys) == 8
    assert doc.count('id="zayavka"') == 1 and doc.count('id="zayavka-form"') == 1
    assert "/assets/zayavka.js" in doc
    sel = re.search(r'<select[^>]*id="zv-exam".*?</select>', doc, re.S).group(0)
    assert re.findall(r'<option value="([a-z-]+)"', sel) == keys


def test_links_to_all_landings():
    doc = page()
    hrefs = set(re.findall(r'href="(/[a-z-]+/)(?:\?[^"]*)?"', doc))
    for p in LANDINGS:
        assert p in hrefs, p


def test_neutral_choice_and_card_markup_present():
    doc = page()
    assert 'id="razbor-card"' in doc          # карточка по метке (в разметке, скрыта без метки)
    assert 'id="razbor-choice"' in doc        # нейтральный выбор экзамена


def test_no_html_sinks_in_page_scripts():
    srcs = [page()] + [open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(ROOT, "assets", "razbor*.js"))]
    for s in srcs:
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            assert bad not in s, bad


def test_no_client_redirects():
    srcs = [page()] + [open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(ROOT, "assets", "razbor*.js"))]
    bad = re.compile(r"http-equiv=[\"']?refresh|location\.(replace|assign)\(|location\.href\s*=|history\.(replaceState|pushState)", re.I)
    for s in srcs:
        assert not bad.search(s)


def test_stop_words_visible_text():
    doc = re.sub(r"<(script|style)\b.*?</\1>", " ", page(), flags=re.S | re.I)
    txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", doc))
    assert not STOP.search(txt), STOP.search(txt).group(0)


def test_in_sitemap():
    assert "<loc>https://tutor.podlevskikh.com/razbor/</loc>" in rd("sitemap.xml")


def test_funnel_report_parses_razbor_source_site():
    assert fr.parse_source_site("tutor/razbor/t7") == {"site": "tutor", "page": "razbor", "task": 7}
    assert fr.parse_source_site("tutor/razbor") == {"site": "tutor", "page": "razbor", "task": None}
