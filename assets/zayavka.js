/* Заявка репетитору (#zayavka): POST на хранилище заявок, ES5, без зависимостей. */
(function () {
  "use strict";
  var LEAD_URL = "https://exam.podlevskikh.com/lead";
  var MAIL = "vladimir@podlevskikh.com";
  var EXAMS = {
    "ege-physics": { exam: "ege", subject: "physics", label: "ЕГЭ физика" },
    "ege-math": { exam: "ege", subject: "math", label: "ЕГЭ математика (профиль)" },
    "ege-math-base": { exam: "ege", subject: "math-base", label: "ЕГЭ математика (база)" },
    "ege-informatics": { exam: "ege", subject: "informatics", label: "ЕГЭ информатика" },
    "ege-russian": { exam: "ege", subject: "russian", label: "ЕГЭ русский язык" },
    "oge-physics": { exam: "oge", subject: "physics", label: "ОГЭ физика" },
    "oge-math": { exam: "oge", subject: "math", label: "ОГЭ математика" },
    "oge-informatics": { exam: "oge", subject: "informatics", label: "ОГЭ информатика" }
  };
  /* страница-приёмник /razbor/ (assets/razbor.js): при мусорной метке в адресе параметры ссылки не читаются совсем */
  var queryOff = false;
  function search() { return queryOff ? "" : (location.search || ""); }
  function cta(name) { try { if (typeof window.pdlCta === "function") window.pdlCta(name); } catch (e) {} }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function qs(name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(search()), v = "";
    if (m) { try { v = decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) { v = ""; } }
    return v;
  }
  /* source_site = "tutor/" + PAGE [+ "/t" + N]; грамматика и разбор: tools/funnel_report.py (parse_source_site), всё <= 64 */
  /* Атрибуция пути на 30 минут (tpPathSrc «src|время|exam|task|from», пишет ai-task-paste.js при приходе по ссылке
     сайта-источника): человек ушёл с хаба на посадочную и вернулся без параметров — заявка всё равно несёт источник.
     Все значения из хранилища проходят закрытые списки и число. */
  var FROM = { physics: "physics.podlevskikh.com", exam: "exam.podlevskikh.com", calc: "calc.podlevskikh.com", python: "python.podlevskikh.com" };
  function pathAttr() {
    try {
      var m = String(localStorage.getItem("tpPathSrc") || "").split("|"), t = parseInt(m[1], 10);
      if (m.length < 2 || !has(FROM, m[0]) || !(t > 0) || Date.now() - t >= 30 * 60 * 1000) return null;
      var n = /^[0-9]{1,2}$/.test(m[3] || "") ? parseInt(m[3], 10) : 0;
      return { src: m[0], exam: has(EXAMS, m[2]) ? m[2] : "", task: n >= 1 && n <= 40 ? n : 0 };
    } catch (e) { return null; }
  }
  function taskNo() {
    var v = qs("task"), m;
    if (!/^[0-9]{1,2}$/.test(v)) {
      m = /^(?:zadanie|task)-([0-9]{1,2})$/.exec(qs("utm_content"));
      v = m ? m[1] : "";
    }
    var n = v ? parseInt(v, 10) : 0;
    if (!(n >= 1 && n <= 99)) { var pa = pathAttr(); n = pa ? pa.task : 0; }
    return n >= 1 && n <= 99 ? n : 0;
  }
  function sourceSite(sec) {
    var page = sec.getAttribute("data-exam") || "";
    if (!has(EXAMS, page)) {
      page = ((location.pathname || "").split("/")[1] || "").toLowerCase().replace(/[^a-z0-9-]/g, "");
      if (!page) page = "home";
    }
    var n = taskNo(), suffix = n ? "/t" + n : "";
    return "tutor/" + page.slice(0, 64 - 6 - suffix.length) + suffix;
  }
  function utm() {
    var out = {}, q = search().replace(/^\?/, "").split("&");
    for (var i = 0; i < q.length; i++) {
      var kv = q[i].split("="), k = kv[0], v;
      if (k === "utm_source" || k === "utm_medium" || k === "utm_campaign") {
        try { v = decodeURIComponent((kv[1] || "").replace(/\+/g, " ")).slice(0, 64); } catch (e) { continue; }
        /* управляющие символы и одиночные суррогаты сервер отвергает (422): такое поле не отправляем */
        if (v && !/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/.test(v)) out[k] = v;
      }
    }
    /* метка пути ?source=physics|exam|calc|python (ссылки справочников): источник = хост справочника, даже если
       реферер срезан (noreferrer / прямой переход); только закрытый список FROM */
    if (!out.utm_source && !out.utm_medium) {
      var sm = /[?&]source=([a-z]{1,16})(?:[&#]|$)/i.exec(search()), sv = sm ? sm[1].toLowerCase() : "";
      if (has(FROM, sv)) { out.utm_source = FROM[sv]; out.utm_medium = "path"; }
    }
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
  function paramExam() {
    var m = /[?&]exam=([^&#]*)/.exec(search()), v = "";
    if (m) { try { v = decodeURIComponent(m[1]); } catch (e) { v = ""; } }
    if (v === "inf") v = "ege-informatics";   /* exam=inf — ссылки с python.podlevskikh.com */
    if (v === "ege") {   /* ?exam=ege&subject=russian | math-base | math&level=base — только закрытый словарь */
      var sj = qs("subject").toLowerCase();
      if (sj === "math" && qs("level").toLowerCase() === "base") sj = "math-base";
      if (sj === "russian" || sj === "math-base") v = "ege-" + sj;
    }
    return has(EXAMS, v) ? v : "";
  }
  /* хаб (data-exam пусто): любой ?exam=ege|oge&subject=… из словаря; на посадочных не используется */
  function hubExam() {
    var e = qs("exam").toLowerCase(), sj = qs("subject").toLowerCase(), k = e + "-" + sj;
    return (e === "ege" || e === "oge") && has(EXAMS, k) ? k : "";
  }
  /* общий разбор метки для /razbor/: те же словари и правила, что у формы (дубли не заводим) */
  window.tpZayavka = { has: has, EXAMS: EXAMS, FROM: FROM, qs: qs, paramExam: paramExam, hubExam: hubExam, pathAttr: pathAttr,
    queryOff: function (v) { queryOff = !!v; } };
  function init() {
    var sec = document.getElementById("zayavka"), form = document.getElementById("zayavka-form");
    if (!sec || !form) return;
    var page = sec.getAttribute("data-exam"), selExam = document.getElementById("zv-exam");
    var role = document.getElementById("zv-role"), email = document.getElementById("zv-email");
    var consent = document.getElementById("zv-consent"), btn = document.getElementById("zv-send");
    var msg = document.getElementById("zv-msg"), done = document.getElementById("zv-done");
    selExam.value = paramExam() || (has(EXAMS, page) ? page : hubExam() || "ege-physics");
    var open = document.getElementById("zayavka-open");
    if (open) open.addEventListener("click", function () { cta("zayavka-open-" + page); });
    var busy = false;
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
      var slug = selExam.value, ex = has(EXAMS, slug) ? EXAMS[slug] : EXAMS["ege-physics"];
      var addr = (email.value || "").replace(/^\s+|\s+$/g, "");
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(addr)) { say("Проверьте email: он должен быть вида name@example.com."); email.focus(); return; }
      if (!consent.checked) { say("Нужно согласие на хранение email, иначе я не смогу ответить на заявку."); return; }
      var body = { email: addr, consent: true, source_site: sourceSite(sec), exam: ex.exam, subject: ex.subject,
        role: role.value === "родитель" ? "родитель" : "ученик" };
      var u = utm(); for (var k in u) if (has(u, k)) body[k] = u[k];
      busy = true; btn.disabled = true; msg.hidden = true;
      function fail() {
        busy = false; btn.disabled = false;
        cta("zayavka-error-" + slug);
        say("Не удалось отправить заявку.", true, ex.label);
      }
      try {
        fetch(LEAD_URL, { method: "POST", mode: "cors", credentials: "omit",
          headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
          .then(function (r) {
            if (!r || !r.ok) { fail(); return; }
            cta("zayavka-send-" + slug);
            /* заявка с пути сайта-источника — в тот же счётчик, что и форма задания: lead-<src>-<экзамен>[-z<N>] */
            var pa = pathAttr(), n = taskNo();
            if (pa) cta("lead-" + pa.src + "-" + slug + (n >= 1 && n <= 40 ? "-z" + n : ""));
            form.hidden = true;
            done.textContent = "Заявка принята. Я напишу на этот email, чтобы договориться о первом занятии.";
            done.hidden = false;
          }, fail);
      } catch (e) { fail(); }
    });
    form.hidden = false;
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
