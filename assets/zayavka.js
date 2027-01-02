/* Заявка репетитору: форма #zayavka и быстрая форма первого экрана #fs-lead (first_screen.py). POST на хранилище
   заявок, ES5, без зависимостей. Контакт человека уходит только в тело POST: ни в события, ни в URL, ни в localStorage. */
(function () {
  "use strict";
  var LEAD_URL = "https://exam.podlevskikh.com/lead";
  var MAIL = "vladimir@podlevskikh.com";
  var EXAMS = {
    "ege-physics": { exam: "ege", subject: "physics", label: "ЕГЭ физика" },
    "ege-math": { exam: "ege", subject: "math", label: "ЕГЭ математика (профиль)" },
    "ege-informatics": { exam: "ege", subject: "informatics", label: "ЕГЭ информатика" },
    "oge-physics": { exam: "oge", subject: "physics", label: "ОГЭ физика" },
    "oge-math": { exam: "oge", subject: "math", label: "ОГЭ математика" },
    "oge-informatics": { exam: "oge", subject: "informatics", label: "ОГЭ информатика" }
  };
  /* страницы без записи в EXAMS, где стоит быстрая форма; на главной экзамен неизвестен и не отправляется */
  var QUICK = {
    "home": {},
    "en-praxis": {},
    "ib-physics-tutor": { exam: "ib", subject: "physics", label: "IB Physics" },
    "ap-physics-tutor": { exam: "ap", subject: "physics", label: "AP Physics" },
    "igcse-physics-0625": { exam: "igcse", subject: "physics", label: "IGCSE Physics" },
    "a-level-physics-tutor": { exam: "alevel", subject: "physics", label: "A-Level Physics" },
    /* multi: своего экзамена у страницы нет, в разметке список с пустой первой строкой (MULTI в first_screen.py) */
    "en-physics-tutor-online": { multi: true, subject: "physics" },
    "russian-tutor-abroad": { multi: true, ru: true },
    "exam-prep-online": { multi: true, ru: true }
  };
  /* международные экзамены списка MULTI (ключ = exam в заявке) */
  var INTL = { ib: 1, ap: 1, alevel: 1, igcse: 1, gcse: 1 };
  var RU = {
    bad: "Укажите @имя в Telegram, телефон с кодом страны (+7\u2026) или email.",
    consent: "Нужно согласие на хранение контакта, иначе я не смогу ответить на заявку.",
    fail: "Не удалось отправить заявку. Напишите мне в Telegram или WhatsApp: кнопки ниже.",
    tg: "Заявка принята. Я напишу вам в Telegram.",
    tel: "Заявка принята. Я напишу или позвоню по этому номеру.",
    email: "Заявка принята. Я напишу на этот email."
  };
  var EN = {
    bad: "Enter your Telegram @name, a phone number with the country code (+44\u2026) or an email.",
    consent: "Please agree to your contact being stored, otherwise I cannot reply to the request.",
    fail: "The request was not sent. Message me on Telegram or WhatsApp: the buttons are below.",
    tg: "Request received. I will message you on Telegram.",
    tel: "Request received. I will message or call you on this number.",
    email: "Request received. I will write to this email."
  };
  /* форма главной по-русски для пришедших с русских сайтов-источников; тексты дословно из TEXT["ru"] (first_screen.py) */
  var RU_FORM = {
    exam: "Экзамен",
    label: "Telegram, телефон или email",
    consent: "Согласен(на), чтобы мой контакт хранился для ответа по заявке; рассылок нет",
    send: "Оставить заявку",
    next: "Что дальше: я сам напишу вам по этому контакту, спрошу про класс и цель и предложу время бесплатной 20-минутной диагностики.",
    or: "Или напишите сразу:"
  };
  function cta(name) { try { if (typeof window.pdlCta === "function") window.pdlCta(name); } catch (e) {} }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  /* События формы: <host>/tutor-<kind>-form-<shown|start|sent>-<экзамен|all>[-t<N>], без префикса cta- (не клики).
     В имени только ключ EXAMS и номер задания. Шлём пикселем сами (как pdlCta): count.js и site.js не нужны.
     shown и start — раз за загрузку, sent — каждая попытка. */
  function tracker(kind, key) {
    var done = {};
    return function (stage) {
      try {
        if (stage !== "sent" && done[stage]) return;
        done[stage] = true;
        var k = key(), n = taskNo();
        var name = "tutor-" + kind + "-form-" + stage + "-" + (has(EXAMS, k) ? k : "all") + (n ? "-t" + n : "");
        var u = "https://stats.podlevskikh.com/count?p=" + encodeURIComponent(location.host + "/" + name) + "&e=true";
        if (!(navigator.sendBeacon && navigator.sendBeacon(u))) (new Image()).src = u;
      } catch (e) {}
    };
  }
  /* показ и начало ввода; звать, когда форму уже открыли (hidden снят) */
  function watch(form, track) {
    try {
      var typed = function (ev) { if (!ev || ev.isTrusted !== false) track("start"); };
      form.addEventListener("input", typed);
      form.addEventListener("change", typed);
      if (typeof window.IntersectionObserver === "function") {
        var io = new window.IntersectionObserver(function (es) {
          for (var i = 0; i < es.length; i++) {
            if (es[i].isIntersecting && !form.hidden) { track("shown"); io.disconnect(); return; }
          }
        }, { threshold: 0.25 });
        io.observe(form);
        return;
      }
      if (!form.getBoundingClientRect || !window.addEventListener) return;
      var seen = false, look = function () {
        if (seen || form.hidden) return;
        var r = form.getBoundingClientRect();
        if (r.height > 0 && r.top < window.innerHeight && r.bottom > 0) { seen = true; track("shown"); }
      };
      window.addEventListener("scroll", look);
      window.addEventListener("resize", look);
      look();
    } catch (e) {}
  }
  function qs(name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(location.search || ""), v = "";
    if (m) { try { v = decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) { v = ""; } }
    return v;
  }
  /* source_site = "tutor/" + PAGE [+ "/t" + N]; грамматика и разбор: tools/funnel_report.py (parse_source_site), всё <= 64 */
  /* Атрибуция пути на 30 минут (tpPathSrc «src|время|exam|task|from», пишет ai-task-paste.js при приходе по ссылке
     сайта-источника): человек ушёл с хаба на посадочную и вернулся без параметров — заявка всё равно несёт источник.
     Все значения из хранилища проходят закрытые списки и число. */
  /* разбор ph-ссылки и список источников — assets/ph-parse.js (подключён на странице; к DOMContentLoaded уже выполнен) */
  var FROM = {}, NONE = { exam: "", subject: "", source: "" };
  function ph() {
    var P = window.TpPh;
    if (!P) return NONE;
    FROM = P.FROM;
    return P.parsePh(location.search || "");
  }
  function pathAttr() {
    ph();
    try {
      var m = String(localStorage.getItem("tpPathSrc") || "").split("|"), t = parseInt(m[1], 10);
      if (m.length < 2 || !has(FROM, m[0]) || !(t > 0) || Date.now() - t >= 30 * 60 * 1000) return null;
      var n = /^[0-9]{1,2}$/.test(m[3] || "") ? parseInt(m[3], 10) : 0;
      /* свой ph-источник или экзамен/предмет в адресе, не совпадающие с записью: она не про этот заход */
      var p = ph(), key = paramExam(), rec = has(EXAMS, m[2]) ? EXAMS[m[2]] : {};
      var e = key ? EXAMS[key].exam : qs("exam") || wide() ? p.exam : "", s = key ? EXAMS[key].subject : p.subject;
      if ((p.source && p.source !== m[0]) || (e && e !== rec.exam) || (s && s !== rec.subject)) return null;
      return { src: m[0], exam: has(EXAMS, m[2]) ? m[2] : "", task: n >= 1 && n <= 40 ? n : 0 };
    } catch (e) { return null; }
  }
  function urlTask() {
    var v = qs("task"), m;
    if (!/^[0-9]{1,2}$/.test(v)) {
      m = /^(?:zadanie|task)-([0-9]{1,2})$/.exec(qs("utm_content"));
      v = m ? m[1] : "";
    }
    var n = v ? parseInt(v, 10) : 0;
    return n >= 1 && n <= 99 ? n : 0;
  }
  function taskNo() {
    var n = urlTask(), pa = n ? null : pathAttr();
    return pa ? pa.task : n;
  }
  /* хвост событий мессенджеров первого экрана (site.js и встроенная аналитика index.html): -from-<src>[-z<N>] */
  function zTail() { var n = taskNo(); return n >= 1 && n <= 40 ? "-z" + n : ""; }
  window.pdlPathTail = function () { var pa = pathAttr(); return pa ? "-from-" + pa.src + zTail() : ""; };
  /* Вставка из мессенджера: невидимые символы прочь, типографские пробелы и дефисы в ASCII (как _PASTE сервера);
     у email — без знака препинания в конце (автоточка клавиатуры) */
  function cleanContact(v) {
    v = v.replace(/[\u200b-\u200f\u202a-\u202e\ufeff]|(?!\u205f)[\u205f-\u206f]/g, "").replace(/[\u2000-\u200a\u202f]/g, " ")
      .replace(/[\u2010-\u2015\u2212]/g, "-").replace(/^\s+|\s+$/g, "");
    return v.indexOf("@") > 0 ? v.replace(/[.,;]+$/, "") : v;
  }
  /* Вид контакта по правилам сервера (exam-base, parse_contact): "email" | "tg" | "tel" | "" (не распознан) */
  function contactKind(v) {
    if (v.indexOf("@") > 0) {
      return /^[a-z0-9!#$%&'*+\/=?^_`{|}~.\-]{1,64}@(?:[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/i.test(v) &&
        !/^\.|\.\.|\.@/.test(v) ? "email" : "";
    }
    if (!v || v.length > 100 || /[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/.test(v)) return "";
    if (/^(?:@|tg:)?[a-z][a-z0-9_]{3,31}$/i.test(v)) return "tg";
    if (/^(?:https?:\/\/)?(?:t|telegram)\.me\/[a-z][a-z0-9_]{3,31}\/?(?:\?.*)?$/i.test(v)) {
      return /\.me\/joinchat(?:[\/?]|$)/i.test(v) ? "" : "tg";
    }
    if (/^tel:\+[1-9][0-9]{9,14}$/i.test(v)) return "tel";
    if (!/^\+?[0-9 \u00a0().\-]+$/.test(v)) return "";
    var d = v.replace(/[^0-9]/g, "");
    if (v.charAt(0) === "+") return /^[1-9][0-9]{9,14}$/.test(d) ? "tel" : "";
    return /^00[1-9][0-9]{9,14}$/.test(d) || /^[78][0-9]{10}$/.test(d) ? "tel" : "";
  }
  function sourceSite(sec) {
    var page = sec.getAttribute("data-exam") || sec.getAttribute("data-page") || "";
    if (!has(EXAMS, page) && !has(QUICK, page)) {
      page = ((location.pathname || "").split("/")[1] || "").toLowerCase().replace(/[^a-z0-9-]/g, "");
      if (!page) page = "home";
    }
    var n = taskNo(), suffix = n ? "/t" + n : "";
    return "tutor/" + page.slice(0, 64 - 6 - suffix.length) + suffix;
  }
  function utm() {
    var out = {}, q = (location.search || "").replace(/^\?/, "").split("&");
    for (var i = 0; i < q.length; i++) {
      var kv = q[i].split("="), k = kv[0], v;
      if (k === "utm_source" || k === "utm_medium" || k === "utm_campaign") {
        try { v = decodeURIComponent((kv[1] || "").replace(/\+/g, " ")).slice(0, 64); } catch (e) { continue; }
        /* управляющие символы и одиночные суррогаты сервер отвергает (422): такое поле не отправляем */
        if (v && !/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/.test(v)) out[k] = v;
      }
    }
    /* только source=<сайт> (без utm_source): источник всё равно уходит в заявку */
    var src = ph().source;
    if (!out.utm_source && src) { out.utm_source = FROM[src]; if (!out.utm_medium) out.utm_medium = "ph"; }
    /* нет utm_source, но пришли с соседнего сайта *.podlevskikh.com: источник = его хост */
    if (!out.utm_source && !out.utm_medium) {
      var h = /^https?:\/\/([a-z0-9.-]+)(?::[0-9]+)?(?:[\/?#]|$)/i.exec(document.referrer || "");
      h = h ? h[1].toLowerCase() : "";
      if (/\.podlevskikh\.com$/.test(h) && h !== "tutor.podlevskikh.com") { out.utm_source = h.slice(0, 64); out.utm_medium = "referral"; }
    }
    /* ни метки, ни внешнего referrer (переход внутри tutor): источник — из атрибуции пути */
    if (!out.utm_source && !out.utm_medium) {
      var pa = pathAttr();
      if (pa) { out.utm_source = FROM[pa.src]; out.utm_medium = "path"; }
    }
    return out;
  }
  /* главная, страницы multi и блок data-ph-only: своего экзамена у страницы нет, его можно вывести из ссылки */
  function wide() {
    var f = document.getElementById("fs-lead"), z = document.getElementById("zayavka");
    var pg = f ? f.getAttribute("data-page") || "" : "";
    return !!(pg === "home" || (has(QUICK, pg) && QUICK[pg].multi) || (z && z.hasAttribute && z.hasAttribute("data-ph-only")));
  }
  function paramExam() {
    var m = /[?&]exam=([^&#]*)/.exec(location.search || ""), v = "";
    if (m) { try { v = decodeURIComponent(m[1]); } catch (e) { v = ""; } }
    if (v === "inf") v = "ege-informatics";   /* exam=inf — ссылки с python.podlevskikh.com */
    if (has(EXAMS, v)) return v;
    /* на странице со своим экзаменом догадки по subject/source/utm_content его не заменяют: нужен явный exam= */
    if (!qs("exam") && !wide()) return "";
    var p = ph(), key = p.exam + "-" + p.subject;
    if (has(EXAMS, key)) return key;
    if (p.exam || p.subject || !wide()) return "";
    v = qs("utm_content");
    return has(EXAMS, v) ? v : "";
  }
  /* заголовок над формой по ph; без экзамена и предмета — "" (значения только из закрытых списков) */
  function phTitle() {
    var key = paramExam(), p = ph(), P = window.TpPh;
    if (key) return "Заявка: " + EXAMS[key].label;
    if (p.exam) return "Заявка: подготовка к " + P.EXAMS[p.exam];
    return p.subject ? "Заявка: репетитор " + P.SUBJECTS[p.subject][1] : "";
  }
  /* приветствие по одной половине ph (только экзамен или только предмет); без них "" */
  function phHello() {
    var p = ph(), P = window.TpPh;
    if (p.exam) return "Здравствуйте! Подготовка к " + P.EXAMS[p.exam] + ".";
    return p.subject ? "Здравствуйте! Нужен репетитор " + P.SUBJECTS[p.subject][1] + "." : "";
  }
  /* номер задания для приветствия про экзамен key: из адреса или из атрибуции пути, если она про этот же экзамен */
  function helloTask(key) {
    var pa = pathAttr();
    return urlTask() || (pa && pa.exam && pa.exam === key ? pa.task : 0);
  }
  /* готовый текст в ссылки мессенджеров; из страницы и адреса — только значения закрытых списков */
  function greet(ids, hi) {
    for (var i = 0; i < ids.length; i++) {
      var a = document.getElementById(ids[i]);
      if (a) a.href = a.href.split("?")[0] + "?text=" + encodeURIComponent(hi);
    }
  }
  /* выбрать экзамен; если такой строки в списке страницы нет — добавить */
  function choose(sel, value, label) {
    sel.value = value;
    if (sel.value === value && sel.selectedIndex >= 0) return;
    var o = document.createElement("option");
    o.value = value; o.textContent = label;
    sel.appendChild(o);
    sel.value = value;
  }
  /* подпись пустой строки списка: известна половина ph (экзамен или предмет) либо ничего (none) */
  function noExam(exam, subject, none) {
    var P = window.TpPh, sj = P && subject ? P.SUBJECTS[subject][0] : "";
    return P && exam ? P.EXAMS[exam] + " — предмет обсудим"
      : sj ? sj.charAt(0).toUpperCase() + sj.slice(1) + " — экзамен обсудим" : none;
  }
  /* русский сайт-источник, с которого пришли по referrer, либо "" */
  function refSite() {
    var m = /^https:\/\/(physics|exam|calc|python|vuzy|olymp|calculators)\.podlevskikh\.com(?:[\/?#]|$)/.exec(document.referrer || "");
    return m ? m[1] : "";
  }
  /* Главная -> русская форма: тексты блока и список экзаменов. empty — подпись пустой строки ("" = экзамен известен) */
  function russify(sec, form, empty) {
    var put = function (sel, t) { var e = sec.querySelector(sel); if (e) e.textContent = t; };
    sec.lang = "ru";
    put(".fs-label", RU_FORM.label); put(".fs-consent .ct", RU_FORM.consent); put(".fs-consent .pv", "Подробнее");
    var pv = sec.querySelector(".fs-consent .pv"); if (pv) pv.href = "/privacy/"; put("#zq-send", RU_FORM.send);
    put("#zq-next", RU_FORM.next); put(".fs-or", RU_FORM.or);
    var row = document.createElement("div"), label = document.createElement("label"), sel = document.createElement("select");
    row.className = "fs-exam";
    label.htmlFor = sel.id = "zq-exam"; label.textContent = RU_FORM.exam;
    if (empty) choose(sel, "", empty);
    for (var k in EXAMS) if (has(EXAMS, k)) {
      var o = document.createElement("option");
      o.value = k; o.textContent = EXAMS[k].label;
      sel.appendChild(o);
    }
    row.appendChild(label); row.appendChild(sel);
    form.insertBefore(row, form.firstChild);
    return sel;
  }
  /* Одна отправка на обе формы. o: sec, form, field, consent, btn, msg, done, T (тексты), okText(вид),
     who() -> {slug, exam, subject, role, label}, ok/err (префиксы событий), mailto (адрес в сообщении об ошибке). */
  function wire(o) {
    var form = o.form, btn = o.btn, msg = o.msg, busy = false;
    function say(t, mailto, subj) {
      msg.textContent = t;
      if (mailto) {
        var a = document.createElement("a");
        a.href = "mailto:" + MAIL + "?subject=" + encodeURIComponent("Заявка: " + subj);
        a.textContent = MAIL;
        msg.appendChild(document.createTextNode(" Можно написать напрямую: "));
        msg.appendChild(a);
      }
      msg.hidden = false;
    }
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (busy) return;
      var w = o.who(), sec = o.sec, addr = cleanContact(o.field.value || ""), kind = contactKind(addr);
      if (!kind) { say(o.T.bad); o.field.focus(); return; }
      if (!o.consent.checked) { say(o.T.consent); return; }
      if (o.track) o.track("sent");
      var body = kind === "email" ? { email: addr, consent: true, source_site: sourceSite(sec) }
        : { contact: addr, consent: true, source_site: sourceSite(sec) };
      if (w.exam) body.exam = w.exam;
      if (w.subject) body.subject = w.subject;
      if (w.role) body.role = w.role;
      var u = utm(); for (var k in u) if (has(u, k)) body[k] = u[k];
      busy = true; btn.disabled = true; msg.hidden = true;
      function fail() {
        busy = false; btn.disabled = false;
        cta(o.err + w.slug);
        say(o.T.fail, o.mailto, w.label);
      }
      try {
        fetch(LEAD_URL, { method: "POST", mode: "cors", credentials: "omit",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
          .then(function (r) {
            if (!r || !r.ok) { fail(); return; }
            cta(o.ok + w.slug);
            /* заявка с пути сайта-источника — в тот же счётчик, что и форма задания: lead-<src>-<страница>[-z<N>] */
            var pa = pathAttr();
            if (pa) cta("lead-" + pa.src + "-" + w.slug + zTail());
            form.hidden = true;
            o.done.textContent = o.okText(kind);
            o.done.hidden = false;
          }, fail);
      } catch (e) { fail(); }
    });
  }
  function initZayavka() {
    var sec = document.getElementById("zayavka"), form = document.getElementById("zayavka-form");
    if (!sec || !form) return;
    var page = sec.getAttribute("data-exam"), selExam = document.getElementById("zv-exam");
    var role = document.getElementById("zv-role");
    var asked = paramExam(), p = ph(), phOnly = !!(sec.hasAttribute && sec.hasAttribute("data-ph-only")), title = phOnly ? phTitle() : "";
    if (phOnly) {
      /* список открыт до скрипта: уже выбранный человеком экзамен не трогаем, подписываем только пустую первую строку */
      selExam.options[0].textContent = noExam(p.exam, p.subject, "Экзамен не выбран");
      if (asked && !selExam.value) choose(selExam, asked, EXAMS[asked].label);
    } else if (asked) choose(selExam, asked, EXAMS[asked].label);
    else selExam.value = has(EXAMS, page) ? page : "ege-physics";
    if (phOnly) {
      page = sec.getAttribute("data-page");
      var h = sec.querySelector("h2");
      if (h && title) h.textContent = title;
    }
    var open = document.getElementById("zayavka-open");
    if (open) open.addEventListener("click", function () { cta("zayavka-open-" + page); });
    var track = tracker("zayavka", function () { return selExam.value; });
    /* мессенджеры под формой (#zv-msgr): текст следует за выбранным экзаменом; номер задания — только пока выбран начальный */
    var first = phOnly ? asked : selExam.value, n = helloTask(first);
    var msgr = function () {
      var k = selExam.value;
      greet(["zv-tg", "zv-wa"], has(EXAMS, k)
        ? "Здравствуйте! " + EXAMS[k].label + (n && k === first ? ", задание " + n : "") + "."
        : phHello() || "Здравствуйте! Ищу репетитора.");
    };
    msgr();
    selExam.addEventListener("change", msgr);
    /* после «назад» браузер восстанавливает select без change: перед переходом сверяем текст с выбором */
    var box = document.getElementById("zv-msgr");
    if (box) box.addEventListener("click", msgr);
    wire({
      track: track,
      sec: sec, form: form, field: document.getElementById("zv-email"), consent: document.getElementById("zv-consent"),
      btn: document.getElementById("zv-send"), msg: document.getElementById("zv-msg"), done: document.getElementById("zv-done"),
      T: { bad: RU.bad, consent: RU.consent, fail: "Не удалось отправить заявку." }, mailto: true,
      ok: "zayavka-send-", err: "zayavka-error-",
      okText: function (kind) {
        return kind === "email" ? "Заявка принята. Я напишу на этот email, чтобы договориться о первом занятии." : RU[kind];
      },
      who: function () {
        var slug = selExam.value, ex = has(EXAMS, slug) ? EXAMS[slug] : EXAMS["ege-physics"];
        if (phOnly && !has(EXAMS, slug)) { slug = "any"; ex = { exam: p.exam, subject: p.subject, label: "репетитор" }; }
        return { slug: slug, exam: ex.exam, subject: ex.subject, label: ex.label,
          role: !role ? "" : role.value === "родитель" ? "родитель" : "ученик" };
      }
    });
    form.hidden = false;
    /* на посадочных форма стоит в разметке открытой, а кнопка до этой строки выключена: без скрипта браузер унёс бы контакт в адрес */
    document.getElementById("zv-send").disabled = false;
    watch(form, track);
  }
  /* /en/praxis/: экзамен из ?exam=5266|5165 (без него — по subject, иначе 5266); человек ничего не выбирает */
  function praxisExam() {
    var code = qs("exam"), math = code === "5165" || (code !== "5266" && qs("subject") === "math");
    var ex = math ? { exam: "praxis-5165", subject: "math", label: "Praxis Mathematics (5165)" }
      : { exam: "praxis-5266", subject: "physics", label: "Praxis Physics (5266)" };
    var els = document.querySelectorAll("[data-px-exam]");
    for (var i = 0; i < els.length; i++) els[i].textContent = ex.label;
    return ex;
  }
  /* Страница multi: экзамен и тема из ссылки, заголовок, приветствие. Человек уже выбрал экзамен — выбор не трогаем. */
  function multiForm(sec, sel, conf, asked) {
    var p = ph(), en = !conf.ru, camp = en && window.TpEnTopics ? window.TpEnTopics.parse(qs("utm_campaign")) : { exam: "", topic: "" };
    var e = qs("exam").toLowerCase(), want = asked || (has(INTL, e) ? e : camp.exam);
    /* русский экзамен на английской странице (ссылка «English version» переносит параметры): подпись латиницей */
    var label = asked ? (en ? asked.split("-")[0].toUpperCase() + " " + EXAMS[asked].subject : EXAMS[asked].label) : want.toUpperCase();
    if (!en) sel.options[0].textContent = noExam(p.exam, p.subject, "Экзамен обсудим");
    if (want && !sel.value) choose(sel, want, label);
    var name = function () { return sel.value ? sel.options[sel.selectedIndex].textContent : ""; };
    var title = document.getElementById("zq-title"), plain = title ? title.textContent : "";
    var head = function () {
      if (!title) return;
      if (en) title.textContent = sel.value || camp.topic ? "Request: " + (name() || "physics") + (camp.topic ? ", " + camp.topic : "") : plain;
      else title.textContent = (sel.value === want && phTitle()) || (sel.value ? "Заявка: " + (has(INTL, sel.value) ? "подготовка к " : "") + name() : plain);
    };
    head();
    sel.addEventListener("change", head);
    return {
      who: function () {
        var k = sel.value;
        if (has(EXAMS, k)) return EXAMS[k];
        return has(INTL, k) ? { exam: k, subject: conf.subject || "", label: name() }
          : { exam: want ? "" : p.exam, subject: p.subject || conf.subject || "", label: "" };
      },
      hello: function () {
        var k = sel.value, n = k && k === want ? helloTask(k) : 0;
        if (en) {
          return !k && !camp.topic ? "Hello! I am looking for a physics tutor."
            : "Hello! " + (name() || "Physics") + (camp.topic ? ", " + camp.topic : "") + (n ? ", question " + n : "") + ".";
        }
        return k ? "Здравствуйте! " + (has(INTL, k) ? "Подготовка к " : "") + name() + (n ? ", задание " + n : "") + "."
          : phHello() || "Здравствуйте! Ищу репетитора.";
      }
    };
  }
  function initQuick() {
    var sec = document.getElementById("fs-lead"), form = document.getElementById("zq-form");
    if (!sec || !form) return;
    var page = sec.getAttribute("data-page") || "";
    if (!has(EXAMS, page) && !has(QUICK, page)) return;
    var btn = document.getElementById("zq-send"), asked = paramExam(), sel = document.getElementById("zq-exam");
    var ex = asked ? EXAMS[asked] : has(EXAMS, page) ? EXAMS[page] : QUICK[page];
    var multi = has(QUICK, page) && QUICK[page].multi && sel ? multiForm(sec, sel, QUICK[page], asked) : null;
    if (page === "en-praxis") ex = praxisExam();
    var p = ph(), ref = refSite(), title = page === "home" ? phTitle() : "";
    /* пришли с русского сайта-источника: вся форма главной по-русски и со списком экзаменов */
    var ru = page === "home" && (/^(?:physics|exam|calc|python|vuzy)$/.test(p.source) || !!ref), T = has(EXAMS, page) || ru || (multi && QUICK[page].ru) ? RU : EN;
    if (ru) {
      sel = russify(sec, form, asked ? "" : noExam(p.exam, p.subject || ((p.source || ref) === "physics" ? "physics" : ""), "Экзамен обсудим"));
      title = title || "Заявка репетитору по физике и математике";
    }
    /* экзамен из ссылки; если браузер по «назад» уже вернул другой выбор человека — не трогаем */
    if (!multi && sel && asked && (ru || sel.value === page)) choose(sel, asked, EXAMS[asked].label);
    if (!asked && page === "home" && (p.exam || p.subject)) ex = { exam: p.exam, subject: p.subject };
    if (title) {
      var h = document.createElement("h2");
      h.className = "fs-title"; h.lang = "ru"; h.textContent = title;
      sec.insertBefore(h, sec.firstChild);
    }
    var first = asked || page, key = function () { return sel ? sel.value : first; };
    var track = tracker("quiz", key);
    wire({
      track: track,
      sec: sec, form: form, field: document.getElementById("zq-contact"), consent: document.getElementById("zq-consent"),
      btn: btn, msg: document.getElementById("zq-msg"), done: document.getElementById("zq-done"),
      T: T, mailto: false, ok: "quick-send-", err: "quick-error-",
      okText: function (kind) { return T[kind]; },
      who: function () {
        var e = multi ? multi.who() : sel && has(EXAMS, sel.value) ? EXAMS[sel.value] : ex;
        return { slug: page, exam: e.exam, subject: e.subject, role: "", label: e.label };
      }
    });
    btn.disabled = false;
    watch(form, track);
    /* готовое приветствие в мессенджер: экзамен из закрытого списка и номер задания (пока выбран начальный экзамен),
       ничего другого из адреса */
    var hello = function () {
      var k = key(), e = sel && has(EXAMS, k) ? EXAMS[k] : ex, hi = "";
      if (multi) hi = multi.hello();
      else if (e.label) {
        var n = k === first ? helloTask(first) : 0;
        hi = T === RU || asked ? "Здравствуйте! " + e.label + (n ? ", задание " + n : "") + "."
          : "Hello! " + e.label + (n ? ", question " + n : "") + ".";
      } else if (page === "home") hi = phHello() || (ru ? "Здравствуйте! Ищу репетитора." : "Hello! I am looking for a tutor.");
      if (hi) greet(["zq-tg", "zq-wa"], hi);
    };
    hello();
    if (sel) {
      sel.addEventListener("change", hello);
      /* после «назад» браузер восстанавливает select без change: перед переходом сверяем текст с выбором */
      sec.addEventListener("click", hello);
    }
  }
  function init() { initQuick(); initZayavka(); }
  /* "interactive": ph-parse.js (defer ниже по странице) ещё не выполнен — ждём DOMContentLoaded */
  if (document.readyState === "complete") init(); else document.addEventListener("DOMContentLoaded", init);
})();
