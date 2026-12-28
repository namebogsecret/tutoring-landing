/* Счётчик «живой посетитель» для английских страниц: копия блока из network-footer.js (stats.podlevskikh.com)
 * без навигатора сети — его подписи только русские. Имена событий те же, отчёты считают их вместе. */
(function () {
  'use strict';
  if (window.__pdlNetFooter) return;
  window.__pdlNetFooter = true;

  var STATS = 'https://stats.podlevskikh.com';

  function track(path) {
    // тот же бекон, что у site-analytics.js: sendBeacon переживает навигацию по клику
    try {
      var u = STATS + '/count?p=' + encodeURIComponent(path) + '&e=true';
      var sent = false;
      if (navigator.sendBeacon) sent = navigator.sendBeacon(u);
      if (!sent) (new Image()).src = u;
    } catch (e) {}
  }

  /* «Живой посетитель»: одно событие за загрузку при первом действии человека — в отличие от
   * запросов в логе, его не даёт бот с браузерным UA. Без cookie и query; геометрию на старте не читает.
   * <host>/alive-in@<path> — страница входа (пришли не с этого же хоста), иначе <host>/alive@<path>. */
  (function () {
    try {
      var host = location.hostname.replace(/^www\./, '');
      if (navigator.webdriver || !/(^|\.)podlevskikh\.com$/.test(host)) return;
      // сегмент, похожий на e-mail или токен, наружу не уходит
      var path = location.pathname.split('/').map(function (s) {
        return /@|%40/.test(s) || /^[A-Za-z0-9]{24,}$/.test(s) ? '_' : s;
      }).join('/'), from = ''; // путь запоминаем до переходов внутри SPA
      try { from = new URL(document.referrer).hostname.replace(/^www\./, ''); } catch (e) {}
      var name = host + (from === host ? '/alive@' : '/alive-in@') + path;
      var types = ['pointerdown', 'touchstart', 'keydown', 'wheel', 'scroll'];
      var opt = { capture: true, passive: true };
      var armed = false; // восстановление позиции и переход к якорю тоже дают scroll
      var arm = function () { setTimeout(function () { armed = true; }, 1000); };
      var seen = function (e) {
        if (!e.isTrusted) return;
        if (e.type === 'scroll' &&
            (!armed || location.hash || e.target !== document || !(window.scrollY > 0))) return;
        types.forEach(function (t) { document.removeEventListener(t, seen, opt); });
        track(name);
      };
      types.forEach(function (t) { document.addEventListener(t, seen, opt); });
      if (document.readyState === 'complete') arm(); else window.addEventListener('load', arm);
    } catch (e) {}
  })();
})();
