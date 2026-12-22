/* «Разобрать задачу из ИИ» (блок #ai-task-paste на страницах-ответах) и форма #task-intake на /exam-prep-online/.
   Страница-ответ: по клику (в т.ч. средней кнопкой и «открыть в новой вкладке») текст задачи кладётся в localStorage
   (ключ tutorTask, JSON {text, slug, ts}; запасной вариант при ошибке — sessionStorage); в адрес и в статистику он не
   попадает (событие шлёт site.js по data-tutor-src="paste-<slug>", без текста). Запись живёт 30 минут и стирается при
   подхвате. Пустое поле переход не блокирует, но стирает ранее сохранённый текст. Форма заявки: подхватывает запись,
   готовит письмо (mailto, тело не длиннее лимита адреса) и копирование. Текст пользователя вставляется только через
   value/textContent. Без JS блок и форма скрыты (hidden); при недоступном хранилище всё молча работает без переноса. */
(function () {
  "use strict";
  var KEY = "tutorTask", MAX = 2000, TTL = 30 * 60 * 1000, BODY_MAX = 1800;
  var CUT = "\u2026(текст обрезан, полный текст — в кнопке «Скопировать текст»)";
  /* Форма живёт на русской странице; читатель английских страниц-ответов приходит с ?lang=en. {a} = адрес репетитора. */
  var RU = {
    subj: "Задача из ИИ: ",
    long: "Текст длинный: в письмо войдёт только его начало. Лучше нажмите «Скопировать текст» и вставьте его в письмо целиком.",
    empty: "Сначала вставьте условие задачи.",
    mailed: "Если почта не открылась, нажмите «Скопировать текст» и отправьте его на {a}",
    copied: "Скопировано. Отправьте текст письмом на {a}",
    fail: "Не удалось скопировать: выделите текст, скопируйте вручную и отправьте на {a}"
  };
  var EN = {
    subj: "Problem from an AI chat: ",
    cut: "\u2026(text cut off, use the \u201cCopy text\u201d button for the full text)",
    long: "The text is long: only its beginning fits into the email. Press \u201cCopy text\u201d and paste it into the email in full.",
    empty: "Paste the problem statement first.",
    mailed: "If your mail app did not open, press \u201cCopy text\u201d and send it to {a}",
    copied: "Copied. Now email the text to {a}",
    fail: "Could not copy: select the text, copy it manually and send it to {a}",
    title: "Your problem",
    intro: "Paste the problem statement: it is stored only in your browser, for a short time, and is not sent anywhere until you send the email yourself.",
    mail: "Send by email",
    copy: "Copy text",
    addr: "Email: {a}. If your mail app did not open, copy the text and send it to this address from your own email: the reply will come there."
  };
  var booked = false, source = "direct";
  /* Страница-источник для метки события: slug из сохранённой записи, utm_campaign, своего referrer, иначе — путь
     страницы с формой. Принимается только slug реальной страницы сайта (закрытый список): имя события уходит в
     статистику и в git, поэтому произвольный текст из адреса (почта, телефон) в него попасть не должен. */
  /* SLUGS:begin — генерирует build.py из списка страниц, руками не править */
  var SLUGS = [
    "a-level-further-maths-edexcel-9fm0-tutor-online",
    "a-level-maths-edexcel-9ma0-tutor-online",
    "answers",
    "ap-calculus-ab-tutor-online",
    "ap-physics-1-2-c-chem-otlichayutsya",
    "ap-physics-1-tutor-online",
    "ap-physics-1-vs-2-vs-c-which-to-take",
    "ap-physics-calculus-onlajn-programma-grafik-mayskie-ekzameny",
    "ap-physics-tutor",
    "ap-physics-tutor-russian-speaking",
    "ap-precalculus-tutor-online",
    "ap-statistics-tutor-online",
    "best-ap-calculus-bc-tutor-online",
    "best-ib-math-aa-hl-tutor-online",
    "blog",
    "diagnostika-zadaniy",
    "ege-informatics",
    "ege-informatics-zadanie-19",
    "ege-informatics-zadanie-20",
    "ege-informatics-zadanie-21",
    "ege-informatics-zadanie-22",
    "ege-informatics-zadanie-23",
    "ege-informatics-zadanie-24",
    "ege-informatics-zadanie-25",
    "ege-informatics-zadanie-26",
    "ege-informatics-zadanie-27",
    "ege-math",
    "ege-math-zadanie-13",
    "ege-math-zadanie-14",
    "ege-math-zadanie-15",
    "ege-math-zadanie-16",
    "ege-math-zadanie-17",
    "ege-math-zadanie-18",
    "ege-math-zadanie-19",
    "ege-physics",
    "ege-physics-preparation-abroad-online",
    "ege-physics-tutor-msu",
    "ege-physics-tutor-online",
    "ege-physics-zadanie-21",
    "ege-physics-zadanie-22",
    "ege-physics-zadanie-23",
    "ege-physics-zadanie-24",
    "ege-physics-zadanie-25",
    "ege-physics-zadanie-26",
    "en",
    "exam-prep-online",
    "gcse-physics-aqa-8463-tutor-online",
    "home",
    "how-to-choose-ap-physics-1-tutor",
    "how-to-choose-ib-physics-hl-tutor",
    "hub",
    "hub-en",
    "ib-physics-hl-ili-sl-chto-vybrat",
    "ib-physics-hl-tutor-online",
    "ib-physics-hl-vs-sl-which-to-take",
    "ib-physics-paper-2",
    "ib-physics-tutor",
    "ib-physics-tutor-russian-speaking",
    "igcse-maths-0580-tutor-russian-speaking",
    "igcse-physics-0625",
    "igcse-physics-0625-tutor-russian",
    "igcse-physics-0625-tutor-russian-speaking",
    "inf-python",
    "kinematics-grafiki",
    "newton-zakony-zadachi",
    "oge-fizika-podgotovka-onlajn",
    "oge-informatics",
    "oge-informatics-zadanie-13",
    "oge-informatics-zadanie-14",
    "oge-informatics-zadanie-15",
    "oge-informatics-zadanie-16",
    "oge-math",
    "oge-math-zadanie-20",
    "oge-math-zadanie-21",
    "oge-math-zadanie-22",
    "oge-math-zadanie-23",
    "oge-math-zadanie-24",
    "oge-math-zadanie-25",
    "oge-physics",
    "oge-physics-zadanie-1",
    "oge-physics-zadanie-10",
    "oge-physics-zadanie-11",
    "oge-physics-zadanie-12",
    "oge-physics-zadanie-17",
    "oge-physics-zadanie-19",
    "oge-physics-zadanie-2",
    "oge-physics-zadanie-20",
    "oge-physics-zadanie-21",
    "oge-physics-zadanie-22",
    "oge-physics-zadanie-3",
    "oge-physics-zadanie-4",
    "oge-physics-zadanie-5",
    "oge-physics-zadanie-6",
    "oge-physics-zadanie-7",
    "oge-physics-zadanie-8",
    "oge-physics-zadanie-9",
    "olimpiadnaya-fizika-podgotovka-tehnicheskie-vuzy-onlajn",
    "olympiad-physics",
    "physics-tutor-online",
    "podgotovka-a-level-ib-fizika-onlajn",
    "podgotovka-ege-fizika-2027-plan-po-mesyacam",
    "podgotovka-ege-fizika-za-rubezhom",
    "podgotovka-ege-matematika-profil-2027-plan",
    "podgotovka-fizika-zarubezhnye-vuzy-ucas-oxford-cambridge-onlajn",
    "podgotovka-igcse-fizika-matematika-onlajn",
    "podgotovka-sat-math-act-science-onlajn",
    "repetitor-ap-calculus-na-russkom",
    "repetitor-ap-physics-na-russkom",
    "repetitor-fizika-ege-msu",
    "repetitor-fizika-ege-online",
    "repetitor-ib-math-aa-online-russkoyazychnyj",
    "repetitor-ib-physics-russkoyazychnyj",
    "repetitor-igcse-fizika-0625-na-russkom",
    "repetitor-igcse-matematika-0580-na-russkom",
    "repetitor-po-ekzamenu",
    "russian-ege-physics-tutor-english-speaking",
    "russian-tutor-abroad",
    "spasibo",
    "step-maths-cambridge-tutor-online",
    "vladimir-podlevskikh-physics-tutor"
  ];
  /* SLUGS:end */
  function clean(s) {
    s = String(s || "").toLowerCase().replace(/^(?:(?:top|paste|diag|pillar|tutor-answers|answers)-)+/, "");
    return SLUGS.indexOf(s) >= 0 ? s : "";
  }
  function pathSlug(path) {
    var a = String(path || "").replace(/index\.html$/, "").split("/").filter(Boolean);
    var last = a[a.length - 1] || "home";
    /* посадочная «задание N»: /oge-physics/zadanie-21/ → oge-physics-zadanie-21 (зеркало page_slug в build.py) */
    if (a.length > 1 && /^zadanie-\d{1,2}$/.test(last)) last = a[a.length - 2] + "-" + last;
    /* посадочная «Репетитор по информатике (Python)»: не «python» — так называется внешний источник (source=python) */
    if (a.length === 2 && a[0] === "ege-informatics" && last === "python") last = "inf-python";
    return clean(last);
  }
  function sourceSlug(stored) {
    var c = /[?&]utm_campaign=([^&#]*)/.exec(location.search || ""), ref = "";
    try {
      var u = new URL(document.referrer);
      if (u.host === location.host && u.pathname !== location.pathname) ref = pathSlug(u.pathname);
    } catch (e) {}
    return clean(stored) || clean(c && c[1]) || ref || pathSlug(location.pathname) || "direct";
  }
  /* одно событие записи на загрузку страницы; текст задачи в путь не идёт */
  function book(channel) {
    if (booked || !window.pdlCta) return;
    booked = true;
    window.pdlCta("book-task-intake-" + channel + "-" + source);
    pathEvent("form");
    leadEvent();
    thanksSent();
  }
  /* Событие заявки «lead-<сайт>-<экзамен>[-z<N>]»: один раз на загрузку, имя собрано из скрытых полей формы
     (закрытые списки и число), поэтому только [a-z0-9-]. Существующие book-/path- события не трогаем. */
  var leadForm = null, leadSent = false;
  function leadVal(name) { var el = leadForm && leadForm.elements ? leadForm.elements[name] : null; return el ? String(el.value || "") : ""; }
  function leadEvent() {
    if (leadSent || !leadForm || !window.pdlCta) return;
    leadSent = true;
    var task = leadVal("lead_task");
    window.pdlCta("lead-" + (leadVal("lead_src") || "site") + "-" + (leadVal("lead_exam") || "any") + (task ? "-z" + task : ""));
  }
  /* «Лид отправлен»: событие lead-sent-<экзамен>-<источник врезки> один раз на загрузку страницы, в тот же момент, что и
     book-task-intake-* / path-form-* (это одно действие человека, в сводках не складывать). Экзамен — из закрытого списка
     (ege|oge[-physics|math|informatics]) или any; источник — physics|exam|calc|python или site. Затем под формой
     появляется ссылка на /spasibo/ с теми же exam/task/source. */
  var thanks = null;
  function thanksSent() {
    if (!thanks || thanks.sent) return;
    thanks.sent = true;
    var c = thanks.ctx();
    if (window.pdlCta) window.pdlCta("lead-sent-" + c.exam + "-" + c.src);
    if (thanks.show) thanks.show(c);
  }
  /* Сквозной счётчик пути «врезка → Программа по неделям → форма» по сайту-источнику (physics/exam/calc/python):
     события path-arrival-<src>, path-program-<src>, path-form-<src>. Каждый шаг считается один раз на «визит» — окно
     30 минут в localStorage (общее для вкладок: клик «открыть в новой вкладке» и обновление страницы вторую запись не
     дают); при отказе хранилища — один раз за загрузку страницы. Источник — только из закрытого списка FROM, в хранилище
     лежат метка времени и этот источник; ПДн и текст задачи в событие и хранилище не идут. */
  var pathSrc = "", pathMem = {}, PATH_TTL = 30 * 60 * 1000;
  function pathGet(k) { try { var t = parseInt(localStorage.getItem(k), 10); return t > 0 && Date.now() - t < PATH_TTL ? t : 0; } catch (e) { return 0; } }
  function pathEvent(step) {
    if (!pathSrc || !window.pdlCta) return;
    var k = "tpPath:" + step + ":" + pathSrc, seen = !!pathMem[k] || !!pathGet(k);
    pathMem[k] = 1;
    try { if (!seen) localStorage.setItem(k, String(Date.now())); } catch (e) {}
    if (!seen) window.pdlCta("path-" + step + "-" + pathSrc);
  }
  /* Атрибуция «первого касания на 30 минут»: при приходе с меткой сайта-источника в localStorage (tpPathSrc) кладётся
     «src|время|exam|task|from» — одна запись. На другой странице без параметров поля берутся из неё; свежие
     параметры ссылки важнее сохранённых. Все значения проходят закрытые списки/regex (и при чтении из хранилища тоже). */
  var LEAD_EXAMS = { "ege-physics": 1, "ege-math": 1, "ege-informatics": 1, "oge-physics": 1, "oge-math": 1, "oge-informatics": 1 };
  function leadExam(v) { return Object.prototype.hasOwnProperty.call(LEAD_EXAMS, v) ? v : ""; }
  function leadTask(v) { v = /^\d{1,2}$/.test(String(v)) ? parseInt(v, 10) : 0; return v >= 1 && v <= 40 ? v : 0; }
  function leadFrom(v) { v = String(v || "").toLowerCase(); return /^[a-z0-9-]{1,60}$/.test(v) ? v : ""; }
  function leadAttrib(pf) {
    var own = Object.prototype.hasOwnProperty, fresh = own.call(FROM, pf.source), old = null;
    try {
      var m = String(localStorage.getItem("tpPathSrc") || "").split("|");
      if (m.length >= 2 && own.call(FROM, m[0]) && Date.now() - parseInt(m[1], 10) < PATH_TTL)
        old = { src: m[0], exam: leadExam(m[2]), task: leadTask(m[3]), from: leadFrom(m[4]) };
    } catch (e) {}
    var src = fresh ? pf.source : old ? old.src : "site";
    var keep = old && old.src === src ? old : { exam: "", task: 0, from: "" };
    var ux = leadExam(pf.uexam), ut = leadTask(pf.utask), uf = leadFrom(pf.from);
    var r = { src: src, exam: ux, task: ut, from: uf };
    if (!fresh && old) { r.exam = ux || keep.exam; r.task = ut || keep.task; r.from = uf || keep.from; }
    if (fresh) { r.exam = ux || keep.exam || leadExam(pf.pgkey); r.task = leadTask(pf.task) || keep.task; r.from = uf || keep.from; }
    else if (!old) { r.exam = ux || leadExam(pf.pgkey); r.task = leadTask(pf.task); }
    else if (!r.exam) r.exam = leadExam(pf.pgkey);
    if (fresh) {
      try { localStorage.setItem("tpPathSrc", [src, Date.now(), r.exam, r.task || "", r.from].join("|")); } catch (e) {}
    }
    r.exam = r.exam || "any";
    return r;
  }
  /* скрытые поля формы: значения только через .value, имена и значения из закрытых списков */
  function leadFields(form, lead) {
    [["lead_src", lead.src], ["lead_exam", lead.exam], ["lead_task", lead.task ? String(lead.task) : ""], ["lead_from", lead.from]].forEach(function (kv) {
      var el = form.querySelector('input[name="' + kv[0] + '"]');
      if (!el) { el = document.createElement("input"); el.type = "hidden"; el.name = kv[0]; form.appendChild(el); }
      el.value = kv[1];
    });
  }
  function markEnglishLinks() {
    if (document.documentElement.lang !== "en") return;
    Array.prototype.forEach.call(document.querySelectorAll('a[href*="/exam-prep-online/"]'), function (a) {
      try {
        var u = new URL(a.getAttribute("href"), document.baseURI);
        if (u.host !== location.host) return;
        u.searchParams.set("lang", "en");
        a.setAttribute("href", u.pathname + u.search + u.hash);
      } catch (e) {}
    });
  }

  function drop() {
    try { localStorage.removeItem(KEY); } catch (e) {}
    try { sessionStorage.removeItem(KEY); } catch (e) {}
  }
  function store(text, slug) {
    var v = JSON.stringify({ text: text, slug: slug, ts: Date.now() });
    try { localStorage.setItem(KEY, v); return; } catch (e) {}
    try { sessionStorage.setItem(KEY, v); } catch (e) {}
  }
  function raw() {
    var r = null;
    try { r = localStorage.getItem(KEY); } catch (e) {}
    if (!r) { try { r = sessionStorage.getItem(KEY); } catch (e) {} }
    return r;
  }
  function take() {
    var r = raw(), o = null;
    drop();
    if (!r) return null;
    try { o = JSON.parse(r); } catch (e) { return null; }
    if (!o || typeof o.text !== "string" || typeof o.ts !== "number") return null;
    var age = Date.now() - o.ts;
    if (age < 0 || age > TTL) return null;
    return { text: o.text.slice(0, MAX), slug: typeof o.slug === "string" ? o.slug.slice(0, 120) : "" };
  }
  function mailBody(t, CUT, reserve) {
    var max = BODY_MAX - (reserve || 0);
    if (encodeURIComponent(t).length <= max) return { body: t, cut: false };
    var lo = 0, hi = t.length;
    while (lo < hi) {
      var mid = (lo + hi + 1) >> 1, c = t.charCodeAt(mid - 1);
      var part = t.slice(0, mid - ((c >= 0xD800 && c <= 0xDBFF) ? 1 : 0));
      if (encodeURIComponent(part + "\n" + CUT).length <= max) lo = mid; else hi = mid - 1;
    }
    var end = lo, last = t.charCodeAt(end - 1);
    if (last >= 0xD800 && last <= 0xDBFF) end--;
    return { body: t.slice(0, end) + "\n" + CUT, cut: true };
  }

  /* Предзаполнение формы по параметрам ссылки (physics/calc/exam-сайты): exam=ege|oge, subject=physics|math|informatics|russian,
     task=1..40, source (приоритет) или utm_source; запасной вариант — utm_content=zadanie-N / oge-zadanie-N. Значения разбираются закрытыми
     списками и числом, в разметку попадают только через textContent/value. Мусор игнорируется. */
  var EXAMS = { ege: "ЕГЭ", oge: "ОГЭ" };
  var SUBJECTS = { physics: ["физика", "по физике"], math: ["математика", "по математике"], informatics: ["информатика", "по информатике"], russian: ["русский язык", "по русскому языку"] };
  var PAGE_EXAM = { "ege-physics": "ege-physics", "ege-math": "ege-math", "ege-informatics": "ege-informatics",
    "oge-physics": "oge-physics", "oge-math": "oge-math", "oge-informatics": "oge-informatics" };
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
    return out;
  }
  function prefill(form) {
    var fe = form && form.getAttribute("data-exam") || "", ft = form && form.getAttribute("data-task") || "";
    if (!Object.prototype.hasOwnProperty.call(PAGE_EXAM, fe)) fe = "";
    var ps = pathSlug(location.pathname);
    /* адрес страницы приоритетнее data-exam */
    return parsePh(location.search || "", Object.prototype.hasOwnProperty.call(PAGE_EXAM, ps) ? ps : fe, ft);
  }

  function initPaste(box) {
    var ta = box.querySelector("textarea");
    var link = box.querySelector("a[data-tutor-src]");
    if (!ta || !link) return;
    box.hidden = false;
    var save = function () {
      var text = ta.value.slice(0, MAX);
      if (text.replace(/\s+/g, "") !== "") store(text, box.getAttribute("data-slug") || ""); else drop();
    };
    /* click покрывает и Enter по ссылке, и Ctrl/Cmd+клик; auxclick — средняя кнопка; contextmenu — «открыть в новой вкладке» */
    link.addEventListener("click", save);
    link.addEventListener("auxclick", function (e) { if (e.button === 1) save(); });
    link.addEventListener("contextmenu", save);
  }

  /* поля «Экзамен» и «Номер задания» и заголовок «Репетитор по заданию N»: создаются только при корректном task */
  function buildTaskFields(form, ta, pf, onChange) {
    var h3 = form.querySelector("h3"), box = document.createElement("p");
    var sel = document.createElement("select"), pick = form.hasAttribute("data-task-pick");
    var num = document.createElement(pick ? "select" : "input");
    sel.id = "task-exam"; sel.setAttribute("aria-label", "Экзамен");
    num.id = "task-number"; num.setAttribute("aria-label", "Номер задания");
    if (!pick) { num.type = "number"; num.min = "1"; num.max = "40"; }
    var blank = document.createElement("option"); blank.value = ""; blank.textContent = "Экзамен не выбран"; sel.appendChild(blank);
    Object.keys(EXAMS).forEach(function (e) {
      var oe = document.createElement("option"); oe.value = e; oe.textContent = EXAMS[e] + ", предмет не указан"; sel.appendChild(oe);
      Object.keys(SUBJECTS).forEach(function (sj) {
        var o = document.createElement("option"); o.value = e + "-" + sj; o.textContent = EXAMS[e] + " " + SUBJECTS[sj][0]; sel.appendChild(o);
      });
    });
    if (pf.exam) sel.value = pf.subject ? pf.exam + "-" + pf.subject : pf.exam;
    if (pick) {
      /* посадочная с выбором номера (data-task-pick): список 2–27 + номер из ссылки, если он вне списка */
      var nums = [];
      for (var i = 2; i <= 27; i++) nums.push(i);
      if (pf.task && nums.indexOf(pf.task) < 0) nums.push(pf.task);
      var nb = document.createElement("option"); nb.value = ""; nb.textContent = "Номер не выбран"; num.appendChild(nb);
      nums.forEach(function (i) { var o = document.createElement("option"); o.value = String(i); o.textContent = String(i); num.appendChild(o); });
      num.value = pf.task ? String(pf.task) : "";
    } else num.value = String(pf.task);
    var l1 = document.createElement("label"), l2 = document.createElement("label");
    l1.textContent = "Экзамен: "; l1.appendChild(sel);
    l2.textContent = " Номер задания: "; l2.appendChild(num);
    box.className = "task-fields"; box.appendChild(l1); box.appendChild(l2);
    ta.parentNode.parentNode.insertBefore(box, ta.parentNode);
    function title() {
      var n = parseInt(num.value, 10), ok = n >= 1 && n <= 40, ex = sel.value ? sel.value.split("-") : null;
      var t = ok ? "Репетитор по заданию " + n : "Ваша задача";
      if (ok && ex) t += " " + EXAMS[ex[0]] + (ex[1] ? " " + SUBJECTS[ex[1]][1] : "");
      if (h3) h3.textContent = t;
      onChange();
    }
    sel.addEventListener("change", title); num.addEventListener("input", title); num.addEventListener("change", title);
    title();
    return { sel: sel, num: num };
  }

  /* Врезка «вы с разбора задания N» для пришедших с physics/exam/calc: только textContent, ссылка строится из закрытого
     списка страниц (никакой строки из адреса в href не попадает). Без task или с чужим source — врезки нет. */
  var FROM = { physics: "physics.podlevskikh.com", exam: "exam.podlevskikh.com", calc: "calc.podlevskikh.com", python: "python.podlevskikh.com" };
  var PROGRAM = { "ege-physics": 1, "ege-math": 1, "ege-informatics": 1, "oge-physics": 1, "oge-math": 1,
    "oge-informatics": 1 };
  function arrivalNote(pf) {
    if (!Object.prototype.hasOwnProperty.call(FROM, pf.source)) return;
    if (document.getElementById("task-arrival")) return;
    var h1 = document.querySelector("main h1") || document.querySelector("h1");
    if (!h1 || !h1.parentNode) return;
    var key = pf.exam && pf.subject ? pf.exam + "-" + pf.subject : "";
    var here = pathSlug(location.pathname), box = document.createElement("p");
    box.id = "task-arrival"; box.className = "task-arrival";
    var what = "задания " + pf.task + (pf.exam ? " " + EXAMS[pf.exam] : "") + (pf.subject ? " " + SUBJECTS[pf.subject][1] : "");
    /* без номера задания (ссылка с главной/хаба сайта-источника): короткий вариант, предзаполнение формы не затрагивается */
    box.appendChild(document.createTextNode(here === "inf-python"
      ? "Вы с " + FROM[pf.source] + " (ЕГЭ информатика). Помогу с " + (pf.task ? "заданием " + pf.task : "заданиями") + " лично: форма ниже. "
      : pf.task
      ? "Вы с разбора " + what + " на " + FROM[pf.source] + ". Помогу с таким заданием лично: форма ниже. "
      : "Вы с " + FROM[pf.source] + (pf.exam ? " (" + EXAMS[pf.exam] + (pf.subject ? " " + SUBJECTS[pf.subject][0] : "") + ")" : "") + ". Помогу с заданиями лично: форма ниже. "));
    if (Object.prototype.hasOwnProperty.call(PROGRAM, key)) {
      var a = document.createElement("a");
      a.href = (here === key ? "" : "/" + key + "/") + "#programma";
      a.className = "cta-arrival"; /* класс с «cta»: клик попадает в cta30:tutor (rr-funnel, cta_selectors); сессия считается один раз */
      a.textContent = "Программа подготовки по неделям";
      box.appendChild(a);
      a.addEventListener("click", function () { pathEvent("program"); });
      a.addEventListener("auxclick", function (e) { if (e.button === 1) pathEvent("program"); });
    }
    h1.parentNode.insertBefore(box, h1.nextSibling);
    pathEvent("arrival");
  }

  function initIntake(form) {
    var ta = form.querySelector("textarea");
    var mail = form.querySelector("#task-mail");
    var copy = form.querySelector("#task-copy");
    var note = form.querySelector("#task-copied");
    var hint = form.querySelector("#task-long");
    if (!ta || !mail) return;
    form.hidden = false;
    var slug = "";
    var got = take();
    if (got) { ta.value = got.text; slug = got.slug; }
    source = sourceSlug(slug);
    var addr = form.getAttribute("data-mail") || "";
    var en = /[?&]lang=en(&|$)/.test(location.search || "");
    var T = en ? EN : RU;
    var say = function (key) { if (note) note.textContent = T[key].replace("{a}", addr); };
    var blank = function () { return ta.value.replace(/\s+/g, "") === ""; };
    if (en) {
      var put = function (sel, text) { var el = form.querySelector(sel); if (el) el.textContent = text; };
      form.setAttribute("lang", "en");
      put("h3", EN.title); put("#task-intro", EN.intro); put("#task-mail", EN.mail); put("#task-copy", EN.copy);
      var where = form.querySelector("#task-addr");
      if (where) {
        var parts = EN.addr.split("{a}"), strong = document.createElement("strong");
        strong.textContent = addr;
        where.textContent = parts[0];
        where.appendChild(strong);
        where.appendChild(document.createTextNode(parts[1]));
      }
      ta.setAttribute("aria-label", EN.title);
    }
    var pf, selExam = null, numIn = null, lead = { src: "site", exam: "any", task: 0, from: "" };
    try { pf = prefill(form); } catch (e) { pf = { task: 0, source: "", exam: "", subject: "" }; }
    try { lead = leadAttrib(pf); } catch (e) {}
    try { leadFields(form, lead); leadForm = form; } catch (e) {}
    if (!en) { try { pathSrc = lead.src === "site" ? "" : lead.src; arrivalNote(pf); } catch (e) {} }
    /* посадочная «Python»: событие формы различимо — inf-python (внутренний вход) / inf-python-from-<сайт> (внешняя ссылка) */
    if (pathSlug(location.pathname) === "inf-python")
      source = Object.prototype.hasOwnProperty.call(FROM, pf.source) ? "inf-python-from-" + pf.source : "inf-python";
    var pickNum = form.hasAttribute("data-task-pick");
    if ((pf.task || pickNum) && !en) {
      var f = buildTaskFields(form, ta, pf, function () { refresh(); });
      selExam = f.sel; numIn = f.num;
    }
    /* строка для тела письма: экзамен, номер задания, источник; пусто, если параметров нет */
    function meta() {
      var lines = [];
      if ((pf.task || pickNum) && !en) {
        var ex = selExam ? selExam.value : "", nv = numIn ? parseInt(numIn.value, 10) : pf.task;
        var ep = ex ? ex.split("-") : [], lb = ex ? EXAMS[ep[0]] + (ep[1] ? " " + SUBJECTS[ep[1]][0] : "") : "";
        var part = [];
        if (lb) part.push(lb);
        if (nv >= 1 && nv <= 40) part.push("№" + nv);
        if (part.length) lines.push("Задание: " + part.join(", "));
      }
      if (!en && lead.src !== "site") {
        var lp = [FROM[lead.src]], lx = lead.exam.split("-");
        if (lx.length === 2) lp.push(EXAMS[lx[0]] + " " + SUBJECTS[lx[1]][0]);
        if (lead.task) lp.push("задание " + lead.task);
        if (lead.from) lp.push(lead.from);
        lines.push("Источник: " + lp.join(" \u00b7 "));
      } else if (pf.task && !en && pf.source) lines.push("Источник: " + pf.source);
      return lines.join("\n");
    }
    function withMeta(t) { var mm = ""; try { mm = meta(); encodeURIComponent(mm); } catch (e) {} return mm ? t + "\n\n" + mm : t; }
    function refresh() {
      var subj = T.subj + (slug || "exam-prep");
      var mm = "", m;
      try { mm = meta(); encodeURIComponent(mm); } catch (e) { mm = ""; }
      m = mailBody(ta.value, en ? EN.cut : CUT, mm ? encodeURIComponent("\n\n" + mm).length : 0);
      mail.setAttribute("href", "mailto:" + addr + "?subject=" + encodeURIComponent(subj) + "&body=" + encodeURIComponent(m.body + (mm ? "\n\n" + mm : "")));
      if (hint) {
        hint.textContent = m.cut ? T.long : "";
        hint.hidden = !m.cut;
      }
    }
    thanks = {
      sent: false,
      ctx: function () {
        var ex = selExam ? selExam.value : "";
        if (!ex) { var pg = PAGE_EXAM[pathSlug(location.pathname)]; ex = pg || (pf.exam ? (pf.subject ? pf.exam + "-" + pf.subject : pf.exam) : ""); }
        if (!/^(ege|oge)(-(physics|math|informatics))?$/.test(ex)) ex = "any";
        var nv = numIn ? parseInt(numIn.value, 10) : pf.task;
        return { exam: ex, task: nv >= 1 && nv <= 40 ? nv : 0, src: Object.prototype.hasOwnProperty.call(FROM, pathSrc) && pathSrc ? pathSrc : "site" };
      },
      show: en ? null : function (c) {
        if (!note || document.getElementById("task-next")) return;
        var box = document.createElement("p"), a = document.createElement("a");
        box.id = "task-next"; box.className = "task-next";
        a.href = "/spasibo/?exam=" + c.exam + (c.task ? "&task=" + c.task : "") + (c.src !== "site" ? "&source=" + c.src : "");
        a.textContent = "Что дальше: срок ответа и подготовка к занятию";
        box.appendChild(document.createTextNode("Письмо готово. "));
        box.appendChild(a);
        note.parentNode.parentNode.insertBefore(box, note.parentNode.nextSibling);
      }
    };
    ta.addEventListener("input", function () { if (note) note.textContent = ""; refresh(); });
    refresh();
    mail.addEventListener("click", function (e) {
      if (blank()) { e.preventDefault(); say("empty"); ta.focus(); return; }
      say("mailed"); book("mail");
    });
    if (copy) copy.addEventListener("click", function () {
      if (blank()) { say("empty"); ta.focus(); return; }
      var done = function (ok) { say(ok ? "copied" : "fail"); if (ok) book("copy"); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(withMeta(ta.value)).then(function () { done(true); }, function () { done(false); });
      } else {
        try { ta.select(); done(document.execCommand("copy")); } catch (e) { done(false); }
      }
    });
    arrive(form, ta, /[?&]utm_medium=ai-task-paste(&|$)/.test(location.search || ""));
  }

  /* Приход по ссылке с хешем: форма встаёт под липкую шапку. Родной переход по хешу гонится с появлением формы
     (она была hidden) и сдвигом вёрстки, поэтому ставим позицию после load, шрифтов и ещё раз чуть позже —
     пока человек сам не начал прокручивать или нажимать. */
  function arrive(form, ta, focus) {
    if (!focus && !/#(razbor-zapros|task-intake)$/.test(document.URL)) return;
    try { var n = performance.getEntriesByType("navigation")[0]; if (n && n.type !== "navigate") return; } catch (e) {}
    var touched = false;
    ["touchstart", "wheel", "keydown", "pointerdown"].forEach(function (t) {
      window.addEventListener(t, function () { touched = true; }, { once: true, passive: true });
    });
    var place = function () { if (!touched) try { form.scrollIntoView({ block: "start", behavior: "instant" }); } catch (e) {} };
    var go = function () {
      setTimeout(function () { place(); if (focus && !touched) try { ta.focus({ preventScroll: true }); } catch (e) {} }, 0);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { setTimeout(place, 50); });
      setTimeout(place, 700);
    };
    if (document.readyState === "complete") go(); else window.addEventListener("load", go);
  }

  function run() {
    markEnglishLinks();
    var p = document.getElementById("ai-task-paste");
    if (p) initPaste(p);
    var f = document.getElementById("task-intake");
    if (f) initIntake(f);
  }
  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
  }
  /* для node-юнит-тестов (tests/test_s9_ph_parse_unit.py): в браузере module не определён */
  if (typeof module !== "undefined" && module.exports) module.exports = { parsePh: parsePh, normSource: normSource };
})();
