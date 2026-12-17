/* «Какое задание тянет баллы вниз» (/diagnostika-zadaniy/): самооценка по блокам заданий, подсчёт в браузере.
   Без запросов наружу и без хранения: ответы живут только в DOM. Данные блоков (вес, номера, ссылка, причина) лежат в data-атрибутах
   разметки, которую строит quiz_weak.py; в страницу попадает только textContent, href берётся из атрибута разметки.
   События — через window.pdlCta (site.js): quiz-weak-start-<экзамен> (первый ответ по экзамену, раз за визит),
   quiz-weak-finish-<экзамен> (первый показ итога, раз за визит). Клик «Репетитор по заданию N» считает общий обработчик
   site.js по data-tutor-src="quiz-<экзамен>-<N>" (cta-to-tutor-quiz-<экзамен>-<N>). Без JS блок скрыт (hidden). */
(function () {
  "use strict";
  var LOSS = [0, 1, 2];            /* уверенно / путаюсь / пропускаю: множитель веса задания */
  var MAX_SHOWN = 3;
  var EXAMS = ["ege-physics", "ege-math", "ege-informatics", "oge-physics", "oge-math"];
  var sent = {};                   /* "start-<exam>" / "finish-<exam>" → true: события не дублируются при смене экзамена */

  function cta(name) {
    if (sent[name]) return;
    sent[name] = true;
    try { if (typeof window.pdlCta === "function") window.pdlCta("quiz-weak-" + name); } catch (e) {}
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function param(name) {
    var m = new RegExp("[?&]" + name + "=([^&#]*)").exec(location.search || "");
    if (!m) return "";
    try { return decodeURIComponent(m[1].replace(/\+/g, " ")).trim().toLowerCase(); } catch (e) { return ""; }
  }

  function init(root) {
    var picks = root.querySelectorAll('input[name="quiz-exam"]');
    var panels = {};
    Array.prototype.forEach.call(root.querySelectorAll(".quiz-exam"), function (p) { panels[p.getAttribute("data-exam")] = p; });
    var hint = root.querySelector(".quiz-pick");
    var result = root.querySelector(".quiz-result");
    if (!picks.length || !result) return;
    root.hidden = false;
    var current = "";

    function answered(panel) {
      return panel.querySelectorAll(".quiz-q input:checked").length;
    }
    function refresh(panel) {
      var total = panel.querySelectorAll(".quiz-q").length, n = answered(panel);
      panel.querySelector(".quiz-progress").textContent = "Отвечено: " + n + " из " + total;
      panel.querySelector(".quiz-show").disabled = n < total;
    }
    function select(code) {
      if (!Object.prototype.hasOwnProperty.call(panels, code)) return;
      current = code;
      Array.prototype.forEach.call(picks, function (r) { r.checked = r.value === code; });
      Object.keys(panels).forEach(function (k) { panels[k].hidden = k !== code; });
      if (hint) hint.hidden = true;
      result.hidden = true;
      refresh(panels[code]);
    }

    function cards(panel) {
      var rows = [];
      Array.prototype.forEach.call(panel.querySelectorAll(".quiz-q"), function (q, i) {
        var picked = q.querySelector("input:checked");
        var v = picked ? parseInt(picked.value, 10) : 0;
        var w = parseInt(q.getAttribute("data-w"), 10) || 1;
        rows.push({ q: q, i: i, w: w, loss: w * (LOSS[v] || 0) });
      });
      rows = rows.filter(function (r) { return r.loss > 0; });
      rows.sort(function (a, b) { return b.loss - a.loss || b.w - a.w || a.i - b.i; });
      return rows.slice(0, MAX_SHOWN);
    }

    function render(code) {
      var panel = panels[code], label = panel.getAttribute("data-label"), total = panel.getAttribute("data-total");
      var rows = cards(panel);
      while (result.firstChild) result.removeChild(result.firstChild);
      result.appendChild(el("h2", "quiz-result-title", "Ваши слабые задания"));
      if (!rows.length) {
        result.appendChild(el("p", "", "По вашим ответам ни один блок заданий не выглядит слабым. Это самооценка: она может не совпасть с тем, как идёт решение настоящих задач. Проверить это проще всего на разборе вашей работы."));
        var all = el("a", "btn btn-primary btn-lg tap44 cta-quiz quiz-link", "Оставить заявку на разбор →");
        all.setAttribute("href", panel.getAttribute("data-hub") + "#zayavka");
        all.setAttribute("data-tutor-src", "quiz-" + code + "-all");
        result.appendChild(el("p", "quiz-link-wrap")).appendChild(all);
      } else {
        result.appendChild(el("p", "muted", label + ": блоки, где вероятнее всего уходят баллы, с учётом того, сколько баллов стоят задания."));
        var list = el("ol", "quiz-weak-list");
        rows.forEach(function (r) {
          var li = el("li", "quiz-weak-item");
          li.appendChild(el("h3", "", "Задания " + r.q.getAttribute("data-nums").replace(/^№/, "")));
          li.appendChild(el("p", "quiz-weak-q", r.q.querySelector(".quiz-qt").firstChild.textContent.trim()));
          li.appendChild(el("p", "", "Вместе до " + r.w + " из " + total + " первичных баллов. " + r.q.getAttribute("data-why")));
          var n = r.q.getAttribute("data-link");
          var a = el("a", "btn btn-primary btn-lg tap44 cta-quiz quiz-link", "Репетитор по заданию " + n + " →");
          a.setAttribute("href", r.q.getAttribute("data-href"));
          a.setAttribute("data-tutor-src", r.q.getAttribute("data-src"));
          li.appendChild(el("p", "quiz-link-wrap")).appendChild(a);
          list.appendChild(li);
        });
        result.appendChild(list);
      }
      result.hidden = false;
    }

    Array.prototype.forEach.call(picks, function (r) {
      r.addEventListener("change", function () { if (r.checked) select(r.value); });
    });
    root.addEventListener("change", function (ev) {
      var t = ev.target;
      if (!t || t.name === "quiz-exam" || !current) return;
      var panel = panels[current];
      refresh(panel);
      cta("start-" + current);
      if (!result.hidden && answered(panel) === panel.querySelectorAll(".quiz-q").length) render(current);   /* ответ изменён после итога: пересчёт */
    });
    Array.prototype.forEach.call(root.querySelectorAll(".quiz-show"), function (b) {
      b.addEventListener("click", function () {
        if (b.disabled || !current) return;
        render(current);
        cta("finish-" + current);
        try { result.focus({ preventScroll: true }); result.scrollIntoView({ block: "start" }); } catch (e) {}
      });
    });

    var pre = param("exam");
    if (EXAMS.indexOf(pre) >= 0) select(pre);
  }

  function run() {
    var root = document.getElementById("quiz-weak");
    if (root) init(root);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", run); else run();
})();
