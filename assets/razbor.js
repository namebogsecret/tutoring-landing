/* Приёмник /razbor/: метка «разобрать с репетитором» со справочников (exam/physics/calc/python) → карточка с предвыбором.
   Разбор — через window.tpZayavka (assets/zayavka.js: словарь EXAMS, paramExam, закрытый список источников); метка пишется
   в tpPathSrc тем же форматом «src|время|exam|task|from» (TTL 30 минут), который читает zayavka.js. Значения из адреса идут
   в разметку только как textContent/value/href из закрытых списков; редиректов нет. ES5. */
(function () {
  "use strict";
  var Z = window.tpZayavka;
  if (!Z) return;
  /* ключ -> [экзамен, предмет в предложном падеже, путь посадочной] */
  var CARD = {
    "ege-physics": ["ЕГЭ", "по физике", "ege-physics"],
    "ege-math": ["ЕГЭ", "по профильной математике", "ege-math"],
    "ege-math-base": ["ЕГЭ", "по базовой математике", "ege-math-baza"],
    "ege-informatics": ["ЕГЭ", "по информатике", "ege-informatics"],
    "ege-russian": ["ЕГЭ", "по русскому языку", "ege-russian"],
    "oge-physics": ["ОГЭ", "по физике", "oge-physics"],
    "oge-math": ["ОГЭ", "по математике", "oge-math"],
    "oge-informatics": ["ОГЭ", "по информатике", "oge-informatics"]
  };
  function repeated(name) {
    var parts = (location.search || "").replace(/^\?/, "").split("&"), n = 0;
    for (var i = 0; i < parts.length; i++) if (parts[i].split("=")[0] === name) n++;
    return n > 1;
  }
  function taskOf(v) { return /^[0-9]{1,2}$/.test(v) && parseInt(v, 10) >= 1 && parseInt(v, 10) <= 40 ? parseInt(v, 10) : 0; }
  function init() {
    var card = document.getElementById("razbor-card"), title = document.getElementById("razbor-title");
    var land = document.getElementById("razbor-landing"), sel = document.getElementById("zv-exam");
    if (!card || !title || !land) return;
    var key = "", task = 0, src = "";
    if (!(repeated("exam") || repeated("subject") || repeated("level"))) key = Z.paramExam() || Z.hubExam();
    if (key) {
      task = taskOf(Z.qs("task"));
      src = Z.qs("source").toLowerCase();
      if (src && Z.has(Z.FROM, src) && !repeated("source")) {
        try { localStorage.setItem("tpPathSrc", [src, Date.now(), key, task || "", ""].join("|")); } catch (e) {}
      }
    } else {
      Z.queryOff(true);   /* мусор в адресе: ни метка, ни utm, ни номер задания в заявку не идут */
      var pa = Z.pathAttr();
      if (pa && pa.exam) { key = pa.exam; task = pa.task; }
    }
    if (!key || !Z.has(CARD, key)) return;
    var c = CARD[key];
    title.textContent = "Репетитор по " + c[0] + " " + c[1] + (task ? ", задание " + task : "");
    land.setAttribute("href", "/" + c[2] + "/");
    land.setAttribute("data-razbor", key);
    if (sel) sel.value = key;
    card.hidden = false;
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
