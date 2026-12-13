// Every value from the data files is written as a text node; links are built from repo name and number.
(function () {
  "use strict";
  var ORG = "https://github.com/meshtastic/";
  var STALE_HOURS = 12;
  var platforms = {};

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function add(parent) {
    for (var i = 1; i < arguments.length; i++) if (arguments[i]) parent.appendChild(arguments[i]);
    return parent;
  }
  function dash(v) { return v === null || v === undefined || v === "" ? "–" : v; }
  function repoName(name) {
    var p = platforms[name] || { icon: "folder", label: name };
    var th = el("th");
    th.scope = "row";
    return add(th, el("span", "ms", p.icon), el("span", null, p.label));
  }
  function label(name) { return (platforms[name] || { label: name }).label; }
  function link(repo, n) {
    var a = el("a", "m", label(repo) + " #" + n);
    a.href = ORG + encodeURIComponent(repo) + "/pull/" + encodeURIComponent(n);
    return a;
  }
  function table(heads, rows) {
    var t = el("table"), hr = el("tr");
    heads.forEach(function (h) { hr.appendChild(el("th", h.num ? "num" : null, h.t)); });
    add(t, add(el("thead"), hr));
    var body = el("tbody");
    rows.forEach(function (cells) {
      var tr = el("tr");
      cells.forEach(function (c, i) {
        if (c instanceof Node && c.tagName === "TH") { tr.appendChild(c); return; }
        var td = el("td", heads[i].num ? "num" : heads[i].mono ? "m" : null);
        if (c instanceof Node) td.appendChild(c); else td.textContent = String(dash(c));
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });
    return add(t, body);
  }
  function panel(title, note) {
    var p = el("section", "panel");
    add(p, el("h2", null, title));
    if (note) add(p, el("p", "note", note));
    for (var i = 2; i < arguments.length; i++) if (arguments[i]) p.appendChild(arguments[i]);
    return p;
  }
  function tile(key, value, note) {
    return add(el("div", "tile"), el("div", "k", key), el("div", "v", value), el("div", "sub", note));
  }
  var tip = document.getElementById("tip");
  function hover(node, text) {
    node.addEventListener("mousemove", function (e) {
      tip.textContent = text;
      tip.hidden = false;
      tip.style.left = Math.min(e.clientX + 14, window.innerWidth - 340) + "px";
      tip.style.top = e.clientY + 14 + "px";
    });
    node.addEventListener("mouseleave", function () { tip.hidden = true; });
  }
  function bars(rows, unit) {
    // rows: [{name, value, detail}], one measure, one color; the value is printed beside each bar.
    var max = Math.max.apply(null, rows.map(function (r) { return r.value; }).concat([1]));
    var wrap = el("div", "bars");
    rows.forEach(function (r) {
      var name = add(el("div"), el("span", "ms", (platforms[r.name] || { icon: "folder" }).icon), el("span", null, label(r.name)));
      var bar = el("div", "bar");
      bar.style.width = Math.max(1, Math.round(70 * r.value / max)) + "%";
      var text = r.value + " " + (r.value === 1 ? unit.replace(/s$/, "") : unit) + (r.detail ? " · " + r.detail : "");
      var track = add(el("div", "track"), bar, el("span", "val", text));
      hover(track, label(r.name) + ": " + text);
      add(wrap, name, track);
    });
    return wrap;
  }
  function warn(text) { return add(el("span", "nw"), el("span", "ms warn", "warning"), el("span", null, text)); }

  function overview(index) {
    var root = document.getElementById("view-overview"), t = index.totals, names = Object.keys(index.repos);
    add(root, add(el("div", "tiles"),
      tile("Open pull requests", t.prs, t.drafts + " drafts, " + t.outsiderPrs + " from outside contributors"),
      tile("Open issues", t.issues, names.length + " public repos"),
      tile("Land-now candidates", t.landNow, t.landUnknown + " more the collector cannot confirm"),
      tile("Fork PRs awaiting CI approval", t.awaitingCi, t.forkNoCi + " more with no CI at head")));

    var ch = index.channels, fw = ch.firmwareChannels || {};
    var offered = {
      firmware: Object.keys(fw).map(function (k) { return k + " " + (fw[k][0] || "none"); }).join(", "),
      "Meshtastic-Android": ch.playStore ? "Play " + ch.playStore.version : "Play unknown",
      "Meshtastic-Apple": ch.appStore ? "App Store " + ch.appStore.version : "App Store unknown",
      python: ch.pypi ? "PyPI " + ch.pypi.version : "PyPI unknown"
    };
    var rel = names.filter(function (n) { var r = index.repos[n].release; return platforms[n] && (r.full || r.prerelease); })
      .map(function (n) {
        var r = index.repos[n].release;
        return [repoName(n), r.full ? r.full.tag : null, r.full ? r.full.date : null,
          r.prerelease && r.prerelease.tag !== "unknown" ? r.prerelease.tag : null, offered[n]];
      });
    var pins = index.pins.map(function (p) {
      var at = (p.at || p.commit || "unknown") + (p.ahead ? " +" + p.ahead : "");
      return [repoName(p.consumer), label(p.source), p.how, at,
        p.behind === null ? null : p.behind > 0 ? warn(p.behind + " commits") : "current"];
    });
    add(root,
      panel("Releases", "Latest published release per repo, and what users are offered.",
        table([{ t: "Repo" }, { t: "Full", mono: 1 }, { t: "Date", mono: 1 }, { t: "Prerelease", mono: 1 }, { t: "Offered to users" }], rel)),
      panel("Pins", "What each repo builds against, and how far that is behind its source's default branch."
        + (index.pinErrors ? " " + index.pinErrors + " pins could not be read." : ""),
        table([{ t: "Consumer" }, { t: "Source" }, { t: "How" }, { t: "Pinned at", mono: 1 }, { t: "Behind" }], pins)));

    var waits = names.map(function (n) { return { name: n, w: index.repos[n].outsiderWait }; })
      .filter(function (r) { return r.w.openN >= 3; })
      .sort(function (a, b) { return b.w.openMedianD - a.w.openMedianD; }).slice(0, 12)
      .map(function (r) { return { name: r.name, value: r.w.openMedianD, detail: r.w.openN + " open" }; });
    add(root, panel("Median age of open outside PRs",
      "Open, non-draft pull requests from people with no merge of another person's PR in 90 days ("
      + index.insiders + " people have one). Repos with at least 3 such PRs, top 12.", bars(waits, "days")));

    var rows = names.slice().sort(function (a, b) {
      var x = index.repos[a].counts, y = index.repos[b].counts;
      return (y.prs + y.issues) - (x.prs + x.issues);
    }).map(function (n) {
      var e = index.repos[n], c = e.counts, r = e.rules;
      var checks = r.requiredChecks;
      return [repoName(n), c.prs, c.issues, c.drafts, c.outsiderPrs,
        e.ci === "FAILURE" || e.ci === "ERROR" ? warn("failing") : e.ci ? e.ci.toLowerCase() : "none",
        [r.defaultBranch, r.merge.length === 3 ? "any merge method" : r.merge.join(" or "),
          r.mergeQueue === true ? "merge queue" : null,
          checks === "unknown" ? null : checks + (checks === 1 ? " required check" : " required checks")]
          .filter(Boolean).join(" · ")];
    });
    add(root, panel("Repos", "Open items and working rules as an outside reader sees them. Unknown means not visible to the collector, not absent.",
      table([{ t: "Repo" }, { t: "PRs", num: 1 }, { t: "Issues", num: 1 }, { t: "Drafts", num: 1 }, { t: "Outside", num: 1 },
        { t: "Default CI" }, { t: "Working rules" }], rows)));
  }

  function itemTable(rows, limit) {
    var shown = rows.slice(0, limit).map(function (r) { return [link(r.repo, r.n), r.age]; });
    var t = table([{ t: "Pull request" }, { t: "Age, days", num: 1 }], shown);
    return rows.length > limit ? add(el("div"), t, el("p", "note", "and " + (rows.length - limit) + " more in state/queues.json")) : t;
  }
  function perRepo(rows) {
    var by = {};
    rows.forEach(function (r) { by[r.repo] = (by[r.repo] || 0) + 1; });
    return Object.keys(by).map(function (n) { return { name: n, value: by[n] }; })
      .sort(function (a, b) { return b.value - a.value; });
  }

  function queues(index, q) {
    var root = document.getElementById("view-queues");
    add(root, add(el("div", "cols"),
      panel("Land-now candidates (" + q.landNow.length + ")",
        "Approved at the current head, mergeable, checks green, no unresolved threads. Check the pull request live before acting.",
        q.landNow.length ? itemTable(q.landNow, 50) : el("p", "muted", "None.")),
      panel("Cannot confirm (" + q.landUnknown.length + ")",
        "Pass every check the collector can make, but it cannot see whether the approval counts or the branch is mergeable for a maintainer.",
        q.landUnknown.length ? itemTable(q.landUnknown, 50) : el("p", "muted", "None."))));
    add(root, add(el("div", "cols"),
      panel("Fork PRs awaiting CI approval (" + q.awaitingCi.length + ")",
        "Workflows at the head commit wait for a maintainer to approve the run.",
        bars(perRepo(q.awaitingCi), "PRs")),
      panel("Oldest awaiting CI approval", null, itemTable(q.awaitingCi, 25))));
    var waits = Object.keys(index.repos).map(function (n) { return { n: n, w: index.repos[n].outsiderWait }; })
      .filter(function (r) { return r.w.mergedN || r.w.openN; })
      .sort(function (a, b) { return (b.w.mergedN + b.w.openN) - (a.w.mergedN + a.w.openN); })
      .map(function (r) { return [repoName(r.n), r.w.mergedN, r.w.mergedMedianH, r.w.openN, r.w.openMedianD]; });
    add(root, add(el("div", "cols"),
      panel("Outside contributor wait", "Merged in the last 30 days, and still open, for authors with no merge rights in evidence.",
        table([{ t: "Repo" }, { t: "Merged", num: 1 }, { t: "Median hours", num: 1 }, { t: "Open", num: 1 }, { t: "Median days", num: 1 }], waits)),
      panel("Fork PRs with no CI at head (" + q.forkNoCi.length + ")",
        "No check ran and none is waiting for approval.",
        q.forkNoCi.length ? itemTable(q.forkNoCi, 25) : el("p", "muted", "None."))));
  }

  function show() {
    var view = location.hash === "#queues" ? "queues" : "overview";
    ["overview", "queues"].forEach(function (v) { document.getElementById("view-" + v).hidden = v !== view; });
    document.querySelectorAll("nav a[data-view]").forEach(function (a) {
      a.className = a.getAttribute("data-view") === view ? "on" : "";
    });
  }
  function banner(text) {
    var b = document.getElementById("banner");
    b.hidden = false;
    add(b, el("span", "ms warn", "warning"), el("span", null, text));
  }
  function get(path) {
    return fetch(path, { cache: "no-cache" }).then(function (r) {
      if (!r.ok) throw new Error(path + " returned " + r.status);
      return r.json();
    });
  }

  window.addEventListener("hashchange", show);
  show();
  Promise.all([get("platforms.json"), get("state/index.json"), get("state/queues.json")]).then(function (d) {
    platforms = d[0];
    var index = d[1], hours = (Date.now() - Date.parse(index.generatedAt)) / 36e5;
    document.getElementById("age").textContent = "Data from " + index.generatedAt.replace("T", " ").replace(":00Z", " UTC").replace("Z", " UTC")
      + " · " + Object.keys(index.repos).length + " public repos · generation " + index.generation;
    if (hours > STALE_HOURS) banner("This data is " + Math.round(hours) + " hours old. The last collection run may have failed.");
    if (d[2].generation !== index.generation) banner("The files on this page come from different runs.");
    overview(index);
    queues(index, d[2]);
  }).catch(function (err) {
    document.getElementById("age").textContent = "No data";
    banner("Could not load the state files: " + err.message);
  });
})();
