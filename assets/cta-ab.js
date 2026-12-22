/* A/B формулировки главной CTA разбора задания (эксперимент "cta-wording"), ES5, без зависимостей.
   a = «Разобрать это задание», b = «Показать, где вы ошиблись». Кнопки помечены data-offer-cta; без JS остаётся текст a.
   Разбиение: variant = fmix32(fnv1a32("cta-wording:" + anonId)) % 2 == 0 ? a : b; anonId = localStorage["tutor_ab_id"] (16 hex).
   ab=cta-wording-a|b в URL (метка сайта-источника) важнее и на сессию кладётся в sessionStorage tutor_ab_cta (читается на следующих страницах).
   EN-страницы и ?lang=en в эксперименте не участвуют (tutorAb.ab = "").
   События (свой beacon, путь <host>/<имя> БЕЗ cta-, чтобы не раздувать cta30): tutor-ab-cta-wording-<v>-shown | -click. Старые имена не трогаем.
   window.tutorAb = { variant, ab: "cta-wording-<v>" } читает zayavka.js (поле ab в POST /lead). */
(function (root) {
  "use strict";
  var EXP = "cta-wording", ID_KEY = "tutor_ab_id", SES_KEY = "tutor_ab_cta";
  var TEXT = { a: "Разобрать это задание", b: "Показать, где вы ошиблись" };

  function utf8(s) {
    var u = unescape(encodeURIComponent(String(s))), out = [], i;
    for (i = 0; i < u.length; i++) out.push(u.charCodeAt(i));
    return out;
  }
  function fnv1a32(s) {
    var b = utf8(s), h = 0x811c9dc5, i;
    for (i = 0; i < b.length; i++) { h ^= b[i]; h = Math.imul(h, 0x01000193); }
    return h >>> 0;
  }
  function fmix32(h) {
    h = h >>> 0;
    h ^= h >>> 16; h = Math.imul(h, 0x85ebca6b);
    h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35);
    h ^= h >>> 16;
    return h >>> 0;
  }
  function variantFor(anonId) { return fmix32(fnv1a32(EXP + ":" + anonId)) % 2 === 0 ? "a" : "b"; }

  function newId(win) {
    var a = new Uint8Array(8), s = "", i, h;
    try { win.crypto.getRandomValues(a); } catch (e) { for (i = 0; i < 8; i++) a[i] = Math.floor(Math.random() * 256); }
    for (i = 0; i < 8; i++) { h = a[i].toString(16); s += h.length < 2 ? "0" + h : h; }
    return s;
  }
  function anonId(win) {
    var id = "";
    try { id = win.localStorage.getItem(ID_KEY) || ""; } catch (e) { id = ""; }
    if (/^[0-9a-f]{16}$/.test(id)) return id;
    id = newId(win);
    try { win.localStorage.setItem(ID_KEY, id); } catch (e) {}
    return id;
  }
  function urlVariant(win) {
    var m = /[?&]ab=cta-wording-([ab])(?:&|#|$)/.exec((win.location && win.location.search) || "");
    return m ? m[1] : "";
  }
  function pick(win) {
    var v = urlVariant(win);
    if (v) { try { win.sessionStorage.setItem(SES_KEY, v); } catch (e) {} return v; }
    try { v = win.sessionStorage.getItem(SES_KEY) || ""; } catch (e) { v = ""; }   /* метка источника держится всю сессию */
    if (v === "a" || v === "b") return v;
    return variantFor(anonId(win));
  }

  function emit(win, name) {
    try {
      if (typeof win.__tutorAbEmit === "function") { win.__tutorAbEmit(name); return; }   /* хук тестов */
      var u = "https://stats.podlevskikh.com/count?p=" + encodeURIComponent(win.location.host + "/" + name) + "&e=true";
      if (win.navigator && win.navigator.sendBeacon) win.navigator.sendBeacon(u); else (new win.Image()).src = u;
    } catch (e) {}
  }

  function run(win) {
    if (win.tutorAb) return;   /* скрипт подключён на странице дважды */
    var doc = win.document, i, btns, sent = { shown: false, click: false };
    /* EN-версия (lang у <html> или ?lang=en, где ai-task-paste.js переводит кнопки) в эксперименте не участвует:
       человек не видит ни a, ни b — его показы/клики размыли бы разницу вариантов. */
    if (/^en/i.test((doc.documentElement && doc.documentElement.lang) || "") ||
        /[?&]lang=en(?:&|#|$)/.test((win.location && win.location.search) || "")) { win.tutorAb = { variant: "", ab: "" }; return; }
    var v = pick(win);
    win.tutorAb = { variant: v, ab: EXP + "-" + v };
    function ev(kind) {
      if (sent[kind]) return;
      sent[kind] = true;
      /* Без префикса cta- (не через pdlCta): показы A/B не должны попадать в шаг «клик по CTA» воронки (cta30).
         Путь = <host>/tutor-ab-<exp>-<v>-<kind> — его ждёт offer_ab.parse_event в воронке. */
      emit(win, "tutor-ab-" + EXP + "-" + v + "-" + kind);
    }
    btns = doc.querySelectorAll("[data-offer-cta]");
    for (i = 0; i < btns.length; i++) btns[i].textContent = TEXT[v];
    var zf = doc.getElementById("zayavka-form"), ti = doc.getElementById("task-intake"), mail = doc.getElementById("task-mail");
    if (zf) zf.addEventListener("submit", function () { ev("click"); });
    if (mail) mail.addEventListener("click", function () { ev("click"); });
    var targets = [doc.getElementById("zayavka"), ti].filter(function (x) { return x; });
    if (!targets.length) return;
    if (typeof win.IntersectionObserver === "function") {
      var io = new win.IntersectionObserver(function (es) {
        for (var k = 0; k < es.length; k++) if (es[k].isIntersecting) { ev("shown"); io.disconnect(); return; }
      }, { threshold: 0.1 });
      for (i = 0; i < targets.length; i++) io.observe(targets[i]);
    } else ev("shown");
  }

  var api = { fnv1a32: fnv1a32, fmix32: fmix32, variantFor: variantFor, run: run, TEXT: TEXT };
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root && root.document) {
    if (root.document.readyState === "loading") root.document.addEventListener("DOMContentLoaded", function () { run(root); });
    else run(root);
  }
})(typeof window !== "undefined" ? window : this);
