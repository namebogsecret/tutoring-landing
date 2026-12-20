/* /spasibo/: показывает блок подготовки под экзамен из ссылки формы (?exam=ege-physics&task=24&source=physics).
   Параметры читаются закрытыми списками, в разметку ничего из адреса не попадает кроме выбора готового блока.
   Без JS видны общий блок и список программ по всем экзаменам. */
(function () {
  "use strict";
  var q = location.search || "", m = /[?&]exam=([a-z-]{1,20})(&|#|$)/.exec(q), ex = m ? m[1] : "";
  var hit = null;
  Array.prototype.forEach.call(document.querySelectorAll(".thanks-exam[data-exam]"), function (el) {
    if (el.getAttribute("data-exam") === ex) hit = el;
  });
  if (!hit) return;
  hit.hidden = false;
  var g = document.getElementById("thanks-generic");
  if (g) g.hidden = true;
})();
