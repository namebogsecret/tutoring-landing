# -*- coding: utf-8 -*-
"""Посадочные «Репетитор по заданию N» для самых трудных заданий ЕГЭ (14 страниц).

Данные — только из снапшота data/task_landings.json (его собирает tools/sync_task_landings.py
из справочника exam через `git show origin/main:…`); build.py к exam-репо не обращается.
Страницы собирает build.py как остальные: task_pages() → словари для build_page.
"""
import html, json, os

from pages_registry import PERSON_REF

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(HERE, "data", "task_landings.json")
LASTMOD = "2026-12-15"
MAIL = "vladimir@podlevskikh.com"

# exam_id → (хаб, название экзамена, предмет для формы)
EXAMS = {
    "ege-physics":     ("/ege-physics/",     "ЕГЭ по физике",              "physics"),
    "ege-math":        ("/ege-math/",        "ЕГЭ по профильной математике", "math"),
    "ege-informatics": ("/ege-informatics/", "ЕГЭ по информатике",         "informatics"),
}


def _load():
    with open(SNAPSHOT, encoding="utf-8") as f:
        return json.load(f)


def _e(s):
    return html.escape(s, quote=False)


def _lc(s):
    return s[:1].lower() + s[1:]


def url_of(exam_id, n):
    return f"{EXAMS[exam_id][0]}zadanie-{n}/"


def _by_exam(data):
    out = {}
    for rec in data.values():
        out.setdefault(rec["exam_id"], []).append(rec)
    for lst in out.values():
        lst.sort(key=lambda r: r["number"])
    return out


def _balls(n):
    return f"{n} балл" if n == 1 else f"{n} балла"


def _faq(rec):
    n, exam = rec["number"], EXAMS[rec["exam_id"]][1]
    own = [
        (f"Сколько занятий нужно, чтобы научиться решать задание {n}?",
         f"Число занятий зависит от стартового уровня и срока до экзамена, поэтому называю его после входной диагностики, а не заранее. "
         f"На диагностике видно, какие шаги схемы решения задания {n} уже получаются, а какие нет."),
        (f"Можно ли заниматься только заданием {n}?",
         "Да. Можно взять только это задание: сначала смотрим, где именно теряются баллы, и строим занятия вокруг него. "
         "Если окажется, что причина в соседней теме, скажу об этом, а решение остаётся за вами."),
        ("Как проходят занятия и на каком языке?",
         f"Онлайн, один на один, по всему миру (GMT+2/+3), на русском или английском. "
         f"Начинаем с бесплатной 20-минутной диагностики: уровень, пробелы по теме и реалистичный план к {exam}."),
        (f"Сколько стоит подготовка к заданию {n}?",
         'Точную цену и план определяем на бесплатной диагностике; действующие пакеты описаны на странице '
         '<a href="/physics-tutor-online/">«Репетитор по физике онлайн»</a>.'),
    ]
    src = [(_e(f["q"]), _e(f["a"])) for f in rec.get("faq", []) if not f["q"].startswith("Где найти разбор")][:3]
    return own + src


def _how(rec):
    n = rec["number"]
    if rec.get("how_to_solve"):
        steps = "\n".join(f"        <li>{_e(s)}</li>" for s in rec["how_to_solve"])
        return (f'<p>Схема решения задания {n} — тема «{_e(_lc(rec["topic"]))}». Каждый шаг проговариваем на ваших задачах, '
                f'а не на готовых примерах:</p>\n      <ol>\n{steps}\n      </ol>')
    return (f'<p>Задание {n}: {_e(_lc(rec["topic"]))}. Что проверяет задание: {_e(_lc(rec["what_checked"]))} '
            f'Максимум за задание — {_balls(rec["max_score"])}.</p>\n'
            f'      <p>На занятии берём задачи этого типа, решаем по шагам и отдельно разбираем типичные ошибки из списка ниже: '
            f'где они возникают в решении и как их заметить до отправки ответа.</p>')


def _mistakes(rec):
    n = rec["number"]
    items = []
    for m in rec["mistakes"]:
        fix = f' <em>Как исправить:</em> {_e(m["fix"])}' if m.get("fix") else ""
        items.append(f"        <li>{_e(m['mistake'])}{fix}</li>")
    return (f'<section id="oshibki">\n      <h2>Типовые ошибки в задании {n}</h2>\n      <ul>\n' + "\n".join(items) +
            f'\n      </ul>\n      <p class="muted">Список ошибок и разбор — из справочника '
            f'<a href="{rec["attribution_url"]}" target="_blank" rel="noopener">exam.podlevskikh.com: задание {n}</a>; '
            f'условия сверены с материалами ФИПИ (<a href="{rec["source"]["url"]}" target="_blank" rel="noopener">{_e(rec["source"]["name"])}</a>).</p>\n'
            f'    </section>')


def _siblings(rec, recs):
    hub, name, _ = EXAMS[rec["exam_id"]]
    lis = "\n".join(
        f'        <li><a href="{url_of(rec["exam_id"], r["number"])}">Задание {r["number"]}: {_e(_lc(r["topic"]))}</a></li>'
        for r in recs if r["number"] != rec["number"])
    return (f'<h2 id="sosedi">Другие задания, по которым веду занятия</h2>\n      <ul>\n{lis}\n      </ul>\n'
            f'      <p><a href="{hub}">Вся подготовка: {name} →</a></p>')


def _form(rec):
    hub, name, subj = EXAMS[rec["exam_id"]]
    n = rec["number"]
    return f"""<div class="task-block" id="task-block">
        <h2>Разберём вашу задачу</h2>
        <p>Вставьте условие задачи по заданию {n} или тему, на которой застряли, и отправьте письмом: я отвечу разбором и скажу, с чего начать. Текст остаётся в вашем браузере, пока вы сами не отправите письмо.</p>
        <form class="task-intake" id="task-intake" data-mail="{MAIL}" data-exam="{rec['exam_id']}" data-subject="{subj}" data-task="{n}" hidden onsubmit="return false">
          <h3>Ваша задача</h3>
          <p class="muted" id="task-intro">Вставьте условие задачи: оно хранится только в вашем браузере, недолго, и никуда не отправляется, пока вы сами не отправите письмо.</p>
          <p><textarea name="task" rows="6" maxlength="2000" aria-label="Ваша задача"></textarea></p>
          <p class="task-actions"><a class="btn btn-primary" id="task-mail">Отправить по почте</a> <button type="button" class="btn" id="task-copy">Скопировать текст</button> <span class="muted" id="task-copied" role="status" aria-live="polite"></span></p>
          <p class="muted" id="task-long" role="status" hidden></p>
          <p class="muted" id="task-addr">Адрес для заявки: <strong>{MAIL}</strong>. Если почтовая программа не открылась, скопируйте текст и отправьте его на этот адрес со своей почты: ответ придёт на неё.</p>
        </form>
        <noscript><p>Без JavaScript форма не работает: напишите на <strong>{MAIL}</strong>.</p></noscript>
        <script src="/assets/ai-task-paste.js" defer></script>
      </div>"""


def _body(rec, recs):
    hub, name, _ = EXAMS[rec["exam_id"]]
    n = rec["number"]
    lead = (f"Владимир Подлевских проводит онлайн-занятия один на один по заданию {n} {name} (тема — {_e(_lc(rec['topic']))}). "
            f"На занятии разбираем схему решения и типичные ошибки, затем тренируем задачи этого типа и оформление ответа.")
    return f"""<!-- ===================== SUBHERO ===================== -->
<section class="subhero section" id="top">
  <div class="wrap">
    <p class="eyebrow reveal">{name} · задание {n}</p>
    <h1 class="reveal">Репетитор по заданию {n} {name}</h1>
    <p class="lead reveal">{lead}</p>
    <p class="reveal"><a class="btn btn-primary btn-lg tap44" href="#task-intake">Прислать задачу →</a></p>
  </div>
</section>

<section class="section">
  <div class="wrap article-grid">
    <div class="prose reveal">
      <h2 id="razbor">Как разбираем задание {n} на занятии</h2>
      {_how(rec)}

      {_mistakes(rec)}

      {_form(rec)}

      {_siblings(rec, recs)}
    </div>

    <aside class="article-aside reveal">
      <div class="toc">
        <div class="toc-lbl">На этой странице</div>
        <ol>
          <li><a href="#razbor">Как разбираем</a></li>
          <li><a href="#oshibki">Типовые ошибки</a></li>
          <li><a href="#task-block">Прислать задачу</a></li>
          <li><a href="#sosedi">Другие задания</a></li>
          <li><a href="#faq">Вопросы</a></li>
        </ol>
      </div>
      <div class="toc">
        <div class="toc-lbl">Формат занятий</div>
        <p style="font-size:14px;color:var(--muted);line-height:1.6;margin:0;">Онлайн, один на один. Язык: русский или английский. Онлайн по всему миру (GMT+2/+3).</p>
      </div>
    </aside>
  </div>
</section>

{{{{FAQ}}}}
"""


def task_pages():
    data = _load()
    groups = _by_exam(data)
    pages = []
    for exam_id, recs in groups.items():
        hub, name, _ = EXAMS[exam_id]
        for rec in recs:
            n = rec["number"]
            topic = _lc(rec["topic"])
            desc = (f"Репетитор по заданию {n} {name}: {topic}. Онлайн 1:1 с Владимиром Подлевских, выпускником физфака МГУ: "
                    f"схема решения, типовые ошибки, разбор вашей задачи.")
            pages.append({
                "url": url_of(exam_id, n), "lang": "ru", "body_html": _body(rec, recs),
                "no_cta": True, "lastmod": LASTMOD,
                "title": f"Репетитор по заданию {n} {name}: онлайн 1:1, разбор и ошибки",
                "desc": desc,
                "og_title": f"Репетитор по заданию {n} {name} — Владимир Подлевских",
                "crumbs": [("Главная", "/"), (name, hub), (f"Задание {n}", url_of(exam_id, n))],
                "jsonld": [{
                    "@context": "https://schema.org", "@type": "Service", "serviceType": "Online tutoring",
                    "name": f"Репетитор по заданию {n} {name} (онлайн, 1:1)", "description": desc,
                    "areaServed": "Worldwide", "provider": PERSON_REF}],
                "faq_heading": f"Задание {n}: частые вопросы",
                "faq": _faq(rec),
            })
    return pages


def hub_block(hub_url):
    """Компактный блок ссылок на посадочные по заданиям для хаба (/ege-physics/ и т.д.)."""
    groups = _by_exam(_load())
    for exam_id, recs in groups.items():
        if EXAMS[exam_id][0] != hub_url:
            continue
        lis = "\n".join(f'        <li><a href="{url_of(exam_id, r["number"])}">Задание {r["number"]}: {_e(_lc(r["topic"]))}</a></li>' for r in recs)
        return (f'<div id="po-zadaniyam">\n        <h2>Репетитор по конкретному заданию</h2>\n'
                f'        <p>Если застряли на одном задании, можно заниматься только им: схема решения, типичные ошибки, разбор вашей задачи.</p>\n'
                f'        <ul>\n{lis}\n        </ul>\n      </div>')
    return ""
