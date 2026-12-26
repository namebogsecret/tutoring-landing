# -*- coding: utf-8 -*-
"""Заявка с первого экрана (#fs-lead): один блок сразу после <h1> на главной, шести экзаменах и трёх EN-страницах.
Страницы из src/*.html берут его плейсхолдером {{FIRST_SCREEN}} (build.py); index.html ведётся руками и содержит
ровно first_screen("home"). Внутри блока нет тега <p>: Answer-First читает первый <p> после h1.
Поведение — assets/zayavka.js, вид — assets/site.css (раздел FIRST SCREEN)."""

RU_PAGES = ("ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math", "oge-informatics")
EN_PAGES = ("home", "en-praxis", "ib-physics-tutor", "ap-physics-tutor", "igcse-physics-0625")

TEXT = {
    "ru": {
        "label": "Telegram, телефон или email",
        "consent": "Согласен(на), чтобы мой контакт хранился для ответа по заявке; рассылок нет",
        "send": "Оставить заявку",
        "or": "Или напишите сразу:",
    },
    "en": {
        "label": "Telegram, phone or email",
        "consent": "I agree that my contact is stored to reply to this request; no mailings",
        "send": "Send request",
        "or": "Or message me now:",
    },
}


def first_screen(slug, lang=None):
    """HTML блока для страницы slug («home» — главная). Язык по умолчанию — язык страницы."""
    if slug not in RU_PAGES + EN_PAGES:
        raise ValueError(f"first_screen: неизвестная страница {slug!r}")
    t = TEXT[lang or ("ru" if slug in RU_PAGES else "en")]
    return f"""<div class="fs-lead" id="fs-lead" data-page="{slug}">
      <form id="zq-form" novalidate>
        <label class="fs-label" for="zq-contact">{t['label']}</label>
        <input id="zq-contact" type="text" autocomplete="off" autocapitalize="none" spellcheck="false" maxlength="100" />
        <div class="fs-msg" id="zq-msg" role="status" aria-live="polite" hidden></div>
        <label class="fs-consent" for="zq-consent"><input id="zq-consent" type="checkbox" /> <span>{t['consent']}</span></label>
        <button type="submit" class="btn btn-primary" id="zq-send" disabled>{t['send']}</button>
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
      <p class="zv-msgr-t">Не хотите оставлять контакт в форме? Напишите мне сами, начало сообщения уже готово:</p>
      <div class="zv-msgr-links">
        <a class="btn btn-ghost tap44" id="zv-tg" data-cta="telegram" href="https://t.me/VladimirPodlevskikh" target="_blank" rel="noopener">Telegram</a>
        <a class="btn btn-ghost tap44" id="zv-wa" data-cta="whatsapp" href="https://wa.me/37455873402" target="_blank" rel="noopener">WhatsApp</a>
      </div>
    </div>"""
