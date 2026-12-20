/* Заявка репетитору (#zayavka): POST на хранилище заявок, ES5, без зависимостей. */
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
  function cta(name) { try { if (typeof window.pdlCta === "function") window.pdlCta(name); } catch (e) {} }
  function has(o, k) { return Object.prototype.hasOwnProperty.call(o, k); }
  function qs(name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(location.search || ""), v = "";
    if (m) { try { v = decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) { v = ""; } }
    return v;
  }
  /* source_site = "tutor/" + PAGE [+ "/t" + N]; грамматика и разбор: tools/funnel_report.py (parse_source_site), всё <= 64 */
  function taskNo() {
    var v = qs("task"), m;
    if (!/^[0-9]{1,2}$/.test(v)) {
      m = /^(?:zadanie|task)-([0-9]{1,2})$/.exec(qs("utm_content"));
      v = m ? m[1] : "";
    }
    var n = v ? parseInt(v, 10) : 0;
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
    var out = {}, q = (location.search || "").replace(/^\?/, "").split("&");
    for (var i = 0; i < q.length; i++) {
      var kv = q[i].split("="), k = kv[0], v;
      if (k === "utm_source" || k === "utm_medium" || k === "utm_campaign") {
        try { v = decodeURIComponent((kv[1] || "").replace(/\+/g, " ")).slice(0, 64); } catch (e) { continue; }
        /* управляющие символы и одиночные суррогаты сервер отвергает (422): такое поле не отправляем */
        if (v && !/[\u0000-\u001f\u007f-\u009f\ud800-\udfff]/.test(v)) out[k] = v;
      }
    }
    /* нет utm_source, но пришли с соседнего сайта *.podlevskikh.com: источник = его хост */
    if (!out.utm_source && !out.utm_medium) {
      var h = /^https?:\/\/([a-z0-9.-]+)(?::[0-9]+)?(?:[\/?#]|$)/i.exec(document.referrer || "");
      h = h ? h[1].toLowerCase() : "";
      if (/\.podlevskikh\.com$/.test(h) && h !== "tutor.podlevskikh.com") { out.utm_source = h.slice(0, 64); out.utm_medium = "referral"; }
    }
    return out;
  }
  function paramExam() {
    var m = /[?&]exam=([^&#]*)/.exec(location.search || ""), v = "";
    if (m) { try { v = decodeURIComponent(m[1]); } catch (e) { v = ""; } }
    if (v === "inf") v = "ege-informatics";   /* exam=inf — ссылки с python.podlevskikh.com */
    return has(EXAMS, v) ? v : "";
  }
  function init() {
    var sec = document.getElementById("zayavka"), form = document.getElementById("zayavka-form");
    if (!sec || !form) return;
    var page = sec.getAttribute("data-exam"), selExam = document.getElementById("zv-exam");
    var role = document.getElementById("zv-role"), email = document.getElementById("zv-email");
    var consent = document.getElementById("zv-consent"), btn = document.getElementById("zv-send");
    var msg = document.getElementById("zv-msg"), done = document.getElementById("zv-done");
    selExam.value = paramExam() || (has(EXAMS, page) ? page : "ege-physics");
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
