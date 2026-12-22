#!/usr/bin/env python3
"""funnel_report — воронка «клик к репетитору -> заявка» по источнику (physics/exam/calc/other/direct) и по странице/заданию. stdlib only.

Грамматика source_site, которую пишет assets/zayavka.js (<= 64 символов):
    source_site = "tutor/" + PAGE [+ "/t" + N]
    PAGE = data-exam секции (если из словаря EXAMS: ege-physics, ege-math, ege-math-base, ege-informatics, ege-russian, oge-physics, oge-math, oge-informatics),
           иначе первый сегмент location.pathname в [a-z0-9-] (пусто -> "home")
    N    = ?task= (1..99, только цифры), иначе utm_content вида zadanie-N / task-N; мусор -> без суффикса
Старые заявки имеют source_site == "tutor" (без страницы): page/task = None.

Источник заявки берётся из utm_source/utm_medium/utm_campaign (хранилище exam-base больше колонок не держит).
Клики — GoatCounter-события cta-to-tutor-* (строки [path, event, n7, n28], как в ~/воронка-репетитор/bin/cta-report).

Ввод: клики — --clicks-json FILE | env GOATCOUNTER_TOKEN (+ --gc-url) | read-only ssh к VPS-213 (sqlite mode=ro);
      заявки — --leads-json FILE | read-only ssh к БД контактов exam-base (email не читается, в отчёт не попадает).
Окно — закрытые сутки UTC: [end-7, end) и [end-28, end); --end YYYY-MM-DD, по умолчанию сегодня 00:00 UTC.
  funnel_report.py [--end D] [--clicks-json F] [--leads-json F] [--gc-url U] [--out F]
"""
import argparse, json, os, re, subprocess, sys, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

VPS = "root@213.239.156.43"
ORIGINS = ("physics", "exam", "calc", "other", "direct")
# метки событий -> источник (скопировано из cta-report: SITE_MARKS; physics — по префиксу хоста/метки)
CLICK_MARKS = (("cta-to-tutor-next-calc-", "calc"), ("cta-to-tutor-calc-", "calc"),
               ("cta-to-tutor-topic-page-exam-", "exam"), ("cta-to-tutor-next-exam-", "exam"),
               ("cta-to-tutor-stuck-exam-", "exam"), ("cta-to-tutor-physics-", "physics"),
               ("cta-to-tutor-next-physics-", "physics"))
HOST_ORIGIN = (("physics.podlevskikh.com", "physics"), ("exam.podlevskikh.com", "exam"),
               ("calculators.podlevskikh.com", "calc"), ("calc.podlevskikh.com", "calc"))
_BAD = re.compile(r"[\x00-\x20\x7f-\x9f\ud800-\udfff]")


def parse_source_site(s):
    """'tutor/ege-physics/t24' -> {"site":"tutor","page":"ege-physics","task":24}; чужое/битое не падает, page/task = None."""
    out = {"site": None, "page": None, "task": None}
    if not isinstance(s, str) or not s or len(s) > 64 or _BAD.search(s):
        return out
    parts = s.split("/")
    out["site"] = parts[0] or None
    if parts[0] != "tutor" or len(parts) < 2 or len(parts) > 3:
        return out
    if re.fullmatch(r"[a-z0-9-]+", parts[1]):
        out["page"] = parts[1]
        if len(parts) == 3:
            m = re.fullmatch(r"t([1-9][0-9]?)", parts[2])
            if m:
                out["task"] = int(m.group(1))
    return out


def classify_origin(utm_source, utm_medium=None, utm_campaign=None):
    """utm -> physics|exam|calc|other|direct. Пусто -> direct; битое (пробелы, управляющие, %-мусор, >100) -> other."""
    if utm_source is None or (isinstance(utm_source, str) and utm_source.strip() == ""):
        return "direct"
    if not isinstance(utm_source, str) or len(utm_source) > 100 or _BAD.search(utm_source):
        return "other"
    v = utm_source
    if "%" in v:
        try:
            v = urllib.parse.unquote(v, errors="strict")
        except (UnicodeDecodeError, ValueError):
            return "other"
        if "%" in v or _BAD.search(v):
            return "other"
    v = v.lower()
    if v in ("physics", "exam", "calc"):
        return v
    if v == "calculators":
        return "calc"
    for host, o in HOST_ORIGIN:
        if v == host:
            return o
    return "other"


def parse_click_path(path):
    """Путь GoatCounter-события -> {"origin","slug"} для cta-to-tutor-*; не cta (или мусор) -> None.
    Источник: префикс хоста (physics.podlevskikh.com/cta-...), иначе метка (calc/exam/physics), иначе other."""
    if not isinstance(path, str) or "cta-to-tutor" not in path:
        return None
    pos = path.rfind("cta-to-tutor")
    head, name = path[:pos].strip("/").lower(), path[pos:]
    if name == "cta-to-tutor":   # голая метка (общая кнопка «к репетитору» на physics/calc/…)
        name = "cta-to-tutor-"
    elif not name.startswith("cta-to-tutor-"):
        return None
    origin = None
    for mark, o in sorted(CLICK_MARKS, key=lambda m: -len(m[0])):
        if name.startswith(mark):
            origin = o
            name = name[len(mark):]
            break
    if origin is None:
        name = name[len("cta-to-tutor-"):]
    if head:
        host = head.split("/")[0]
        for h, o in HOST_ORIGIN:
            if host == h:
                origin = origin or o
    return {"origin": origin or "other", "slug": name}


def _int(x):
    return int(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def window(end):
    return end - timedelta(days=7), end - timedelta(days=28), end


def _ts(v):
    """ts заявки (ISO / epoch) -> aware datetime UTC или None."""
    try:
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return datetime.fromtimestamp(v, timezone.utc)
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00").replace(" ", "T"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None


# ph пути «справочник exam „задание N“ → tutor» (S9 21.12): заявки с exam.podlevskikh.com по экзамену заявки.
PH = {("exam", "ege-informatics"): "exam-inf", ("exam", "oge-math"): "oge-math"}


def lead_ph(origin, exam, subject):
    """(origin, exam, subject) заявки -> ph-метка или None. exam бывает «ege» (+subject) или сразу «ege-informatics»."""
    e = str(exam or "").strip().lower()
    s = str(subject or "").strip().lower()
    key = e if "-" in e else (e + "-" + s if e and s else "")
    return PH.get((origin, key))


def build_table(clicks, leads, end):
    """clicks: [[path,event,n7,n28],...]; leads: [{ts,source_site,utm_*},...]; end: date (не включается).
    -> {"origins": {o: {c7,c28,l7,l28,conv}}, "pages": {(page,task): [l7,l28]}}"""
    s7, s28, e = (datetime(d.year, d.month, d.day, tzinfo=timezone.utc) for d in window(end))
    t = {o: {"c7": 0, "c28": 0, "l7": 0, "l28": 0} for o in ORIGINS}
    for row in clicks or []:
        if not isinstance(row, (list, tuple)) or len(row) < 4:
            continue
        p = parse_click_path(row[0])
        n7, n28 = _int(row[2]), _int(row[3])
        if p and n7 is not None and n28 is not None:
            t[p["origin"]]["c7"] += n7
            t[p["origin"]]["c28"] += n28
    pages, phs = {}, {}
    cols = ("ts", "source_site", "exam", "subject", "utm_source", "utm_medium", "utm_campaign")
    for l in leads or []:
        if isinstance(l, (list, tuple)) and len(l) >= len(cols):
            l = dict(zip(cols, l))
        if not isinstance(l, dict):
            continue
        d = _ts(l.get("ts"))
        if d is None or not (s28 <= d < e):
            continue
        o = classify_origin(l.get("utm_source"), l.get("utm_medium"), l.get("utm_campaign"))
        ss = parse_source_site(l.get("source_site"))
        e7 = d >= s7
        t[o]["l28"] += 1
        t[o]["l7"] += e7
        ph = lead_ph(o, l.get("exam"), l.get("subject"))
        if ph:
            v = phs.setdefault(ph, [0, 0])
            v[0] += e7
            v[1] += 1
        pg = pages.setdefault((ss["page"], ss["task"]), [0, 0])
        pg[0] += e7
        pg[1] += 1
    for v in t.values():
        v["conv"] = "—" if not v["c28"] else "%.1f%%" % (100.0 * v["l28"] / v["c28"])
        v["conv7"] = "—" if not v["c7"] else "%.1f%%" % (100.0 * v["l7"] / v["c7"])
    return {"origins": t, "pages": pages, "ph": {k: phs.get(k, [0, 0]) for k in PH.values()}}


def render_md(table, end):
    s7, s28, e = window(end)
    L = ["# Воронка репетитора: клики -> заявки", "",
         f"Окно: закрытые сутки UTC, 7д [{s7}, {e}), 28д [{s28}, {e}). Клики — cta-to-tutor-* (GoatCounter), заявки — consent_events (source_site tutor*).", "",
         "| источник | клики 7д | клики 28д | заявки 7д | заявки 28д | конверсия 7д | конверсия 28д |", "|---|---:|---:|---:|---:|---:|---:|"]
    for o in ORIGINS:
        v = table["origins"][o]
        L.append(f"| {o} | {v['c7']} | {v['c28']} | {v['l7']} | {v['l28']} | {v['conv7']} | {v['conv']} |")
    L += ["", "Заявки со справочника exam «задание N» по ph:", "", "| ph | заявки 7д | заявки 28д |", "|---|---:|---:|"]
    for k, (a, b) in table.get("ph", {}).items():
        L.append(f"| {k} | {a} | {b} |")
    L += ["", "Заявки по странице и заданию:", "", "| страница | задание | заявки 7д | заявки 28д |", "|---|---|---:|---:|"]
    pages = table["pages"]
    if not pages:
        L.append("| — | — | 0 | 0 |")
    for (pg, task), (a, b) in sorted(pages.items(), key=lambda kv: (-kv[1][1], str(kv[0]))):
        L.append(f"| {pg or '— (без страницы)'} | {task if task is not None else '—'} | {a} | {b} |")
    return "\n".join(L) + "\n"


CLICKS_REMOTE = r'''
import sqlite3, json, sys
since7, since28, until = sys.argv[1:4]
db = sqlite3.connect("file:/opt/goatcounter/goatcounter.sqlite3?mode=ro", uri=True)
rows = db.execute("select p.path,p.event,sum(case when h.hour>=? then h.total else 0 end),sum(h.total) from hit_counts h join paths p using(path_id) where h.hour>=? and h.hour<? and p.path like '%cta-to-tutor%' group by 1,2", (since7, since28, until)).fetchall()
print(json.dumps(rows))
'''
LEADS_REMOTE = r'''
import sqlite3, json, os, re, subprocess
env = subprocess.run(["systemctl", "show", "exam-base", "-p", "Environment", "-p", "WorkingDirectory"], capture_output=True, text=True).stdout
m = re.search(r"CONTACTS_DB=(\S+)", env)
for ef in re.findall(r"EnvironmentFiles?=-?(\S+)", subprocess.run(["systemctl", "show", "exam-base", "-p", "EnvironmentFiles"], capture_output=True, text=True).stdout):
    if not m and os.path.exists(ef):
        m = re.search(r"^CONTACTS_DB=(\S+)", open(ef).read(), re.M)
w = re.search(r"WorkingDirectory=(\S+)", env)
p = m.group(1) if m else "contacts.db"
if not os.path.isabs(p):
    p = os.path.join(w.group(1) if w else "/opt/exam-base", p)
db = sqlite3.connect("file:" + p + "?mode=ro", uri=True)
cols = ("ts", "source_site", "exam", "subject", "utm_source", "utm_medium", "utm_campaign")
rows = db.execute("SELECT " + ",".join(cols) + " FROM consent_events WHERE source_site LIKE 'tutor%'").fetchall()
print(json.dumps([dict(zip(cols, r)) for r in rows]))
'''


def _ssh(script, args=()):
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", VPS, "python3 - " + " ".join(args)],
                       input=script, capture_output=True, text=True, timeout=120)
    if r.returncode:
        sys.exit("funnel_report: ssh: " + r.stderr[-300:])
    return json.loads(r.stdout)


def fetch_clicks_gc(url, token, end):
    """GoatCounter API /api/v0/stats/hits: события за 7д и 28д -> строки [path,event,n7,n28]."""
    s7, s28, e = window(end)

    def hits(start):
        q = urllib.parse.urlencode({"start": f"{start}T00:00:00Z", "end": f"{e}T00:00:00Z", "limit": 100})
        rq = urllib.request.Request(url.rstrip("/") + "/api/v0/stats/hits?" + q, headers={"Authorization": "Bearer " + token})
        with urllib.request.urlopen(rq, timeout=60) as r:
            return {h["path"]: h.get("count", 0) for h in json.load(r).get("hits", []) if h.get("event")}
    h7, h28 = hits(s7), hits(s28)
    return [[p, True, h7.get(p, 0), n] for p, n in h28.items()]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--end"); ap.add_argument("--clicks-json"); ap.add_argument("--leads-json")
    ap.add_argument("--gc-url", default="https://stats.podlevskikh.com"); ap.add_argument("--out")
    a = ap.parse_args(argv)
    now = datetime.now(timezone.utc).date()
    try:
        end = date.fromisoformat(a.end) if a.end else now
    except ValueError:
        sys.exit("funnel_report: --end должен быть YYYY-MM-DD")
    if end > now:
        sys.exit("funnel_report: --end позже сегодняшних суток UTC — окно не закрыто")
    if a.clicks_json:
        clicks = json.load(open(a.clicks_json, encoding="utf-8"))
        clicks = clicks.get("rows", []) if isinstance(clicks, dict) else clicks
    elif os.environ.get("GOATCOUNTER_TOKEN"):
        clicks = fetch_clicks_gc(a.gc_url, os.environ["GOATCOUNTER_TOKEN"], end)
    else:
        s7, s28, e = window(end)
        clicks = _ssh(CLICKS_REMOTE, [f"'{d} 00:00:00'" for d in (s7, s28, e)])
    if a.leads_json:
        leads = json.load(open(a.leads_json, encoding="utf-8"))
        leads = leads.get("rows", []) if isinstance(leads, dict) else leads
    else:
        leads = _ssh(LEADS_REMOTE)
    md = render_md(build_table(clicks, leads, end), end)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
    else:
        sys.stdout.write(md)


if __name__ == "__main__":
    main()
