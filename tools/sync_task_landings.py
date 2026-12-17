#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Снапшот данных для посадочных «Репетитор по заданию N ЕГЭ» → data/task_landings.json.

Читает справочник exam (репозиторий exam.podlevskikh.com) ТОЛЬКО через `git show origin/main:<path>`,
рабочее дерево чекаута не трогается. build.py читает лишь снапшот и к exam-репо не обращается.

  python3 tools/sync_task_landings.py --exam-repo ~/exam-topics

Детерминирован: тот же origin/main -> тот же файл байт в байт. Поля, которых нет в источнике, не выдумываются.
Код решений (example.code) и файлы данных (example.data) в снапшот не берутся: на посадочной их нет.
"""
import argparse, json, os, subprocess, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "task_landings.json")
EXAM_BASE = "https://exam.podlevskikh.com"

TASKS = {"ege-physics": range(21, 27), "ege-math": range(13, 20), "ege-informatics": range(19, 28)}


def show(repo, path):
    r = subprocess.run(["git", "-C", repo, "show", f"origin/main:{path}"], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def record(repo, exam, n):
    d = show(repo, f"server/zadanie/{exam}/{n}.json")
    assert d["exam_id"] == exam and d["number"] == n, (exam, n)
    ex = d["example"]
    return {
        "exam_id": exam, "number": n, "topic": d["topic"],
        "answer_first": d["answer_first"],
        "how_to_solve": list(d["how_to_solve"]),
        "example": {"problem": ex["problem"], "solution": list(ex["solution"]), "answer": ex["answer"]},
        "mistakes": [{"mistake": m["mistake"], "fix": m["fix"]} for m in d["mistakes"]],
        "prep_plan": list(d["prep_plan"]),
        "faq": [{"q": f["q"], "a": f["a"]} for f in d["faq"]],
        "source": {"name": d["source"]["name"], "url": d["source"]["url"], "checked": d["source"]["checked"]},
        "attribution_url": f"{EXAM_BASE}/zadanie/{exam}/{n}",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exam-repo", required=True)
    a = ap.parse_args()
    repo = os.path.expanduser(a.exam_repo)
    out = {f"{e}/{n}": record(repo, e, n) for e, rg in TASKS.items() for n in rg}
    for k, v in out.items():
        assert len(v["mistakes"]) >= 2 and v["faq"], f"{k}: мало данных"
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"ok: {len(out)} записей -> {os.path.relpath(OUT, HERE)}")


if __name__ == "__main__":
    sys.exit(main())
