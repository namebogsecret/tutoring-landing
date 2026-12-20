const test = require("node:test"), assert = require("node:assert"), fs = require("fs"), path = require("path"), vm = require("vm");
const sb = require("../../assets/start-block.js");
const code = fs.readFileSync(path.join(__dirname, "../../assets/ai-task-paste.js"), "utf8");

function send({ search = "", referrer = "", stored = null }, all = false) {
  const events = [], handlers = {};
  const el = (id) => ({ value: "task", setAttribute() {}, addEventListener: (t, f) => { handlers[id + t] = f; }, focus() {}, textContent: "" });
  const nodes = { textarea: el("ta"), "#task-mail": el("mail") };
  const form = { querySelector: (s) => nodes[s] || null, getAttribute: () => "a@b.c", hasAttribute: () => false, scrollIntoView() {} };
  const store = stored ? JSON.stringify({ text: "task", slug: stored, ts: Date.now() }) : null;
  vm.runInNewContext(code, {
    URL, Date, JSON, setTimeout() {},
    location: { search, pathname: "/exam-prep-online/", host: "t.test" },
    document: { referrer, URL: "https://t.test/exam-prep-online/", readyState: "complete", documentElement: { lang: "ru" },
      getElementById: (id) => (id === "task-intake" ? form : null) },
    window: { pdlCta: (n) => events.push(n), addEventListener() {} },
    localStorage: { getItem: () => store, removeItem() {} }, sessionStorage: { getItem: () => null, removeItem() {} },
  });
  handlers.mailclick({ preventDefault() {} });
  return all ? events : events.filter((n) => !/^lead-sent-/.test(n));   // lead-sent-* — отдельный тест ниже (tests/test_s9_thanks.py)
}

test("метка страницы-источника в имени события", () => {
  const ev = (o) => send(o)[0];
  assert.strictEqual(ev({}), "book-task-intake-mail-exam-prep-online");
  assert.strictEqual(ev({ stored: "ege-physics", search: "?utm_campaign=other" }), "book-task-intake-mail-ege-physics");
  assert.strictEqual(ev({ search: "?utm_campaign=top-ege-physics" }), "book-task-intake-mail-ege-physics");
  assert.strictEqual(ev({ referrer: "https://t.test/ege-math/" }), "book-task-intake-mail-ege-math");
  assert.strictEqual(ev({ referrer: "https://evil.test/x/" }), "book-task-intake-mail-exam-prep-online");
  assert.strictEqual(ev({ search: "?utm_campaign=cta-to-tutor-x" }), "book-task-intake-mail-exam-prep-online");
});

test("в имя события попадает только slug реальной страницы: почта, телефон, кириллица — нет", () => {
  const fallback = "book-task-intake-mail-exam-prep-online";
  const bad = ["ivan@example.com", "ivan%40example.com", "+79161234567", "%2B7916-123-45-67", "79161234567",
    "%D0%98%D0%B2%D0%B0%D0%BD", "Иван", "ivan-petrov", "paste-ivan-example-com", "ege-math-79161234567", "%E0%A4%A"];
  for (const v of bad) {
    for (const o of [{ search: "?utm_campaign=" + v }, { stored: v }, { referrer: "https://t.test/" + v + "/" }]) {
      assert.deepStrictEqual(send(o), [fallback], JSON.stringify(o));
    }
  }
  assert.strictEqual(send({ stored: "ivan@example.com", search: "?utm_campaign=diag-ege-math" })[0], "book-task-intake-mail-ege-math");
  for (const [v, want] of [["paste-ap-statistics-tutor-online", "ap-statistics-tutor-online"],
    ["tutor-answers-ege-physics-tutor-msu", "ege-physics-tutor-msu"], ["top-hub-en", "hub-en"]]) {
    assert.strictEqual(send({ search: "?utm_campaign=" + v })[0], "book-task-intake-mail-" + want);
  }
});

test("start-block: en ведёт на английские URL, ru не меняется", () => {
  const render = (lang, variant) => {
    let html = "";
    const el = { dataset: {}, getAttribute: () => null, setAttribute() {}, addEventListener() {},
      ownerDocument: { getElementById: () => true }, set innerHTML(v) { html = v; } };
    sb.mount(el, { lang, variant }, { location: { host: "x" } });
    return html;
  };
  assert.match(render("en"), /href="https:\/\/tutor\.podlevskikh\.com\/en\/physics-tutor-online\/\?/);
  assert.match(render("ru"), /href="https:\/\/tutor\.podlevskikh\.com\/\?/);
  assert.match(render("en", "lesson"), /\/answers\/russian-ege-physics-tutor-english-speaking\/\?/);
  assert.match(render("ru", "lesson"), /\/ege-physics\/\?/);
});

test("лид: одно событие lead-sent-<экзамен>-<источник>, источник по умолчанию site, экзамен any", () => {
  assert.deepStrictEqual(send({}, true), ["book-task-intake-mail-exam-prep-online", "lead-sent-any-site"]);
});
