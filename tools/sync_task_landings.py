#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Снапшот данных для посадочных «Репетитор по заданию N» → data/task_landings.json.

Читает справочник exam (репозиторий exam.podlevskikh.com) ТОЛЬКО через `git show origin/main:<path>`,
рабочее дерево чекаута не трогается. build.py читает лишь снапшот и к exam-репо не обращается.

  python3 tools/sync_task_landings.py --exam-repo /path/to/exam-checkout

Детерминирован: тот же origin/main → тот же файл байт в байт.
Задания 24/26/27 по информатике в zadanie/ нет — берутся из razbor/ege-inf-2027.json (tasks[]):
блок ошибок = единственная строка mistake, разбитая по « или » на два пункта (без выдумки).
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "task_landings.json")
EXAM_BASE = "https://exam.podlevskikh.com"

# (exam_id, [номера]) → источник: zadanie/ либо razbor/
ZADANIE = {"ege-physics": [24, 25, 26], "ege-math": [13, 14, 15, 16, 17, 18, 19], "ege-informatics": [25]}
SUBJECT = {"ege-physics": "physics", "ege-math": "math", "ege-informatics": "informatics"}
RAZBOR = {"ege-informatics": ("ege-inf-2027", [24, 26, 27])}


def show(repo, path):
    r = subprocess.run(["git", "-C", repo, "show", f"origin/main:{path}"], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def split_mistake(s):
    """«A или b.» → [«A.», «B.»]; без « или » — один пункт (потом отсечётся проверкой ≥2)."""
    s = s.strip()
    if " или " not in s:
        return [s]
    a, b = s.split(" или ", 1)
    a = a.strip().rstrip(".;,") + "."
    b = b.strip()
    b = b[:1].upper() + b[1:]
    return [a, b]


def from_zadanie(repo, exam, n):
    d = show(repo, f"server/zadanie/{exam}/{n}.json")
    assert d["exam_id"] == exam and d["number"] == n, (exam, n)
    return {
        "exam_id": exam, "hub": exam, "subject": SUBJECT[exam], "number": n, "topic": d["topic"],
        "answer_first": d.get("answer_first", ""),
        "how_to_solve": list(d.get("how_to_solve", [])),
        "mistakes": [{"mistake": m["mistake"], "fix": m.get("fix", "")} for m in d["mistakes"]],
        "faq": [{"q": f["q"], "a": f["a"]} for f in d.get("faq", [])],
        "source": {"name": d["source"]["name"], "url": d["source"]["url"]},
        "attribution_url": f"{EXAM_BASE}/zadanie/{exam}/{n}",
        "origin": "zadanie",
    }


def from_razbor(repo, exam, slug, n):
    d = show(repo, f"server/razbor/{slug}.json")
    assert d["exam_id"] == exam and d["slug"] == slug, slug
    t = next(t for t in d["tasks"] if t["number"] == n)
    return {
        "exam_id": exam, "hub": exam, "subject": SUBJECT[exam], "number": n, "topic": t["topic"],
        "what_checked": t["what_checked"], "max_score": t["max_score"],
        "mistakes": [{"mistake": m, "fix": ""} for m in split_mistake(t["mistake"])],
        "faq": [],
        "source": {"name": d["source"]["name"], "url": d["source"].get("page_url", "")},
        "attribution_url": f"{EXAM_BASE}/razbor/{slug}",
        "origin": "razbor",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam-repo", required=True)
    a = ap.parse_args()
    out = {}
    for exam, nums in ZADANIE.items():
        for n in nums:
            out[f"{exam}/{n}"] = from_zadanie(a.exam_repo, exam, n)
    for exam, (slug, nums) in RAZBOR.items():
        for n in nums:
            out[f"{exam}/{n}"] = from_razbor(a.exam_repo, exam, slug, n)
    for k, v in out.items():
        assert len(v["mistakes"]) >= 2, f"{k}: меньше 2 ошибок"
    out = dict(sorted(out.items(), key=lambda kv: (kv[1]["exam_id"], kv[1]["number"])))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")
    print(f"✓ {len(out)} записей → {os.path.relpath(OUT, HERE)}")


if __name__ == "__main__":
    sys.exit(main())
