const test = require("node:test"), assert = require("node:assert"), vm = require("vm"), fs = require("fs"), path = require("path");
const ab = require("../../assets/cta-ab.js");
const code = fs.readFileSync(path.join(__dirname, "../../assets/cta-ab.js"), "utf8");
const A = "Разобрать это задание", B = "Показать, где вы ошиблись";

function page({ search = "", id = null, noStorage = false, lang = "ru", io = false }) {
  const events = [], ls = {}, ss = {}, listeners = {}, btns = [{ textContent: "x" }, { textContent: "y" }, { textContent: "z" }];
  if (id) ls.tutor_ab_id = id;
  const el = (n) => ({ addEventListener: (t, f) => { listeners[n + ":" + t] = f; } });
  const els = { "zayavka-form": el("zf"), zayavka: el("sec"), "task-intake": el("ti"), "task-mail": el("mail") };
  let observed = [], cb = null;
  const win = {
    location: { search }, crypto: { getRandomValues: (a) => { for (let i = 0; i < a.length; i++) a[i] = (i * 37 + 11) & 255; return a; } },
    document: { readyState: "complete", documentElement: { lang }, getElementById: (i) => els[i] || null, querySelectorAll: () => btns },
    __tutorAbEmit: (n) => events.push(n), Uint8Array,
    localStorage: noStorage ? { getItem() { throw new Error("x"); }, setItem() { throw new Error("x"); } }
      : { getItem: (k) => (k in ls ? ls[k] : null), setItem: (k, v) => { ls[k] = v; } },
    sessionStorage: { getItem: (k) => ss[k] || null, setItem: (k, v) => { ss[k] = v; } },
  };
  if (io) win.IntersectionObserver = function (f) { cb = f; this.observe = (t) => observed.push(t); this.disconnect = () => {}; };
  win.window = win;
  vm.runInNewContext(code, win);
  return { win, events, ls, ss, btns, listeners, fire: () => cb([{ isIntersecting: true }]), observed };
}

test("контрольные значения хэшей", () => {
  assert.strictEqual(ab.fnv1a32(""), 0x811c9dc5);
  assert.strictEqual(ab.fnv1a32("a"), 0xe40c292c);
  assert.strictEqual(ab.fnv1a32("foobar"), 0xbf9cf968);
  assert.strictEqual(ab.fmix32(1), 0x514e28b7);
});

test("детерминизм: один id -> один вариант, id сохраняется", () => {
  const id = "0123456789abcdef";
  assert.strictEqual(ab.variantFor(id), ab.variantFor(id));
  const p1 = page({ id }), p2 = page({ id });
  assert.strictEqual(p1.win.tutorAb.variant, p2.win.tutorAb.variant);
  assert.strictEqual(p1.win.tutorAb.variant, ab.variantFor(id));
  const q = page({});
  assert.match(q.ls.tutor_ab_id, /^[0-9a-f]{16}$/);
  const bad = page({ id: "ZZZ" });
  assert.match(bad.ls.tutor_ab_id, /^[0-9a-f]{16}$/);
  assert.doesNotThrow(() => page({ noStorage: true }));
});

test("ab из URL приоритетнее и пишется в sessionStorage; мусор игнорируется", () => {
  const id = "0123456789abcdef", own = ab.variantFor(id), other = own === "a" ? "b" : "a";
  const p = page({ id, search: "?x=1&ab=cta-wording-" + other });
  assert.strictEqual(p.win.tutorAb.variant, other);
  assert.strictEqual(p.ss.tutor_ab_cta, other);
  for (const junk of ["?ab=cta-wording-c", "?ab=other-a", "?ab=cta-wording-ab", "?ab=", "?xab=cta-wording-a&y=1"]) {
    const q = page({ id, search: junk });
    assert.strictEqual(q.win.tutorAb.variant, own, junk);
    assert.strictEqual(q.ss.tutor_ab_cta, undefined, junk);
  }
});

test("текст ставится на все data-offer-cta; en-страницы не трогаем", () => {
  const p = page({ search: "?ab=cta-wording-b" });
  assert.deepStrictEqual(p.btns.map((b) => b.textContent), [B, B, B]);
  assert.deepStrictEqual(page({ search: "?ab=cta-wording-a" }).btns.map((b) => b.textContent), [A, A, A]);
  assert.deepStrictEqual(page({ search: "?ab=cta-wording-b", lang: "en" }).btns.map((b) => b.textContent), ["x", "y", "z"]);
});

test("ab-поле для POST /lead", () => {
  assert.strictEqual(page({ search: "?ab=cta-wording-b" }).win.tutorAb.ab, "cta-wording-b");
});

test("события shown (без IO сразу, с IO по вхождению, один раз) и click (один раз)", () => {
  const p = page({ search: "?ab=cta-wording-a" });
  assert.deepStrictEqual(p.events, ["tutor-ab-cta-wording-a-shown"]);
  p.listeners["zf:submit"](); p.listeners["zf:submit"](); p.listeners["mail:click"]();
  assert.deepStrictEqual(p.events, ["tutor-ab-cta-wording-a-shown", "tutor-ab-cta-wording-a-click"]);
  const q = page({ search: "?ab=cta-wording-b", io: true });
  assert.deepStrictEqual(q.events, []);
  assert.strictEqual(q.observed.length, 2);
  q.fire(); q.fire();
  assert.deepStrictEqual(q.events, ["tutor-ab-cta-wording-b-shown"]);
});

test("распределение на 2000 случайных id ~50/50", () => {
  let a = 0, s = 12345;
  const rnd = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s; };
  for (let i = 0; i < 2000; i++) {
    let id = ""; for (let j = 0; j < 2; j++) id += rnd().toString(16).padStart(8, "0");
    if (ab.variantFor(id) === "a") a++;
  }
  assert.ok(a > 900 && a < 1100, "a=" + a);
});

test("регресс: вариант из URL держится на сессию — следующая страница без ab берёт sessionStorage", () => {
  const id = "0123456789abcdef", own = ab.variantFor(id), other = own === "a" ? "b" : "a";
  const first = page({ id, search: "?ab=cta-wording-" + other });
  assert.strictEqual(first.ss.tutor_ab_cta, other);
  // вторая страница той же вкладки: ab в URL нет, sessionStorage тот же
  const code2 = page({ id });
  code2.ss.tutor_ab_cta = other;
  delete code2.win.tutorAb;
  code2.events.length = 0;
  ab.run(code2.win);
  assert.strictEqual(code2.win.tutorAb.variant, other);
  // мусор в sessionStorage игнорируется
  const junk = page({ id });
  junk.ss.tutor_ab_cta = "zzz";
  delete junk.win.tutorAb;
  ab.run(junk.win);
  assert.strictEqual(junk.win.tutorAb.variant, own);
});

test("регресс: ?lang=en — не участвует в эксперименте (текст не меняем, событий и ab нет)", () => {
  const p = page({ search: "?ab=cta-wording-b&lang=en" });
  assert.deepStrictEqual(p.btns.map((b) => b.textContent), ["x", "y", "z"]);
  assert.deepStrictEqual(p.events, []);
  assert.strictEqual(p.win.tutorAb.ab, "");
  const q = page({ lang: "en" });
  assert.deepStrictEqual(q.events, []);
  assert.strictEqual(q.win.tutorAb.ab, "");
});
