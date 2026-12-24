/* Подсветка блока страницы по номеру задания из ph-параметров (физика/калькуляторы/exam → tutor): недели программы (#programma),
   пункты структуры КИМ (#struktura) и плитка a.task-tile. Только классы и textContent; без сетевых запросов, событий и прокрутки.
   Зависит от window.TpPh (assets/ph-parse.js); подключается после ai-task-paste.js. Мусорный task / чужой экзамен — страница не меняется. */
(function (root) {
  "use strict";
  var DASH = "[\\u2013\\u2014\\-]";
  /* №a–b, №a, «Задания a–b» и перечисления «№13, 15, 16 и 17»; число, за которым идёт «балл…», в перечисление не входит */
  function coversTask(text, n) {
    text = String(text == null ? "" : text);
    n = parseInt(n, 10);
    if (!(n >= 1 && n <= 40)) return false;
    var re = new RegExp("(?:№|Задани[яе]\\s*№?)\\s*(\\d{1,2})(?:\\s*" + DASH + "\\s*(\\d{1,2}))?((?:\\s*(?:,|и)\\s*(?!№)\\d{1,2}(?:\\s*" + DASH + "\\s*\\d{1,2})?(?!\\d|\\s*балл))*)", "g");
    var m, hit = false;
    function rng(a, b) { a = parseInt(a, 10); b = b == null ? a : parseInt(b, 10); return n >= Math.min(a, b) && n <= Math.max(a, b); }
    while (!hit && (m = re.exec(text))) {
      if (rng(m[1], m[2])) { hit = true; break; }
      var tail = m[3] || "", t, re2 = new RegExp("(\\d{1,2})(?:\\s*" + DASH + "\\s*(\\d{1,2}))?", "g");
      while ((t = re2.exec(tail))) { if (rng(t[1], t[2])) { hit = true; break; } }
    }
    return hit;
  }

  function mark(li, n) {
    li.classList.add("ph-hit");
    var b = root.document.createElement("span");
    b.className = "ph-badge";
    b.textContent = "ваше задание №" + n;
    li.appendChild(b);
  }

  function sectionItems(h2) {
    var out = [], el = h2 && h2.nextElementSibling;
    while (el && el.tagName !== "H2") {
      if (el.tagName === "UL" || el.tagName === "OL") {
        var lis = el.children;
        for (var i = 0; i < lis.length; i++) if (lis[i].tagName === "LI") out.push(lis[i]);
      }
      el = el.nextElementSibling;
    }
    return out;
  }

  function relink(n) {
    var a = root.document.querySelector("#task-arrival a.cta-arrival");
    var href = a && a.getAttribute("href");
    if (!a || !href || !/#programma$/.test(href) || !root.document.getElementById("ph-week")) return false;
    a.setAttribute("href", "#ph-week");
    a.textContent = "Неделя программы с заданием " + n;
    return true;
  }

  function run() {
    var doc = root.document, Ph = root.TpPh;
    if (!doc || !Ph || typeof Ph.parsePh !== "function") return;
    var form = doc.getElementById("zayavka");
    var pageExam = form && form.getAttribute("data-exam");
    if (!pageExam) return;
    var pf = Ph.parsePh(root.location.search || "", pageExam, "");
    var n = pf && pf.task;
    if (!(n >= 1) || pf.exam + "-" + pf.subject !== pageExam) return;

    var first = null;
    sectionItems(doc.getElementById("programma")).forEach(function (li) {
      if (!coversTask(li.textContent, n)) return;
      mark(li, n);
      if (!first) first = li;
    });
    if (first && !doc.getElementById("ph-week")) first.id = "ph-week";
    sectionItems(doc.getElementById("struktura")).forEach(function (li) {
      if (coversTask(li.textContent, n)) mark(li, n);
    });
    var tiles = doc.querySelectorAll("a.task-tile");
    for (var i = 0; i < tiles.length; i++) {
      if (tiles[i].getAttribute("data-hub-tile") === pageExam + "-" + n) tiles[i].classList.add("ph-hit");
    }
    if (!relink(n)) root.addEventListener("load", function () { relink(n); });
  }

  if (root.document) {
    try { run(); } catch (e) {}
  }
  if (typeof module === "object" && module.exports) module.exports = { coversTask: coversTask };
})(typeof window !== "undefined" ? window : this);
