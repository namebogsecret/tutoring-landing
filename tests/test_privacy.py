"""/privacy/ существует, и у каждой формы, собирающей контакт, есть ссылка на неё (формы ищутся сканом)."""
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LINK = r'href="/privacy/(#en)?"'
FORM = re.compile(r"<form\b.*?</form>", re.S)
CONTACT = re.compile(r'type="(email|tel)"|id="z[vq]-consent"|data-mail=|name="(email|contact|phone)"')


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def pages():
    return [p for p in glob.glob(os.path.join(ROOT, "**", "*.html"), recursive=True)
            if os.sep + "node_modules" + os.sep not in p]


def test_privacy_page():
    html = read(os.path.join(ROOT, "privacy", "index.html"))
    assert 'id="en"' in html and "lessons@podlevskikh.com" in html
    assert "https://tutor.podlevskikh.com/privacy/" in read(os.path.join(ROOT, "sitemap.xml"))


def test_every_contact_form_links_privacy():
    checked, bad = 0, []
    for path in pages():
        html = read(path)
        for form in FORM.findall(html):
            if CONTACT.search(form):
                checked += 1
                if not re.search(LINK, form):
                    bad.append(os.path.relpath(path, ROOT))
        if any(CONTACT.search(f) for f in FORM.findall(html)) and "<footer" in html:
            if not re.search(LINK, html[html.index("<footer"):]):
                bad.append("footer: " + os.path.relpath(path, ROOT))
    assert checked > 50 and not bad, bad[:20]
