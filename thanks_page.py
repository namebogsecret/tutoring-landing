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
