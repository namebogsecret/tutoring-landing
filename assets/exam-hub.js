/* Хаб «Репетитор по экзамену»: переписывает href кнопок выбора, перенося параметры источника
   (source, utm_*, task) на посадочную. Без JS ссылки работают как обычные. ES5. */
(function () {
  var KEYS = /^(?:(?:ege|oge)-(?:physics|math|informatics)|ege-math-base|ege-russian)$/;
  /* ключ -> путь посадочной и пара exam/subject (у базовой математики путь /ege-math-baza/) */
  var PATH = { "ege-math-base": "ege-math-baza" };
  var SUBJ = { "ege-math-base": ["ege", "math-base"], "ege-russian": ["ege", "russian"] };
  var CARRY = ["source", "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "task"];
  var ONLY_MATCH = { task: 1, utm_content: 1 };

  function clean(v) {
    var s = String(v).slice(0, 64);
    if (/[\u0000-\u001f\u007f-\u009f]/.test(s)) return null;
    if (/[\ud800-\udbff](?![\udc00-\udfff])|(?:^|[^\ud800-\udbff])[\udc00-\udfff]/.test(s)) return null;
    return s;
  }
  function parse(search) {
    var out = {}, parts = String(search || "").replace(/^\?/, "").split("&");
    for (var i = 0; i < parts.length; i++) {
      if (!parts[i]) continue;
      var eq = parts[i].indexOf("="), k, v;
      try {
        k = decodeURIComponent((eq < 0 ? parts[i] : parts[i].slice(0, eq)).replace(/\+/g, " "));
        v = eq < 0 ? "" : decodeURIComponent(parts[i].slice(eq + 1).replace(/\+/g, " "));
      } catch (e) { continue; }
      if (!Object.prototype.hasOwnProperty.call(out, k)) out[k] = v;
    }
    return out;
  }
  function incomingKey(q) {
    var e = (q.exam || "").toLowerCase(), s = (q.subject || "").toLowerCase();
    if (KEYS.test(e)) return e;
    if (e === "inf") return "ege-informatics";
    if (e === "ege" && s === "math" && (q.level || "").toLowerCase() === "base") return "ege-math-base";
    if (e === "ege" && (s === "russian" || s === "math-base")) return "ege-" + s;
    if ((e === "ege" || e === "oge") && /^(physics|math|informatics)$/.test(s)) return e + "-" + s;
    return "";
  }
  function refHost() {
    var m = String(document.referrer || "").match(/^https?:\/\/([^\/?#:]*)/i);
    if (!m) return "";
    var h = m[1].toLowerCase();
    return /\.podlevskikh\.com$/.test(h) && h !== "tutor.podlevskikh.com" ? h : "";
  }
  function init() {
    var q = parse(location.search), want = incomingKey(q), carried = {}, i, k;
    for (i = 0; i < CARRY.length; i++) {
      k = CARRY[i];
      if (Object.prototype.hasOwnProperty.call(q, k)) {
        var v = clean(q[k]);
        if (v !== null && v !== "" && (k !== "task" || /^[0-9]{1,2}$/.test(v))) carried[k] = v;
      }
    }
    if (!carried.source && !carried.utm_source) {
      var h = refHost();
      if (h) { carried.utm_source = h; carried.utm_medium = "referral"; }
    }
    var links = document.querySelectorAll("a.exam-hub-choice[data-exam-hub]");
    for (i = 0; i < links.length; i++) {
      var a = links[i], key = a.getAttribute("data-exam-hub");
      if (!KEYS.test(key)) continue;
      var p = SUBJ[key] || key.split("-"), match = key === want;
      var qs = "exam=" + p[0] + "&subject=" + p[1];
      for (var j = 0; j < CARRY.length; j++) {
        var n = CARRY[j];
        if (!Object.prototype.hasOwnProperty.call(carried, n)) continue;
        if (ONLY_MATCH[n] && !match) continue;
        qs += "&" + n + "=" + encodeURIComponent(carried[n]);
      }
      a.setAttribute("href", "/" + (PATH[key] || key) + "/?" + qs);
      if (match) a.className += " is-suggested";
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
