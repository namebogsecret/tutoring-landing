"""События форм заявки (assets/zayavka.js): tutor-<zayavka|quiz>-form-<shown|start|sent>-<экзамен|all>[-t<N>]."""
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NODE = r"""
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8"), c = JSON.parse(process.argv[2]);
const log = [], el = {}, observers = [];
const mk = (id) => (el[id] = { id, value: "", checked: false, hidden: false, disabled: false, listeners: {}, textContent: "",
  getAttribute: (k) => (k === "data-exam" ? c.exam || null : k === "data-page" ? c.page || null : null),
  addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); }, focus() {}, appendChild() {}, insertBefore() {} });
const ids = c.form === "quiz" ? ["fs-lead", "zq-form", "zq-contact", "zq-consent", "zq-send", "zq-msg", "zq-done"]
  : ["zayavka", "zayavka-form", "zv-exam", "zv-role", "zv-email", "zv-consent", "zv-send", "zv-msg", "zv-done"];
ids.forEach(mk);
const window = {};
if (!c.noIO) window.IntersectionObserver = function (cb) { this.observe = (t) => observers.push({ cb, t }); this.disconnect = () => {}; };
else { window.innerHeight = 800; window.addEventListener = () => {}; }
const form = el[ids[1]];
form.getBoundingClientRect = () => ({ top: 10, bottom: 300, height: 290 });
vm.runInNewContext(code, {
  decodeURIComponent, encodeURIComponent, JSON, RegExp, Object, parseInt, window,
  location: { search: c.search || "", pathname: "/", host: "tutor.podlevskikh.com" },
  navigator: { sendBeacon: (u) => { if (c.broken) throw new Error("x"); log.push(decodeURIComponent(u.split("?p=")[1].split("&")[0])); return true; } },
  document: { readyState: "complete", referrer: "", getElementById: (id) => el[id] || null, createElement: () => ({}), createTextNode: () => ({}) },
  fetch: () => { log.push("FETCH"); return { then() {} }; },
});
const fire = (t, ev) => (form.listeners[t] || []).forEach((f) => f(ev));
const field = el[c.form === "quiz" ? "zq-contact" : "zv-email"], ok = el[c.form === "quiz" ? "zq-consent" : "zv-consent"];
const see = () => observers.forEach((o) => o.cb([{ isIntersecting: true, target: o.t }]));
form.hidden = true; see(); form.hidden = false; see(); see();
fire("input", { isTrusted: false });
fire("input", { isTrusted: true }); fire("change", { isTrusted: true });
if (c.pick) el["zv-exam"].value = c.pick;
field.value = "мусор!"; ok.checked = true; fire("submit", { preventDefault() {} });
field.value = "secret@mail.co"; ok.checked = false; fire("submit", { preventDefault() {} });
ok.checked = true; fire("submit", { preventDefault() {} });
console.log(JSON.stringify(log));
"""


@unittest.skipUnless(shutil.which("node"), "нет node")
class FormEvents(unittest.TestCase):
    def run_js(self, **case):
        r = subprocess.run(["node", "-e", NODE, os.path.join(ROOT, "assets", "zayavka.js"), json.dumps(case)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def names(self, kind, tail, sent_tail=None):
        h = "tutor.podlevskikh.com/tutor-%s-form-" % kind
        return [h + "shown-" + tail, h + "start-" + tail, h + "sent-" + (sent_tail or tail), "FETCH"]

    def test_zayavka_once_and_exam_at_event_time(self):
        got = self.run_js(form="zayavka", exam="ege-physics", search="?task=23", pick="oge-math")
        self.assertEqual(got, self.names("zayavka", "ege-physics-t23", "oge-math-t23"))

    def test_quick_exam_all_and_no_user_input_in_names(self):
        got = self.run_js(form="quiz", page="home", search="?exam=<script>&task=1e3&utm_content=secret")
        self.assertEqual(got, self.names("quiz", "all"))
        got = self.run_js(form="quiz", page="ib-physics-tutor")
        self.assertEqual(got, self.names("quiz", "all"))
        got = self.run_js(form="quiz", page="oge-math")
        self.assertEqual(got, self.names("quiz", "oge-math"))

    def test_fallback_without_observer(self):
        got = self.run_js(form="quiz", page="oge-math", noIO=True)
        self.assertEqual(got, self.names("quiz", "oge-math"))

    def test_broken_analytics_does_not_break_send(self):
        self.assertEqual(self.run_js(form="zayavka", exam="ege-math", broken=True), ["FETCH"])


if __name__ == "__main__":
    unittest.main()
