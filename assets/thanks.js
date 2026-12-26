/* /spasibo/: показывает блок подготовки под экзамен из ссылки формы (?exam=ege-physics&task=24&source=physics) и мини-самодиагностику
   из 5 вопросов. Параметры читаются закрытыми списками, в разметку ничего из адреса не попадает, кроме выбора готового блока и
   числа 1–40 (textContent). Ответы считаются в браузере и никуда не отправляются; в свою статистику уходят только события
   cta-thanks-quiz-<start|finish|cta>-… (имена из закрытых списков). Без JS видны общий блок и список программ. */
(function () {
  "use strict";
  var q = location.search || "";
  function param(name, re) { var m = new RegExp("[?&]" + name + "=(" + re + ")(&|#|$)").exec(q); return m ? m[1] : ""; }
  var ex = param("exam", "[a-z-]{1,20}"), src = param("source", "[a-z]{1,12}"), task = parseInt(param("task", "[0-9]{1,2}"), 10) || 0;
  if (!/^(physics|exam|calc|python|activities|praxis|vuzy)$/.test(src)) src = "site";
  var hit = null;
  Array.prototype.forEach.call(document.querySelectorAll(".thanks-exam[data-exam]"), function (el) {
    if (el.getAttribute("data-exam") === ex) hit = el;
  });
  if (hit) {
    hit.hidden = false;
    var g = document.getElementById("thanks-generic");
    if (g) g.hidden = true;
  }
  function ev(name) { try { if (window.pdlCta) window.pdlCta(name); } catch (e) {} }

  /* ---- мини-самодиагностика ---- */
  var quizKey = hit ? ex : "any", quiz = null;
  Array.prototype.forEach.call(document.querySelectorAll(".thanks-quiz[data-exam]"), function (el) {
    if (el.getAttribute("data-exam") === quizKey) quiz = el;
  });
  if (!quiz) return;
  quiz.hidden = false;
  var n = parseInt(quiz.getAttribute("data-n"), 10) || 0;
  var pages = (quiz.getAttribute("data-tasks") || "").split(",").filter(Boolean).map(Number);
  var taskOk = task >= 1 && task <= (n || 40) && !!n;   // номер из ссылки принимается только в пределах КИМ выбранного экзамена
  var tq = quiz.querySelector(".tq-task"), first = quiz.querySelector('.tq-q[data-q="1"]');
  if (taskOk && tq && first) {
    tq.hidden = false; first.hidden = true;
    tq.querySelector(".tq-n").textContent = String(task);
  }
  var FROM = { physics: "тренажёра по физике", exam: "сайта экзаменов", calc: "калькуляторов", python: "курса Python", activities: "каталога кружков", praxis: "тренажёра Praxis", vuzy: "справочника вузов" };
  var from = quiz.querySelector(".tq-from");
  if (from && FROM[src]) { from.textContent = "Вы пришли из " + FROM[src] + ": вопросы те же, результат поможет выбрать, с чего начать."; from.hidden = false; }
  var tag = quizKey + "-" + (taskOk ? "t" + task : "all") + "-" + src;
  var started = false;
  quiz.addEventListener("change", function (e) {
    if (!started && e.target && e.target.type === "radio") { started = true; ev("thanks-quiz-start-" + tag); }
  });
  var cta = quiz.querySelector(".tq-cta");
  if (cta) cta.addEventListener("click", function () { ev("thanks-quiz-cta-" + tag + "-" + (quiz.getAttribute("data-tier") || "none")); });
  var go = quiz.querySelector(".tq-go"), err = quiz.querySelector(".tq-err"), res = quiz.querySelector(".tq-result");
  if (go) go.addEventListener("click", function () {
    var items = quiz.querySelectorAll(".tq-q"), sum = 0, got = 0, used = 0;
    Array.prototype.forEach.call(items, function (li) {
      if (li.hidden) return;
      used++;
      var c = li.querySelector("input:checked");
      if (c) { got++; sum += parseInt(c.value, 10) || 0; }
    });
    if (got < used) { if (err) err.hidden = false; return; }
    if (err) err.hidden = true;
    var tier = sum <= 3 ? "ok" : sum <= 6 ? "mid" : "low";
    Array.prototype.forEach.call(quiz.querySelectorAll(".tq-tier"), function (p) { p.hidden = p.getAttribute("data-tier") !== tier; });
    var tl = quiz.querySelector(".tq-tasklink");
    if (tl) {
      var show = taskOk && pages.indexOf(task) >= 0 && sum > 3;   // ссылка на разбор — только если такая страница есть и есть куда расти
      tl.hidden = !show;
      if (show) {
        var a = tl.querySelector("a");
        a.setAttribute("href", "/" + quizKey + "/zadanie-" + task + "/");
        a.textContent = "Разбор задания №" + task + ": как решать и где теряют баллы";
      }
    }
    quiz.setAttribute("data-tier", tier);
    if (res) { res.hidden = false; try { res.focus(); } catch (e) {} }
    ev("thanks-quiz-finish-" + tag + "-" + tier);
  });
})();
