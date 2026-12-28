"""/privacy/ существует, и у каждой формы, собирающей контакт, есть ссылка на неё (формы ищутся сканом)."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LINKS = {"ru": 'href="/privacy/"', "en": 'href="/en/privacy/"'}
FORM = re.compile(r"<form\b.*?</form>", re.S)
CONTACT = re.compile(r'type="(email|tel)"|id="z[vq]-consent"|data-mail=|name="(email|contact|phone)"')


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def pages():
    return [p for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)
            if os.sep + "node_modules" + os.sep not in p]


def lang_of(html):
    m = re.search(r'<html[^>]*\blang="(ru|en)', html)
    return m and m.group(1)


def test_privacy_page():
    sitemap = read(os.path.join(ROOT, "sitemap.xml"))
    for lang, rel in (("ru", "privacy/"), ("en", "en/privacy/")):
        html = read(os.path.join(ROOT, rel, "index.html"))
        assert lang_of(html) == lang and "lessons@podlevskikh.com" in html
        assert "<loc>https://tutor.podlevskikh.com/%s</loc>" % rel in sitemap
        assert '"@type": "Person"' in html


def test_every_contact_form_links_privacy():
    checked, bad = 0, []
    for path in pages():
        html = read(path)
        forms = [f for f in FORM.findall(html) if CONTACT.search(f)]
        if not forms:
            continue
        lang = lang_of(html)
        # у фрагментов src/ нет <html lang> — для них годится любая из двух политик
        links = [LINKS[lang]] if lang else list(LINKS.values())
        for form in forms:
            checked += 1
            if not any(x in form for x in links):
                bad.append(os.path.relpath(path, ROOT))
        if "<footer" in html and not any(x in html[html.index("<footer"):] for x in links):
            bad.append("footer: " + os.path.relpath(path, ROOT))
    assert checked > 50 and not bad, bad[:20]
