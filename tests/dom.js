// A DOM small enough to run site/app.js under node and read back the text it rendered.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

class Node {
  constructor(tag) { this.tagName = (tag || "").toUpperCase(); this.children = []; this.style = {}; this.attrs = {}; this.hidden = false; }
  appendChild(child) { this.children.push(child); return child; }
  addEventListener() {}
  getAttribute(name) { return this.attrs[name] === undefined ? null : this.attrs[name]; }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  get text() { return [this.textContent || ""].concat(this.children.map((c) => c.text)).join(" ").replace(/\s+/g, " ").trim(); }
  links() { return (this.href ? [this.href] : []).concat(...this.children.map((c) => c.links())); }
}

const [site, data] = process.argv.slice(2);
const byId = {};
const document = {
  createElement: (tag) => new Node(tag),
  getElementById: (id) => byId[id] || (byId[id] = new Node("div")),
  querySelectorAll: () => [],
};
const read = (file) => JSON.parse(fs.readFileSync(path.join(file.startsWith("state/") ? data : site, file), "utf8"));
const fetch = (file) => Promise.resolve().then(() => ({ ok: true, status: 200, json: () => Promise.resolve(read(file)) }));
const context = { document, Node, fetch, location: { hash: "" }, console, Date, Promise, encodeURIComponent, Math, Object, String, JSON, isFinite };
context.window = { addEventListener() {}, innerWidth: 1200 };
vm.runInNewContext(fs.readFileSync(path.join(site, "app.js"), "utf8"), context);
setTimeout(() => {
  const out = {};
  for (const id of Object.keys(byId)) out[id] = { text: byId[id].text, links: byId[id].links(), hidden: byId[id].hidden };
  process.stdout.write(JSON.stringify(out));
}, 50);
