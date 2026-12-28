# -*- coding: utf-8 -*-
"""Заявка с первого экрана (#fs-lead): один блок сразу после <h1> на главной, шести экзаменах и EN-страницах экзаменов.
Страницы из src/*.html берут его плейсхолдером {{FIRST_SCREEN}} (build.py); index.html ведётся руками и содержит
ровно first_screen("home"). Внутри блока нет тега <p>: Answer-First читает первый <p> после h1.
Поведение — assets/zayavka.js, вид — assets/site.css (раздел FIRST SCREEN)."""

RU_PAGES = ("ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics")
EN_PAGES = ("home", "en-praxis", "ib-physics-tutor", "ap-physics-tutor", "igcse-physics-0625",
            "a-level-physics-tutor")

# порядок, ключи и подписи — как EXAMS в assets/zayavka.js
EXAMS = (
    ("ege-physics", "ЕГЭ физика"),
    ("ege-math", "ЕГЭ математика (профиль)"),
    ("ege-informatics", "ЕГЭ информатика"),
    ("oge-physics", "ОГЭ физика"),
    ("oge-math", "ОГЭ математика"),
    ("oge-informatics", "ОГЭ информатика"),
)

# Тексты "ru" и "exam" повторены в RU_FORM (assets/zayavka.js): им скрипт переводит форму главной для пришедших
# с русских сайтов-источников. Менять вместе.
TEXT = {
    "ru": {
        "exam": "Экзамен",
        "label": "Telegram, телефон или email",
        "consent": "Согласен(на), чтобы мой контакт хранился для ответа по заявке; рассылок нет",
        "send": "Оставить заявку",
        "next": "Что дальше: я сам напишу вам по этому контакту, спрошу про класс и цель и предложу время "
                "бесплатной 20-минутной диагностики.",
        "or": "Или напишите сразу:",
    },
    "en": {
        "label": "Telegram, phone or email",
        "consent": "I agree that my contact is stored to reply to this request; no mailings",
        "send": "Send request",
        "next": "What happens next: I will message you myself, ask about your goal and exam date, and suggest a time "
                "for a free 20-min diagnostic.",
        "or": "Or message me now:",
    },
}


def next_step(block_id, lang="ru"):
    """Строка «Что дальше» сразу после кнопки, внутри формы: после отправки скрывается вместе с ней."""
    return f'<div class="fs-next" id="{block_id}">{TEXT[lang]["next"]}</div>'


def exam_select(slug):
    """Выбор экзамена на странице экзамена: её экзамен выбран прямо в разметке (верно и без JS). Без name."""
    options = "".join(
        f"""
            <option value="{key}"{' selected' if key == slug else ''}>{label}</option>""" for key, label in EXAMS)
    return f"""<div class="fs-exam">
          <label for="zq-exam">{TEXT['ru']['exam']}</label>
          <select id="zq-exam">{options}
          </select>
        </div>
        """


def first_screen(slug, lang=None):
    """HTML блока для страницы slug («home» — главная). Язык по умолчанию — язык страницы."""
    if slug not in RU_PAGES + EN_PAGES:
        raise ValueError(f"first_screen: неизвестная страница {slug!r}")
    lang = lang or ("ru" if slug in RU_PAGES else "en")
    t = TEXT[lang]
    exam = exam_select(slug) if slug in RU_PAGES else ""
    return f"""<div class="fs-lead" id="fs-lead" data-page="{slug}">
      <form id="zq-form" novalidate>
        {exam}<label class="fs-label" for="zq-contact">{t['label']}</label>
        <input id="zq-contact" type="text" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="100" />
        <div class="fs-msg" id="zq-msg" role="status" aria-live="polite" hidden></div>
        <label class="fs-consent" for="zq-consent"><input id="zq-consent" type="checkbox" /> <span><span class="ct">{t['consent']}</span> <a class="pv" href="{'/en' if lang == 'en' else ''}/privacy/" target="_blank" rel="noopener">{'Details' if lang == 'en' else 'Подробнее'}</a></span></label>
        <button type="submit" class="btn btn-primary" id="zq-send" disabled>{t['send']}</button>
        {next_step("zq-next", lang)}
      </form>
      <div class="fs-done" id="zq-done" role="status" hidden></div>
      <div class="fs-or">{t['or']}</div>
      <div class="fs-links">
        <a class="btn btn-ghost" id="zq-tg" href="https://t.me/VladimirPodlevskikh" target="_blank" rel="noopener">Telegram</a>
        <a class="btn btn-ghost" id="zq-wa" href="https://wa.me/37455873402" target="_blank" rel="noopener">WhatsApp</a>
      </div>
    </div>"""


def messenger():
    """Мессенджеры под формой заявки (#zayavka, плейсхолдер {{ZV_MESSENGER}}): вне формы, видны после отправки и без JS.
    Готовый ?text= подставляет assets/zayavka.js."""
    return """<div class="zv-msgr" id="zv-msgr">
      <p class="zv-msgr-t">Или напишите мне сами, сообщение уже начато:</p>
      <div class="zv-msgr-links">
        <a class="btn btn-ghost tap44" id="zv-tg" href="https://t.me/VladimirPodlevskikh" target="_blank" rel="noopener">Telegram</a>
        <a class="btn btn-ghost tap44" id="zv-wa" href="https://wa.me/37455873402" target="_blank" rel="noopener">WhatsApp</a>
      </div>
    </div>"""
