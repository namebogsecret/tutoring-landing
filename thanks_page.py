# -*- coding: utf-8 -*-
"""S9 17.12.2026: страница «Заявка отправлена: что дальше» (/spasibo/) — единый путь после лида.

Форма заявки (#task-intake) работает через mailto: сервера, который подтвердил бы получение, нет. Поэтому страница
открывается ссылкой из формы после клика «Отправить по почте» / «Скопировать текст» (ссылка несёт exam, task, source
из закрытых списков) и честно говорит «письмо уйдёт, когда вы нажмёте "Отправить" в почтовой программе».
Данные: номера заданий и их число — из сводок КИМ 2027 на хабах (src/*.html, тот же словарь KIM в tests/test_s9_quiz.py);
срок ответа и 20-минутная диагностика — как в llms.txt и на странице репетитора. Страница noindex, вне sitemap и llms.txt.
Разметка блоков по экзаменам — здесь; показ нужного блока и «Программа по неделям» — assets/thanks.js (textContent, закрытые списки).
"""
URL = "/spasibo/"
LASTMOD = "2026-12-17"
FIPI_EGE = "https://fipi.ru/ege/demoversii-specifikacii-kodifikatory"
FIPI_OGE = "https://fipi.ru/oge/demoversii-specifikacii-kodifikatory"
# ключ экзамена → (название, число заданий демоверсии 2027, страница с «Программой по неделям», ссылка на демоверсию ФИПИ)
EXAMS = {
    "ege-physics": ("ЕГЭ по физике", 26, "/ege-physics/", FIPI_EGE),
    "ege-math": ("ЕГЭ по математике (профильный уровень)", 19, "/ege-math/", FIPI_EGE),
    "ege-informatics": ("ЕГЭ по информатике", 27, "/ege-informatics/", FIPI_EGE),
    "oge-physics": ("ОГЭ по физике", 22, "/oge-physics/", FIPI_OGE),
    "oge-math": ("ОГЭ по математике", 25, "/oge-math/", FIPI_OGE),
}


def exam_blocks():
    out = []
    for key, (name, n, page, fipi) in EXAMS.items():
        out.append(
            f'<div class="thanks-exam" data-exam="{key}" hidden>\n'
            f'        <h3>Подготовка к первому занятию: {name}</h3>\n'
            f'        <ul>\n'
            f'          <li>Решите демоверсию 2027 года (<a href="{fipi}" target="_blank" rel="noopener">ФИПИ</a>) без подсказок и отметьте номера заданий из {n}, в которых не уверены.</li>\n'
            f'          <li>Найдите 2–3 последние работы или пробный вариант с оценкой: на занятии посмотрим, где именно уходят баллы.</li>\n'
            f'          <li>Запишите цель по баллам и дату экзамена: от них строится план.</li>\n'
            f'        </ul>\n'
            f'        <p><a class="thanks-program" href="{page}#programma">Программа по неделям: {name}</a></p>\n'
            f'      </div>')
    return "\n      ".join(out)


# ---- мини-самодиагностика «5 вопросов» (S9 24.12): подсчёт в браузере, без отправок; ph-параметры exam/task/source ----
# вопрос про способ работы над ошибками для каждого экзамена; формулировки без фактов о КИМ сверх уже стоящих на хабах
QUIZ_Q4 = {
    "ege-physics": "Развёрнутое решение вы записываете целиком: закон, формулы, подстановка, проверка единиц?",
    "ege-math": "В развёрнутых заданиях вы обосновываете каждый шаг решения, а не только пишете ответ?",
    "ege-informatics": "Свой алгоритм или программу вы проверяете на примерах из условия и на крайних случаях?",
    "oge-physics": "Единицы вы переводите в СИ до подстановки в формулу?",
    "oge-math": "Ответ вы проверяете подстановкой или оценкой на здравый смысл?",
    "any": "Решение задачи вы записываете целиком, с пояснениями, а не только ответом?",
}
QUIZ_COMMON = (
    "Вы знаете, в каких номерах теряете больше всего баллов?",
    "После ошибки вы разбираете её причину (формула, вычисление, условие), а не только смотрите ответ?",
)
QUIZ_Q5 = "У вас есть цель по баллам и план на недели до экзамена?"
SRC_LABEL = {"physics": "тренажёра по физике", "exam": "сайта экзаменов", "calc": "калькуляторов", "python": "курса Python"}
TIERS = {
    "ok": "Опора есть: работайте по программе по неделям и сверяйтесь с вариантами. Если захотите сверить подход с репетитором, хватит 20 минут.",
    "mid": "Часть блоков держится на удаче или на спешке. На 20-минутной диагностике по вашим работам найдём, какие именно номера тянут баллы вниз.",
    "low": "Скорее всего, баллы уходят системно: план и разбор ошибок дадут больше, чем ещё один вариант. Обсудим на 20-минутной диагностике, с чего начать.",
}


def _task_pages():
    """Номера заданий, для которых на сайте есть посадочная /<exam>/zadanie-N/ (те же источники, что у build)."""
    import task_pages as tp
    out = {k: sorted(t["n"] for t in v) for k, v in tp.TASKS.items()}
    for k, v in tp.EGE_TASKS.items():
        out[k] = sorted(int(r["number"]) for r in v)
    return out


def _radios(name):
    return "".join(f'<label class="tq-opt"><input type="radio" name="{name}" value="{v}"> {t}</label>'
                   for v, t in ((0, "Да"), (1, "Не всегда"), (2, "Нет")))


def quiz_blocks():
    pages = _task_pages()
    out = []
    for key in list(EXAMS) + ["any"]:
        name, n = (EXAMS[key][0], EXAMS[key][1]) if key in EXAMS else ("экзамену", 0)
        q1 = (f"Демоверсию 2027 по {name.lower()} вы решали целиком, за время экзамена?" if key != "any"
              else "Демоверсию своего экзамена вы решали целиком, за время экзамена?")
        qs = [q1, QUIZ_COMMON[0], QUIZ_COMMON[1], QUIZ_Q4[key], QUIZ_Q5]
        li = []
        for i, q in enumerate(qs, 1):
            extra = ""
            if i == 1:   # при валидном task первый вопрос заменяется вопросом про это задание (thanks.js)
                li.append(f'<li class="tq-q tq-task" hidden><fieldset><legend>Задание №<span class="tq-n"></span>: вы решаете его верно и за отведённое время?</legend>'
                          f'{_radios("q1t")}</fieldset></li>')
            li.append(f'<li class="tq-q" data-q="{i}"><fieldset><legend>{q}</legend>{_radios("q%d" % i)}</fieldset></li>{extra}')
        tasks = ",".join(str(t) for t in pages.get(key, []))
        out.append(
            f'<section class="thanks-quiz" data-exam="{key}" data-n="{n}" data-tasks="{tasks}" hidden>\n'
            f'        <h2>Пока ждёте ответ: 5 вопросов</h2>\n'
            f'        <p class="tq-intro">Ответы считаются только в вашем браузере и никуда не отправляются.</p>\n'
            f'        <p class="tq-from" hidden></p>\n'
            f'        <form class="tq-form" onsubmit="return false"><ol class="tq-list">\n          ' + "\n          ".join(li) +
            f'\n        </ol><button type="button" class="btn btn-primary tq-go">Показать результат</button>'
            f'<p class="tq-err" hidden>Ответьте на все пять вопросов.</p></form>\n'
            f'        <div class="tq-result" hidden aria-live="polite" tabindex="-1">\n'
            + "".join(f'          <p class="tq-tier" data-tier="{t}" hidden>{txt}</p>\n' for t, txt in TIERS.items()) +
            f'          <p class="tq-tasklink" hidden><a href="#">Разбор задания</a></p>\n'
            f'          <p><a class="btn btn-primary tq-cta" data-cta="calendly" href="#">Обсудить результат на 20-минутной диагностике</a></p>\n'
            f'        </div>\n      </section>')
    return "\n      ".join(out)


def program_links():
    return "\n          ".join(f'<li><a href="{page}#programma">{name}</a></li>' for name, _n, page, _f in EXAMS.values())


def thanks_pages():
    from pages_registry import PROVIDER   # лениво: pages_registry импортирует этот модуль в конце
    return [{
        "url": URL, "lang": "ru", "body": "src/spasibo.html", "main": True, "noindex": True, "lastmod": LASTMOD,
        "title": "Заявка отправлена: что дальше | Репетитор по физике и математике",
        "desc": "Что будет после заявки: срок ответа, подготовка к первому занятию по вашему экзамену и программа подготовки по неделям.",
        "og_title": "Заявка отправлена: что дальше",
        "crumbs": [("Главная", "/"), ("Что дальше", None)],
        # единый узел Person на каждой странице сети (tests/test_entity.py); страница noindex, в выдачу не идёт
        "jsonld": [{"@context": "https://schema.org", "@type": "WebPage", "name": "Заявка отправлена: что дальше",
                    "url": "https://tutor.podlevskikh.com" + URL, "author": PROVIDER}],
    }]
