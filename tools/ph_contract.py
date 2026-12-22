# -*- coding: utf-8 -*-
"""S9 22.12: сквозной контракт ph-меток «разобрать с репетитором» (exam, physics, python, calc) → приёмник tutor.

Чистая логика (без сети) + сбор по сети. Страницы берутся из sitemap.xml каждого сайта, поэтому НОВАЯ страница без
метки роняет проверку сама. CLI для ежедневного стража:  python3 tools/ph_contract.py --json
  → {"checked_pages": N, "links": M, "gaps": [{"site","page","problem"}, ...]}; код выхода 0 всегда (решает страж).
"""
import argparse
import concurrent.futures
import html
import html.parser
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TUTOR = "tutor.podlevskikh.com"
SITES = ("exam", "physics", "python", "calc")
SITEMAPS = {s: "https://%s.podlevskikh.com/sitemap.xml" % s for s in SITES}
EVENT_ATTRS = ("data-tp", "data-tp-place", "data-cta", "data-cta-own", "data-mt-tutor")
# normSource() приёмника: метка места → сайт (порядок важен, как в SRC_OF smoke_live)
SRC_OF = (("physics", "physics"), ("exam", "exam"), ("calc", "calc"), ("calculators", "calc"), ("python", "python"))
# предмет страницы по exam-key; значения зафиксированы по проду 22.12
SUBJECT_OF_KEY = {
    "ege-informatics": "informatics", "oge-informatics": "informatics",
    "ege-math": "math", "ege-math-base": "math", "oge-math": "math",
    "ege-physics": "physics", "oge-physics": "physics",
    "ege-russian": "russian", "oge-russian": "russian",
}
VALID_EXAMS = ("ege", "oge")
UA = "Mozilla/5.0"
LANDING_RE = re.compile(r"^/(ege|oge)-[a-z0-9-]+/?$")


# ---------- чистая логика ----------
class _Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        d = {k: (v or "") for k, v in attrs}
        href = html.unescape(d.get("href", "")).strip()
        host = urllib.parse.urlsplit(href).netloc.lower()
        if host == TUTOR or host.endswith("." + TUTOR):
            self.links.append({"href": href, "attrs": d})


def parse_tutor_links(page_html):
    p = _Links()
    p.feed(page_html)
    return p.links


def qs(url):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    return {k: v[0] for k, v in q.items()}


def norm_source(url):
    """Сайт-источник так, как его прочтёт приёмник (source важнее utm_source) или None."""
    q = qs(url)
    for raw in (q.get("source", ""), q.get("utm_source", "")):
        v = raw.strip().lower()
        for key, site in SRC_OF:
            if key in v:
                return site
    return None


def has_event_attr(link):
    return any(a in link["attrs"] for a in EVENT_ATTRS)


def page_expect(site, url):
    """(exam, subject, task) ожидаемые для страницы-задания или None, если страница не задание.
    Неизвестный exam-key → ('?', key, N)."""
    path = urllib.parse.urlsplit(url).path
    if site == "exam":
        m = re.match(r"^/zadanie/([a-z0-9-]+)/(\d+)/?$", path)
        if not m:
            return None
        key, n = m.group(1), int(m.group(2))
        if key not in SUBJECT_OF_KEY:
            return ("?", key, n)
        return (key.split("-")[0], SUBJECT_OF_KEY[key], n)
    if site == "physics":
        m = re.match(r"^/zadanie-(\d+)-(ege|oge)-po-fizike/?$", path)
        return (m.group(2), "physics", int(m.group(1))) if m else None
    if site == "python":
        m = re.match(r"^(?:/ru)?/ege-informatika/zadanie-(\d+)/?$", path)
        return ("ege", "informatics", int(m.group(1))) if m else None
    return None


DATA_TP_RE = re.compile(r"^(physics|exam|calc|python)-(ege|oge)-[a-z]+-[a-z0-9-]+$")
KNOWN_SUBJECTS = set(SUBJECT_OF_KEY.values())


def is_brand_link(href):
    """Голая ссылка на tutor без query (логотип/бренд) — не ph-метка."""
    sp = urllib.parse.urlsplit(href)
    return sp.path in ("", "/") and not sp.query


def check_link(site, link):
    """Правила «ВСЕ ссылки». -> (fails, warns); warns = список кодов warning."""
    href, q, fails, warns = link["href"], qs(link["href"]), [], []
    if is_brand_link(href):
        return fails, ["brand_links"]
    if norm_source(href) is None:
        fails.append("ссылка без источника (source/utm_source): %s" % href)
    if "task" in q:  # метка задания: строгая валидация
        if q.get("exam") not in VALID_EXAMS:
            fails.append("exam отсутствует/невалиден (%r): %s" % (q.get("exam"), href))
        if q.get("subject") not in KNOWN_SUBJECTS:
            fails.append("subject отсутствует/не из словаря (%r): %s" % (q.get("subject"), href))
        t = q["task"]
        if not (t.isdigit() and 1 <= int(t) <= 40):
            fails.append("task не целое 1..40 (%r): %s" % (t, href))
        tp = link["attrs"].get("data-tp")
        if tp is not None and not DATA_TP_RE.match(tp) and not (site == "python" and link["attrs"].get("data-tp-place")):
            fails.append("формат data-tp (%r не соответствует %s): %s" % (tp, DATA_TP_RE.pattern, href))
    elif "exam" in q and q["exam"] not in VALID_EXAMS:
        warns.append("entry_exam_nonstd")
    path = urllib.parse.urlsplit(href).path
    lm = LANDING_RE.match(path)
    if lm and q.get("exam") in VALID_EXAMS and q["exam"] != lm.group(1):
        # S9 22.12: ОГЭ-метка на ЕГЭ-лендинге (calc ОГЭ-инф → /ege-informatics/) — человек попадает не к своему экзамену
        fails.append("экзамен лендинга %s ≠ exam=%s: %s" % (path, q["exam"], href))
    if site == "calc" and lm:
        miss = [k for k in ("exam", "subject") if not q.get(k)]
        if norm_source(href) is None:
            miss.append("source")
        if miss:
            fails.append("ссылка на экзаменный лендинг %s без %s: %s" % (path, "+".join(miss), href))
    return fails, warns


def check_page(site, url, links):
    """Все проблемы одной страницы (без сети) -> (fails, warns)."""
    gaps, warns = [], []
    for l in links:
        f, w = check_link(site, l)
        gaps += f
        warns += w
    exp = page_expect(site, url)
    if exp is None:
        return gaps, warns
    exam, subject, n = exp
    if exam == "?":
        return gaps + ["новый экзамен без словаря: ключ %r — добавить в SUBJECT_OF_KEY" % subject], warns
    good = []
    for l in links:
        q = qs(l["href"])
        if q.get("exam") == exam and q.get("subject") == subject and q.get("task") == str(n) and norm_source(l["href"]) == site:
            good.append(l)
    if not good:
        near = [l["href"] for l in links if "task" in qs(l["href"])]
        gaps.append("нет ссылки на tutor с exam=%s subject=%s task=%d source=%s%s" % (
            exam, subject, n, site, " (есть другие: %s)" % near[:2] if near else ""))
    elif not any(has_event_attr(l) for l in good):
        gaps.append("ph-ссылка без data-атрибута события (%s): клик не попадёт в ph-путь" % "/".join(EVENT_ATTRS))
    return gaps, warns


def check_sitemap_coverage(site, pages_urls):
    """Сайт обязан иметь страницы-задания (кроме calc) — иначе парсер sitemap сломан/путь переехал."""
    if site == "calc":
        return []
    n = sum(1 for u in pages_urls if page_expect(site, u))
    return [] if n else ["в sitemap нет ни одной страницы-задания — путь переехал или sitemap пуст"]


def check_landing(page_html):
    return 'id="task-intake"' in page_html or "id='task-intake'" in page_html


def parse_sitemap(xml):
    return [html.unescape(u).strip() for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml)]


def gap(site, page, problem):
    return {"site": site, "page": page, "problem": problem}


def format_gaps(gaps):
    return "\n".join("%s · %s · %s" % (g["site"], g["page"], g["problem"]) for g in gaps)


# ---------- сеть ----------
import threading
# python.podlevskikh.com отдаёт 429 при >2-3 параллельных запросах — ограничиваем число одновременных на хост
_HOST_LIMIT = {"python.podlevskikh.com": 2}
_SEMS = {h: threading.BoundedSemaphore(n) for h, n in _HOST_LIMIT.items()}


def fetch(url, timeout=20):
    sem = _SEMS.get(urllib.parse.urlsplit(url).netloc)
    if sem is None:
        return _fetch(url, timeout)
    with sem:
        return _fetch(url, timeout)


def _fetch(url, timeout=20):
    """(status, final_url, text) c ретраем (1 раз на сбой, до 3 на 429); ошибка сети → (0, url, '')."""
    last = (0, url, "")
    for attempt in (0, 1, 2, 3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.geturl(), r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = (e.code, url, "")
            if e.code < 500 and e.code != 429:
                return last
            if e.code == 429:  # rate limit хоста: ждём подольше (ретрай 1 раз + бэкофф на 429)
                time.sleep(3 * (attempt + 1))
                continue
        except Exception:
            last = (0, url, "")
            if attempt >= 1:
                break
        time.sleep(0.5)
    return last


def collect(workers=8, sites=SITES):
    """Полный прогон. → {checked_pages, links, gaps}."""
    gaps, checked, nlinks = [], 0, 0
    warn = {"brand_links": 0, "entry_exam_nonstd": 0, "fetch_skipped": []}
    total = {}
    with concurrent.futures.ThreadPoolExecutor(workers) as ex:
        site_pages = {}
        for s in sites:
            st, _, xml = fetch(SITEMAPS[s])
            if st != 200:
                gaps.append(gap(s, SITEMAPS[s], "sitemap недоступен (HTTP %s)" % st))
                continue
            site_pages[s] = sorted(set(parse_sitemap(xml)))
            total[s] = len(site_pages[s])
            gaps += [gap(s, SITEMAPS[s], p) for p in check_sitemap_coverage(s, site_pages[s])]
        jobs = {ex.submit(fetch, u): (s, u) for s, us in site_pages.items() for u in us}
        landings = {}
        for f in concurrent.futures.as_completed(jobs):
            s, u = jobs[f]
            st, _, body = f.result()
            if st in (0, 429) or st >= 500:  # инфраструктурный шум, не контракт
                warn["fetch_skipped"].append(u)
                continue
            if st != 200:
                gaps.append(gap(s, u, "страница недоступна (HTTP %s)" % st))
                continue
            checked += 1
            links = parse_tutor_links(body)
            nlinks += len(links)
            f, w = check_page(s, u, links)
            gaps += [gap(s, u, p) for p in f]
            warn["brand_links"] += w.count("brand_links")
            warn["entry_exam_nonstd"] += w.count("entry_exam_nonstd")
            for l in links:
                if "task" in qs(l["href"]):
                    sp = urllib.parse.urlsplit(l["href"])
                    landings.setdefault(sp.path or "/", (l["href"], s, u))
        for s, n in total.items():
            sk = [u for u in warn["fetch_skipped"] if u in set(site_pages[s])]
            if n and len(sk) / n > 0.10:
                gaps.append(gap(s, SITEMAPS[s], "покрытие: пропущено %d из %d страниц (>10%%)" % (len(sk), n)))
        lj = {ex.submit(fetch, h): (path, h, s, u) for path, (h, s, u) in landings.items()}
        for f in concurrent.futures.as_completed(lj):
            path, h, s, u = lj[f]
            st, _, body = f.result()
            if st != 200:
                gaps.append(gap("tutor", path, "приёмник: HTTP %s (ссылка с %s)" % (st, u)))
            elif not check_landing(body):
                gaps.append(gap("tutor", path, "приёмник без блока #task-intake (ссылка с %s %s)" % (s, u)))
    gaps.sort(key=lambda g: (g["site"], g["page"], g["problem"]))
    warn["fetch_skipped"].sort()
    return {"checked_pages": checked, "links": nlinks, "gaps": gaps, "warnings": warn}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="печатать JSON")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    res = collect(a.workers)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print("страниц %d, ссылок %d, пробелов %d" % (res["checked_pages"], res["links"], len(res["gaps"])))
        w = res["warnings"]
        print("warnings: brand_links=%d entry_exam_nonstd=%d fetch_skipped=%d" % (
            w["brand_links"], w["entry_exam_nonstd"], len(w["fetch_skipped"])))
        print(format_gaps(res["gaps"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
