/* utm_campaign ссылок physics.podlevskikh.com/en/… → экзамен и тема заявки на /en/physics-tutor-online/. Чистый модуль без DOM.
   Метка = путь страницы: physics-<опыт>, physics-topics-<раздел>, physics-en-<экзамен>[-<статья>], physics-en-experiments-<опыт>.
   Наружу выходят только значения закрытых списков; новая страница physics без записи здесь даёт заявку без темы (сама метка
   всё равно уходит в utm_campaign). */
(function (root) {
  "use strict";
  var EXAMS = [[/^ib-physics(?:-|$)/, "ib"], [/^ap-physics(?:-(?:1|2|c))?(?:-|$)/, "ap"], [/^a-level-physics(?:-|$)/, "alevel"],
    [/^igcse-physics(?:-|$)/, "igcse"], [/^gcse-physics(?:-|$)/, "gcse"]];
  var TOPICS = {
    "brownian-motion": "Brownian motion", "buoyancy": "buoyancy", "carnot-cycle": "Carnot cycle", "casimir-effect": "Casimir effect",
    "circular": "circular motion", "collision": "collisions", "compton-effect": "Compton effect", "coulomb-law": "Coulomb's law",
    "de-broglie": "de Broglie waves", "double-pendulum": "double pendulum", "double-slit": "double-slit interference",
    "electric-circuit": "electric circuits", "freefall": "free fall", "gravitation": "gravitation", "gyroscope": "gyroscope",
    "heat-transfer": "heat transfer", "ideal-gas": "ideal gas", "inclined-plane": "inclined plane", "isoprocesses": "gas processes",
    "light-diffraction": "diffraction", "light-dispersion": "dispersion", "light-pressure": "light pressure",
    "magnetic-field": "magnetic fields", "n-body": "n-body problem", "nuclear-fission": "nuclear fission",
    "nuclear-fusion": "nuclear fusion", "ohms-law": "Ohm's law", "optics-lens": "lenses", "orbital": "orbital motion",
    "pendulum": "pendulum", "phase-transitions": "phase transitions", "photoelectric": "photoelectric effect",
    "projectile": "projectile motion", "pump": "pumps", "radioactive-decay": "radioactive decay", "spring": "mass on a spring",
    "standing-wave": "standing waves", "statics": "statics", "stern-gerlach": "Stern–Gerlach experiment",
    "thin-film": "thin-film interference", "transformer": "transformers", "twin-paradox": "twin paradox",
    "electricity": "electricity", "fluids": "fluids", "mechanics": "mechanics", "modern": "modern physics", "optics": "optics",
    "thermodynamics": "thermodynamics", "waves": "waves",
    "projectile-motion": "projectile motion", "stationary-waves": "stationary waves", "half-life": "half-life",
    "elastic-vs-inelastic-collisions": "collisions", "inclined-plane-friction": "inclined plane with friction"
  };
  function parse(campaign) {
    var s = String(campaign || "").toLowerCase(), out = { exam: "", topic: "" };
    if (!/^physics-[a-z0-9-]{1,90}$/.test(s)) return out;
    s = s.replace(/^physics-(?:en-)?(?:experiments-|topics-)?/, "");
    for (var i = 0; i < EXAMS.length; i++) {
      if (EXAMS[i][0].test(s)) { out.exam = EXAMS[i][1]; s = s.replace(EXAMS[i][0], ""); break; }
    }
    if (Object.prototype.hasOwnProperty.call(TOPICS, s)) out.topic = TOPICS[s];
    return out;
  }
  var api = { parse: parse, TOPICS: TOPICS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.TpEnTopics = api;
})(typeof window !== "undefined" ? window : null);
