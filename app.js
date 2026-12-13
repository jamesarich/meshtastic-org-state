// Every value from the data files is written as a text node; links are built from repo name and number.
(function () {
  "use strict";
  var ORG = "https://github.com/meshtastic/";
  var STALE_HOURS = 2;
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
    add(root, panel("Fork PRs with no CI at head (" + q.forkNoCi.length + ")",
      "No check ran and none is waiting for approval.",
      q.forkNoCi.length ? itemTable(q.forkNoCi, 25) : el("p", "muted", "None.")));
  }

  function issueLink(repo, n) {
    var a = link(repo, n);
    a.href = ORG + encodeURIComponent(repo) + "/issues/" + encodeURIComponent(n);
    return a;
  }
  function unknown(v) { return v === null || v === undefined ? "unknown" : v; }
  function health(index, h, trends) {
    var root = document.getElementById("view-health"), t = h.totals, m = t.staleByMove;
    add(root, add(el("div", "tiles"),
      tile("No review yet", t.needsReview, "open PRs from people, reviewed by no person but the author" + (t.reviewUnknown ? " · " + t.reviewUnknown + " unknown" : "")),
      tile("Quiet over " + h.limits.pr + " days", t.stale, "author " + m.author + " · reviewer " + m.reviewer + " · merger " + m.merger + " · maintainer " + m.maintainer),
      tile("Untriaged reports", t.untriaged, "since each repo's last release" + (t.untriagedUnknown ? " · " + t.untriagedUnknown + " unknown" : "")),
      tile("Close candidates", t.closeCandidates, "open issues closed by a PR merged to the default branch · " + t.closeOnOtherBranch + " more on other branches"),
      tile("CI runs queued", unknown(t.ciQueued), unknown(t.ciRunning) + " running, in the " + unknown(t.ciQueueRepos) + " busiest repos")));
    var names = Object.keys(h.repos);
    function by(f) { return names.slice().sort(function (a, b) { return f(h.repos[b]) - f(h.repos[a]) || (a < b ? -1 : 1); }); }
    function total(s) { return s.author + s.reviewer + s.merger + s.maintainer; }
    var staleRows = by(function (r) { return total(r.stale); }).filter(function (n) { return total(h.repos[n].stale) || h.repos[n].staleIssues; })
      .map(function (n) { var s = h.repos[n].stale; return [repoName(n), s.author, s.reviewer, s.merger, s.maintainer, h.repos[n].staleIssues]; });
    add(root,
      panel("Quiet pull requests, by whose move it is",
        "Not a draft, and no person has commented, reviewed or pushed for more than " + h.limits.pr + " days. Author: changes requested, failing checks, a conflict or open threads. Maintainer: CI needs approval. Merger: approved. Reviewer: everything else. Maint. is a maintainer. Issues are quiet after " + h.limits.issue + " days.",
        table([{ t: "Repo" }, { t: "Author", num: 1 }, { t: "Reviewer", num: 1 }, { t: "Merger", num: 1 }, { t: "Maint.", num: 1 }, { t: "Issues", num: 1 }], staleRows.slice(0, 14)),
        staleRows.length > 14 ? el("p", "note", (staleRows.length - 14) + " more repos with fewer are in state/health.json.") : null));
    var needs = by(function (r) { return r.needsReview; }).filter(function (n) { return h.repos[n].needsReview >= 3; })
      .map(function (n) { return { name: n, value: h.repos[n].needsReview, detail: h.repos[n].reviewUnknown ? h.repos[n].reviewUnknown + " unknown" : "" }; });
    add(root, add(el("div", "cols"),
      panel("No review from a person yet (" + t.needsReview + ")",
        "Open, not a draft, not opened by a bot, and reviewed by nobody but bots and the author. A comment outside a review does not count. Repos with 3 or more.",
        needs.length ? bars(needs, "PRs") : el("p", "muted", "None.")),
      panel("Quiet the longest", null,
        table([{ t: "Pull request" }, { t: "Quiet days", num: 1 }, { t: "Waits on" }],
          h.stale.slice(0, 20).map(function (r) { return [link(r.repo, r.n), r.q, r.mv]; })))));
    var waits = by(function (r) { return r.outsiderWait.mergedN + r.outsiderWait.openN; })
      .filter(function (n) { var w = h.repos[n].outsiderWait; return w.mergedN || w.openN; })
      .map(function (n) { var w = h.repos[n].outsiderWait; return [repoName(n), w.mergedN, w.mergedMedianH, w.mergedP75H, w.openN, w.openMedianD]; });
    var ci = by(function (r) { return r.ci.failing + r.ci.pending + r.ci.awaiting; })
      .filter(function (n) { var c = h.repos[n].ci; return c.failing || c.pending || c.awaiting || (h.ciQueue && h.ciQueue[n]) || /FAILURE|ERROR/.test(c.default || ""); })
      .map(function (n) {
        var c = h.repos[n].ci, q = h.ciQueue && h.ciQueue[n];
        return [repoName(n), /FAILURE|ERROR/.test(c.default || "") ? warn("failing") : dash((c.default || "").toLowerCase()), c.failing, c.pending, c.awaiting, q ? q.queued : null, q ? q.running : null];
      });
    add(root,
      panel("Outside contributor wait", "Merged in the last 30 days, and still open, for authors with no merge rights in evidence.",
        table([{ t: "Repo" }, { t: "Merged", num: 1 }, { t: "Median hours", num: 1 }, { t: "75th pct hours", num: 1 }, { t: "Open", num: 1 }, { t: "Median days", num: 1 }], waits.slice(0, 14))),
      panel("CI pressure",
        "Open pull requests by the state of their checks, and workflow runs queued or running now" + (h.ciQueueAvailable ? " in the busiest repos." : " (run counts unavailable this run)."),
        table([{ t: "Repo" }, { t: "Default branch" }, { t: "Failing", num: 1 }, { t: "Running", num: 1 }, { t: "Awaiting approval", num: 1 }, { t: "Runs queued", num: 1 }, { t: "Runs running", num: 1 }], ci)));
    add(root, add(el("div", "cols"),
      panel("Untriaged reports (" + t.untriaged + ")",
        "Opened since the repo's last full release (at least 14 and at most 90 days back), not by a maintainer or bot, not a feature request, with no assignee, milestone, added label or reply from someone with merge rights.",
        h.untriaged.length ? table([{ t: "Issue" }, { t: "Age in days", num: 1 }], h.untriaged.slice(0, 25).map(function (r) { return [issueLink(r.repo, r.n), r.age]; })) : el("p", "muted", "None.")),
      panel("Close candidates (" + h.closeCandidates.length + ")",
        "Open issues that a merged pull request says it closes. GitHub closes them itself only on a merge to the default branch, so a merge into a feature branch may not have shipped the fix. A person decides.",
        h.closeCandidates.length ? table([{ t: "Issue" }, { t: "Merged pull request" }, { t: "Into branch", mono: 1 }, { t: "Default branch" }, { t: "Merged" }], h.closeCandidates.map(function (r) { return [issueLink(r.repo, r.n), link(r.by, r.pr), r.base, r.default ? "yes" : "no", r.merged]; })) : el("p", "muted", "None."))));
    add(root, panel("First pull requests with no maintainer reply (" + t.firstTimeWaiting + ")",
      "An author's first pull request to the repo, by the first-contribution label or by having no merged pull request there, that nobody with merge rights has commented on or reviewed. Drafts are left out."
      + (t.firstTimeUnknown ? " " + t.firstTimeUnknown + " more could not be told." : ""),
      h.firstTime.length ? table([{ t: "Pull request" }, { t: "Age in days", num: 1 }], h.firstTime.slice(0, 20).map(function (r) { return [link(r.repo, r.n), r.age]; })) : el("p", "muted", "None.")));
    var days = trends.rows.slice(-14).reverse().map(function (r) { return [r.day, r.org.needsReview, r.org.stale, r.org.untriaged, r.org.closeCandidates]; });
    add(root, panel("Day by day", "One row a day, the last 14. state/trends.json holds 90 days with per-repo outsider wait.",
      table([{ t: "Day" }, { t: "No review yet", num: 1 }, { t: "Quiet PRs", num: 1 }, { t: "Untriaged", num: 1 }, { t: "Close candidates", num: 1 }], days)));
  }

  function prLinks(repo, numbers, limit) {
    var wrap = el("div", "chips");
    numbers.slice(0, limit).forEach(function (n) { wrap.appendChild(link(repo, n)); });
    if (numbers.length > limit) wrap.appendChild(el("span", "muted", "and " + (numbers.length - limit) + " more"));
    return wrap;
  }
  var CELL = { shipped: "shipped", in_progress: "in progress", claimed: "claimed", filed_not_started: "filed",
    not_filed: "not filed", not_applicable: "n/a", not_planned: "not planned" };

  function flow(index, changes, proto) {
    var root = document.getElementById("view-flow"), line = changes.firmwareLine;
    if (line) {
      add(root, add(el("div", "tiles"),
        tile(line.default + " ahead of " + line.branch, line.ahead, "commits, " + line.behind + " the other way"),
        tile("Merged, not on " + line.branch, line.developOnly.length, line.backported + " already backported"),
        tile("On " + line.branch + " since the last tag", line.sinceTag ? line.sinceTag.commits : "–",
          line.sinceTag ? "commits since " + line.sinceTag.tag : "no tag on this line"),
        tile("Open PRs targeting " + line.branch, line.openAgainstBranch.length, "backports in review")));
      add(root, panel("On " + line.default + ", not on " + line.branch,
        "Pull requests merged to " + line.default + " whose number appears in no commit on " + line.branch
        + ". A list to pick backports from, not a verdict." + (line.partial ? " The compare was cut short, so this is a lower bound." : ""),
        prLinks("firmware", line.developOnly.slice().reverse(), 60)));
    } else {
      add(root, panel("Firmware release line", "Could not be read on this run."));
    }

    var ready = changes.readiness;
    if (ready) {
      add(root, panel("Production clients against firmware " + ready.tag + (ready.channel ? " (" + ready.channel + ")" : ""),
        "For each client's production release: the protobufs it was built on, and how many protobufs commits the firmware release has that it lacks. Zero means it holds everything this firmware can send. The minimum firmware is what the client declares, where the collector knows of a declaration.",
        table([{ t: "Client" }, { t: "Production release", mono: 1 }, { t: "From" }, { t: "Protobufs", mono: 1 }, { t: "Commits short", num: 1 }, { t: "Minimum firmware", mono: 1 }],
          ready.clients.map(function (c) {
            return [repoName(c.repo), c.version, c.source, c.pin ? String(c.pin).slice(0, 12) : null,
              c.missing === null ? "unknown" : c.missing, c.minDeclared ? (c.minFirmware || "unknown") : "none known"];
          }))));
    } else {
      add(root, panel("Production clients against the firmware line", "Could not be read on this run."));
    }

    var clash = proto.collisions.map(function (c) { return [c.scope, c.n, prLinks("protobufs", c.prs, 8)]; });
    var groups = {}, takenCount = 0;
    proto.claims.forEach(function (c) {
      if (!c.taken) return;
      takenCount += 1;
      var key = c.pr + " " + c.scope;
      (groups[key] = groups[key] || { pr: c.pr, scope: c.scope, ns: [] }).ns.push(c.n);
    });
    var taken = Object.keys(groups).map(function (k) {
      var g = groups[k];
      return [link("protobufs", g.pr), g.scope, g.ns.join(", ")];
    });
    add(root, add(el("div", "cols"),
      panel("Protobuf numbers wanted twice (" + clash.length + ")",
        "Open pull requests that give the same number in one message or enum to different names. Whichever merges second must renumber."
          + (proto.unread.length ? " " + proto.unread.length + " open pull requests could not be read." : ""),
        proto.available ? table([{ t: "Message or enum", mono: 1 }, { t: "Number", num: 1 }, { t: "Pull requests" }], clash)
          : el("p", "muted", "Could not be read on this run.")),
      panel("Claims on a number already used (" + takenCount + ")",
        "The default branch has since given this number to something else, so the pull request needs a new one.",
        proto.available ? table([{ t: "Pull request" }, { t: "Message or enum", mono: 1 }, { t: "Numbers" }], taken)
          : el("p", "muted", "Could not be read on this run."))));

    var wire = changes.wire.slice().sort(function (a, b) {
      return (a.state === b.state ? 0 : a.state === "open" ? -1 : 1) || b.n - a.n;
    }).slice(0, 40).map(function (w) {
      var links = el("div", "chips");
      w.links.forEach(function (l) { add(links, add(el("span", "nw"), link(l.repo, l.n), el("span", "muted", " " + l.state))); });
      return [link("protobufs", w.n), w.state, w.at, links];
    });
    add(root, panel("Wire changes and where they land (" + changes.wire.length + ")",
      "Protobufs pull requests, open or merged in 30 days, with the pull requests in other repos that reference them. Open first; 40 shown.",
      changes.wireAvailable ? table([{ t: "Protobufs" }, { t: "State" }, { t: "Date", mono: 1 }, { t: "Referenced by" }], wire)
        : el("p", "muted", "Could not be read on this run.")));

    var heads = [{ t: "Topic" }, { t: "Done", num: 1 }].concat(changes.platforms.map(function (p) { return { t: p }; }));
    var topics = changes.alignment.map(function (t) {
      var a = el("a", "m", "design #" + t.id);
      a.href = ORG + "design/issues/" + encodeURIComponent(t.id);
      var name = add(el("div"), a, el("div", "muted", t.untrusted.title));
      return [name, t.percent === null ? null : t.percent + "%"].concat(changes.platforms.map(function (p) {
        var state = t.cells[p];
        return state ? el("span", state === "shipped" ? null : "muted", CELL[state] || state) : null;
      }));
    });
    add(root, panel("Alignment topics (" + topics.length + ")",
      "Open cross-client topics from the design repo's alignment dashboard, per platform.",
      changes.alignmentAvailable ? table(heads, topics) : el("p", "muted", "Could not be read on this run.")));
  }

  function show() {
    var view = ["queues", "flow", "health"].indexOf(location.hash.slice(1)) >= 0 ? location.hash.slice(1) : "overview";
    ["overview", "flow", "queues", "health"].forEach(function (v) { document.getElementById("view-" + v).hidden = v !== view; });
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
  Promise.all([get("platforms.json"), get("state/index.json"), get("state/queues.json"),
    get("state/changes.json"), get("state/protobufs.json"), get("state/health.json"), get("state/trends.json")]).then(function (d) {
    platforms = d[0];
    var index = d[1], hours = (Date.now() - Date.parse(index.generatedAt)) / 36e5;
    document.getElementById("age").textContent = "Data from " + index.generatedAt.replace("T", " ").replace(":00Z", " UTC").replace("Z", " UTC")
      + " · " + Object.keys(index.repos).length + " public repos · generation " + index.generation;
    if (hours > STALE_HOURS) banner("This data is " + Math.round(hours) + " hours old. The last collection run may have failed.");
    if (d.slice(2).some(function (f) { return f.generation !== index.generation; })) banner("The files on this page come from different runs.");
    overview(index);
    flow(index, d[3], d[4]);
    queues(index, d[2]);
    health(index, d[5], d[6]);
  }).catch(function (err) {
    document.getElementById("age").textContent = "No data";
    banner("Could not load the state files: " + err.message);
  });
})();
