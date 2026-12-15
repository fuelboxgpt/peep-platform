// Runs the script of tools/orchestrator/index.html in Node against stubbed API answers and reports every piece of
// markup the page wrote (PR-PH-05-GOV-001). No browser and no npm package: the DOM is a small stub that records each
// `innerHTML` assignment.
//
// Usage: node _orchestrator_page_harness.js <index.html> <data.json>
//   data.json: {"routes": {"/api/x": <json>, "/api/y/*": <json>}, "calls": [["fn", arg, ...]], "evals": ["js", ...]}
// Prints one JSON object: {"writes": [{"el", "html"}], "errors": [...], "stamp": "...", "evals": [...]}
"use strict";
const fs = require("fs");
const vm = require("vm");

const page = fs.readFileSync(process.argv[2], "utf8");
const data = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const script = /<script>([\s\S]*?)<\/script>/.exec(page)[1];
const writes = [], errors = [], els = {};

function el(key) {
  if (els[key]) return els[key];
  const e = {
    key, _html: "", textContent: "", value: "", className: "", hidden: false, disabled: false, open: false, dataset: {}, style: {},
    classList: {toggle() {}, add() {}, remove() {}, contains() { return false; }},
    setAttribute() {}, addEventListener() {}, reset() {}, closest() { return null; },
    querySelector(s) { return el(key + " " + s); }, querySelectorAll() { return []; },
  };
  Object.defineProperty(e, "innerHTML", {
    get() { return e._html; },
    set(v) { e._html = String(v); writes.push({el: key, html: String(v)}); },
  });
  return (els[key] = e);
}

async function fetchStub(path) {
  const p = String(path).split("?")[0];
  const key = Object.keys(data.routes)
    .filter((k) => p === k || (k.endsWith("*") && p.startsWith(k.slice(0, -1))))
    .sort((a, b) => b.length - a.length)[0];
  return {ok: key !== undefined, status: key !== undefined ? 200 : 404,
          json: async () => (key !== undefined ? data.routes[key] : {detail: "no stub for " + p})};
}

const sandbox = {
  document: {querySelector: (s) => el(s), querySelectorAll: () => [], getElementById: (i) => el("#" + i), addEventListener() {}},
  fetch: fetchStub, console, setTimeout, clearTimeout, encodeURIComponent,
  location: {hash: data.hash || ""}, history: {replaceState() {}},
  navigator: {clipboard: {writeText: async () => {}}}, FormData: class {},
};
sandbox.window = sandbox;
vm.createContext(sandbox);
process.on("unhandledRejection", (e) => errors.push("unhandled: " + ((e && e.stack) || e)));

(async () => {
  try { vm.runInContext(script, sandbox, {filename: "index.html"}); } catch (e) { errors.push("script: " + (e.stack || e)); }
  for (let i = 0; i < 300 && !/^updated/.test(el("#stamp").textContent); i++) await new Promise((r) => setTimeout(r, 10));
  for (const call of data.calls || []) {
    try { await sandbox[call[0]](...call.slice(1)); } catch (e) { errors.push(call[0] + ": " + (e.stack || e)); }
  }
  const evals = [];
  for (const src of data.evals || []) {
    try { evals.push(String(vm.runInContext(src, sandbox))); } catch (e) { evals.push("THROWS " + e.name); }
  }
  process.stdout.write(JSON.stringify({writes, errors, stamp: el("#stamp").textContent, evals}));
})();
