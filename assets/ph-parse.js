/* Разбор ph-параметров ссылки (physics / exam / calc / python → tutor): ЧИСТЫЙ модуль, без DOM и без обращения к location.
   Контракт: на вход строка запроса или объект, на выход только значения из закрытых списков (EXAMS, SUBJECTS, PAGE_EXAM, FROM),
   число задания 1..40 и метки [a-z0-9-]{1,60}. Любая другая строка (теги, пути, управляющие/bidi-символы, длинные значения)
   в результат не попадает. Повторный параметр (?exam=ege&exam=oge): берётся ПЕРВЫЙ. Подключается до ai-task-paste.js; source в ответе — только ключ FROM или ""; srcLabel — безопасная метка для текста. */
(function (root) {
  "use strict";
  var own = Object.prototype.hasOwnProperty;
  /* Параметры ссылки (physics/calc/exam-сайты): exam=ege|oge, subject=physics|math|informatics,
     task=1..40, source (приоритет) или utm_source; запасной вариант — utm_content=zadanie-N / oge-zadanie-N. Значения разбираются закрытыми
     списками и числом, в разметку попадают только через textContent/value. Мусор игнорируется. */
  var EXAMS = { ege: "ЕГЭ", oge: "ОГЭ" };
  var SUBJECTS = { physics: ["физика", "по физике"], math: ["математика", "по математике"], informatics: ["информатика", "по информатике"] };
  var PAGE_EXAM = { "ege-physics": "ege-physics", "ege-math": "ege-math", "ege-informatics": "ege-informatics",
    "oge-physics": "oge-physics", "oge-math": "oge-math", "oge-informatics": "oge-informatics" };
  /* Тип ошибки (err, запасной синоним mistake): закрытый список ключ → ярлык. В ответ попадает только ключ из списка. */
  var ERRS = { calc: "вычисления/арифметика", units: "единицы измерения", formula: "не та формула/закон",
    condition: "неверно понял условие", theory: "пробел в теории", sign: "знак/направление",
    graph: "чтение графика/рисунка", "answer-format": "формат ответа", code: "ошибка в коде (синтаксис)",
    logic: "логика алгоритма", time: "не хватило времени", other: "другое" };
  /* q — строка запроса ("?a=b" или "a=b") либо объект параметров; значение декодируется и обрезается по краям, кривое %-кодирование = "" */
  function qget(q, name) {
    if (q && typeof q === "object") {
      return Object.prototype.hasOwnProperty.call(q, name) && q[name] != null ? String(q[name]).trim() : "";
    }
    q = String(q || "");
    if (q.charAt(0) !== "?" && q.charAt(0) !== "&") q = "?" + q;
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(q);
    if (!m) return "";
    try { return decodeURIComponent(m[1].replace(/\+/g, " ")).trim(); } catch (e) { return ""; }
  }
  function normSource(v) {
    /* одиночные суррогаты, управляющие и bidi-символы вон; обрезка по кодпоинтам, не по UTF-16 */
    v = String(v || "").toLowerCase()
      .replace(/[\ud800-\udbff](?![\udc00-\udfff])|(^|[^\ud800-\udbff])[\udc00-\udfff]/g, "$1")
      .replace(/[\u0000-\u001f\u007f\u200e\u200f\u202a-\u202e\u2066-\u2069]/g, "").trim();
    if (!v) return "";
    /* метки мест на сайтах-источниках (physics-home, physics-hub, calc-postuplenie…) — тот же сайт: иначе врезка и счётчик пути теряются */
    if (/^physics([.\-_]|$)/.test(v)) return "physics";
    if (/^exam([.\-_]|$)/.test(v)) return "exam";
    if (/^(calc|calculators)([.\-_]|$)|^calc/.test(v)) return "calc";
    if (/^python([.\-_]|$)/.test(v)) return "python";
    var m = /^(activities|praxis|vuzy)([.\-_]|$)/.exec(v);   /* activities.podlevskikh.com, vuzy, praxis… */
    if (m) return m[1];
    return Array.from(v).slice(0, 40).join("");
  }
  /* Посадочная «задание N» (/oge-physics/zadanie-N/): форма несёт data-exam (ключ PAGE_EXAM) и data-task (номер
     по умолчанию, если в ссылке нет task и utm_content). Значения атрибутов тоже проходят закрытый список и число. */
  /* Чистый разбор (без DOM): query — строка запроса или объект; pageExam — ключ PAGE_EXAM страницы (по адресу либо data-exam),
     pageTask — data-task формы (номер по умолчанию). Возвращает {exam, subject, task, source} + служебные utask/uexam/from/pgkey. */
  function parsePh(query, pageExam, pageTask) {
    var qparam = function (k) { return qget(query, k); };
    var out = { exam: "", subject: "", task: 0, source: normSource(qparam("source")) || normSource(qparam("utm_source")) };
    /* source мусорный (не метка сайта-источника), а utm_source — наш сайт: берём utm_source, иначе заявка теряет источник */
    var us = normSource(qparam("utm_source"));
    if (!Object.prototype.hasOwnProperty.call(FROM, out.source) && Object.prototype.hasOwnProperty.call(FROM, us)) out.source = us;
    var e = qparam("exam").toLowerCase(), sj = qparam("subject").toLowerCase(), t = qparam("task");
    var uc = /^(oge-)?zadanie-(\d{1,2})$/.exec(qparam("utm_content").toLowerCase());
    var ft = pageTask == null ? "" : String(pageTask);
    if (!/^\d{1,2}$/.test(ft)) ft = "";
    if (e === "inf") { e = "ege"; sj = "informatics"; }   /* exam=inf — ссылки с python.podlevskikh.com: ЕГЭ информатика */
    if (!/^\d{1,2}$/.test(t)) t = uc ? uc[2] : "";
    var n = t ? parseInt(t, 10) : 0;
    out.utask = n >= 1 && n <= 40 ? n : 0;   /* номер только из ссылки (без номера страницы) — для атрибуции заявки */
    if ((n < 1 || n > 40) && ft) n = parseInt(ft, 10);   /* мусор или 0 в ссылке — номер страницы */
    if (n < 1 || n > 40) n = 0;
    if (!Object.prototype.hasOwnProperty.call(EXAMS, e)) e = "";
    if (!Object.prototype.hasOwnProperty.call(SUBJECTS, sj)) sj = "";
    var ek = qparam("err").toLowerCase() || qparam("mistake").toLowerCase();
    out.err = own.call(ERRS, ek) ? ek : "";
    out.errLabel = out.err ? ERRS[out.err] : "";
    out.uexam = e && sj ? e + "-" + sj : "";
    out.from = "";
    ["source", "utm_campaign", "utm_content"].forEach(function (k) {
      if (!out.from) { var c = qparam(k).toLowerCase(); if (/^[a-z0-9-]{1,60}$/.test(c)) out.from = c; }
    });
    /* экзамен: параметр exam > экзамен страницы > экзамен из utm_content (только для страниц без своего) */
    var pg = Object.prototype.hasOwnProperty.call(PAGE_EXAM, pageExam) ? PAGE_EXAM[pageExam] : "";
    out.pgkey = pg || "";
    if (pg) { if (!e) e = pg.split("-")[0]; if (!sj) sj = pg.split("-")[1]; }
    if (!e && uc) e = uc[1] ? "oge" : "ege";
    out.task = n; out.exam = e; out.subject = sj;
    /* source — только метка из закрытого списка FROM. Прочие метки (vk, tg…) нужны лишь как текст строки «Источник:» в заявке:
       srcLabel — та же метка (≤40 знаков), но без разметочных/служебных символов; с ними — пусто */
    out.srcLabel = /[<>"'`&\\\/=(){}\[\];:%@]/.test(out.source) ? "" : out.source;
    if (!own.call(FROM, out.source)) out.source = "";
    return out;
  }
  /* метки сайтов-источников (значение — человекочитаемый хост для врезки) */
  var FROM = { physics: "physics.podlevskikh.com", exam: "exam.podlevskikh.com", calc: "calc.podlevskikh.com", python: "python.podlevskikh.com",
    activities: "activities.podlevskikh.com", praxis: "praxis.podlevskikh.com", vuzy: "vuzy.podlevskikh.com" };
  var api = { parsePh: parsePh, normSource: normSource, qget: qget, EXAMS: EXAMS, ERRS: ERRS, SUBJECTS: SUBJECTS, PAGE_EXAM: PAGE_EXAM, FROM: FROM };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.TpPh = api;
})(typeof window !== "undefined" ? window : null);
