#!/usr/bin/env python3
"""Read how changes flow: the firmware release line, protobuf numbers, cross-repo links. Standard library only."""
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import dump  # noqa: E402
import reach  # noqa: E402

ORG = "meshtastic"
ALIGNMENT = "https://raw.githubusercontent.com/meshtastic/design/dashboard-data/data.json"
CELL_STATES = ("shipped", "in_progress", "claimed", "filed_not_started", "not_filed", "not_applicable", "not_planned")
IDENT = r"[A-Za-z_][A-Za-z0-9_]*"

MASTER_PROTOS = """
query($owner:String!,$name:String!,$expr:String!){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    object(expression:$expr){... on Tree{entries{name object{... on Blob{text isTruncated}}}}}
  }
}"""


class FlowFormatError(Exception):
    """A flow source answered in a shape the reader does not expect."""


# --- firmware release line -------------------------------------------------

def pick_release_branch(names):
    """The highest `major.minor` branch, or None."""
    lines = [tuple(int(p) for p in n.split(".")) for n in names if re.fullmatch(r"[0-9]+\.[0-9]+", n)]
    return ".".join(str(p) for p in max(lines)) if lines else None


def pr_numbers(subjects):
    """PR numbers from squash-merge subjects, which end in `(#123)`."""
    found = set()
    for subject in subjects:
        match = re.search(r"\(#([0-9]+)\)\s*$", subject.split("\n")[0])
        if match:
            found.add(int(match.group(1)))
    return found


def develop_only(ahead_subjects, behind_subjects):
    """PRs on the default branch whose number appears in no commit on the release branch."""
    return sorted(pr_numbers(ahead_subjects) - pr_numbers(behind_subjects))


# --- protobuf numbers ------------------------------------------------------

MAX_FIELD = 536870911


def _strip(text):
    """Blank out comments and string bodies in one pass, so neither can hide the other."""
    token = re.compile(r'''"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|/\*.*?\*/|//[^\n]*''', flags=re.S)
    return token.sub(lambda m: '""' if m.group(0)[0] in "\"'" else " ", text)


def parse_proto(text):
    """{scope: {"kind", "numbers": {number: [names]}, "reserved": [(low, high)]}} for every message and enum."""
    text = _strip(text)
    while True:  # field options may hold braces: [(meta) = {label: ""}]
        stripped = re.sub(r"\[[^\[\]]*\]", " ", text)
        if stripped == text:
            break
        text = stripped
    scopes, stack = {}, []
    token = re.compile(r"\b(message|enum|oneof)\s+(%s)\s*\{|(\{)|(\})|([^{};]+);" % IDENT)
    for match in token.finditer(text):
        kind, name, opened, closed, statement = match.groups()
        if kind:
            if kind == "oneof":
                stack.append(None)
                continue
            path = ".".join([s for s in stack if s] + [name])
            stack.append(name)
            scopes[path] = {"kind": kind, "numbers": {}, "reserved": []}
        elif opened:
            stack.append(None)
        elif closed:
            if stack:
                stack.pop()
        elif statement and any(stack):
            scope = scopes[".".join(s for s in stack if s)]
            statement = statement.strip()
            reserved = re.fullmatch(r"reserved\s+(.+)", statement, flags=re.S)
            if reserved:
                for part in reserved.group(1).split(","):
                    span = re.fullmatch(r"\s*(-?[0-9]+)(?:\s+to\s+(-?[0-9]+|max))?\s*", part)
                    if span:
                        high = span.group(2) or span.group(1)
                        scope["reserved"].append((int(span.group(1)), MAX_FIELD if high == "max" else int(high)))
                continue
            field = re.search(r"(%s)\s*=\s*(-?[0-9]+)\s*$" % IDENT, statement)
            if field and not re.match(r"option\b", statement):
                names = scope["numbers"].setdefault(int(field.group(2)), [])
                if field.group(1) not in names:
                    names.append(field.group(1))
    return scopes


def merge_scopes(files):
    """One scope table from several parsed files; proto scope names are unique across the package."""
    out = {}
    for scopes in files:
        for name, scope in scopes.items():
            merged = out.setdefault(name, {"kind": scope["kind"], "numbers": {}, "reserved": []})
            for number, names in scope["numbers"].items():
                have = merged["numbers"].setdefault(number, [])
                have += [n for n in names if n not in have]
            merged["reserved"] += [r for r in scope["reserved"] if r not in merged["reserved"]]
    return out


def is_used(scope, number):
    return number in scope["numbers"] or any(low <= number <= high for low, high in scope["reserved"])


def next_free(master):
    """One past the highest number used or reserved; an open-ended `to max` range sets no ceiling."""
    out = {}
    for name, scope in sorted(master.items()):
        tops = list(scope["numbers"]) + [high for _, high in scope["reserved"] if high < MAX_FIELD]
        free = max(tops, default=-1 if scope["kind"] == "enum" else 0) + 1
        out[name] = None if is_used(scope, free) else free  # an open-ended reservation leaves nothing above
    return out


def used_ranges(scope):
    """Every number a scope uses or reserves, as sorted [low, high] runs."""
    spans = sorted([(n, n) for n in scope["numbers"]] + list(scope["reserved"]))
    out = []
    for low, high in spans:
        if out and low <= out[-1][1] + 1:
            out[-1][1] = max(out[-1][1], high)
        else:
            out.append([low, high])
    return out


def claims(base, head, master):
    """Numbers a PR adds over its merge base that master does not already carry under that name.

    `taken` means master has since used or reserved the number for something else.
    """
    out, new_scopes = [], 0
    for name, scope in head.items():
        if name not in master:
            new_scopes += name not in base
            continue
        before = base.get(name, {"numbers": {}})["numbers"]
        known = master[name]
        for number, names in scope["numbers"].items():
            for field in names:
                if field in before.get(number, []) or field in known["numbers"].get(number, []):
                    continue
                out.append({"scope": name, "number": number, "name": field, "taken": is_used(known, number)})
    return sorted(out, key=lambda c: (c["scope"], c["number"], c["name"])), new_scopes


def collisions(by_pr):
    """Numbers two or more open PRs assign to different names in the same scope."""
    seen = {}
    for pr, rows in by_pr.items():
        for row in rows:
            seen.setdefault((row["scope"], row["number"]), {}).setdefault(pr, set()).add(row["name"])
    out = []
    for (scope, number), prs in sorted(seen.items()):
        names = set().union(*prs.values())
        if len(prs) > 1 and len(names) > 1:
            out.append({"scope": scope, "number": number, "prs": sorted(prs), "names": len(names)})
    return out


# --- cross-repo links ------------------------------------------------------

def link_rows(nodes, listed, own):
    """Cross-referenced PRs in other swept repos, deduplicated; issues and unlisted repos are left out."""
    out = {}
    for node in nodes:
        source = (node or {}).get("source") or {}
        owner, _, name = (source.get("repository") or {}).get("nameWithOwner", "").partition("/")
        if source.get("__typename") != "PullRequest" or owner != ORG or name not in listed or name == own:
            continue
        out[(name, source["number"])] = {"repo": name, "n": source["number"], "state": source["state"].lower()}
    return [out[k] for k in sorted(out)]


def alignment_rows(payload):
    """One row per open alignment topic: id, percent and a state per platform. Titles stay untrusted."""
    if not isinstance(payload, dict) or not isinstance(payload.get("topics"), list) \
            or not isinstance(payload.get("platforms"), list) or not payload["platforms"]:
        raise FlowFormatError("alignment data has no topics or no platforms")
    platforms = [p["id"] for p in payload.get("platforms", []) if re.fullmatch(r"[a-z]{2,12}", p.get("id", ""))]
    rows = []
    for topic in payload["topics"]:
        if topic.get("state") != "OPEN" or not isinstance(topic.get("id"), int):
            continue
        cells = {p: c["state"] for p, c in topic.get("cells", {}).items()
                 if p in platforms and c.get("state") in CELL_STATES}
        percent = topic.get("percent")
        rows.append({"id": topic["id"], "percent": percent if type(percent) is int else None, "cells": cells,
                     "untrusted": {"title": topic.get("title") or ""}})
    return {"platforms": platforms, "topics": sorted(rows, key=lambda r: r["id"])}


# --- collection ------------------------------------------------------------

def _compare(token, repo, base, head):
    data = dump.rest(token, f"/repos/{ORG}/{repo}/compare/{base}...{head}")
    return {"ahead": data["ahead_by"], "behind": data["behind_by"],
            "subjects": [c["commit"]["message"] for c in data["commits"]]}


def firmware_line(token, raw):
    names = []
    for page in range(1, 21):
        batch = dump.rest(token, f"/repos/{ORG}/firmware/branches?per_page=100&page={page}")
        names += [b["name"] for b in batch]
        if len(batch) < 100:
            break
    else:
        raise FlowFormatError("too many branches to find the release line")
    branch = pick_release_branch(names)
    if not branch:
        raise FlowFormatError("no major.minor release branch")
    default = raw["meta"]["defaultBranchRef"]["name"]
    ahead = _compare(token, "firmware", branch, default)
    behind = _compare(token, "firmware", default, branch)
    tags = [n["tagName"] for n in raw["meta"]["releases"]["nodes"]
            if not n["isDraft"] and n["tagName"].startswith(f"v{branch}.")]
    since = None
    if tags:
        since = {"tag": tags[0], "commits": dump.rest(
            token, f"/repos/{ORG}/firmware/compare/{tags[0]}...{branch}")["ahead_by"]}
    return {
        "branch": branch, "default": default, "ahead": ahead["ahead"], "behind": ahead["behind"],
        "partial": ahead["ahead"] > len(ahead["subjects"]) or behind["ahead"] > len(behind["subjects"]),
        "developOnly": develop_only(ahead["subjects"], behind["subjects"]),
        "backported": len(pr_numbers(ahead["subjects"]) & pr_numbers(behind["subjects"])),
        "openAgainstBranch": sorted(p["number"] for p in raw["openPullRequests"] if p["baseRefName"] == branch),
        "sinceTag": since,
    }


def protobuf_numbers(token, raw, budget):
    data, _ = dump.gql(token, MASTER_PROTOS, {"owner": ORG, "name": "protobufs", "expr": "HEAD:meshtastic"}, budget)
    entries = (data["repository"]["object"] or {}).get("entries")
    if not entries:
        raise FlowFormatError("no meshtastic directory at protobufs HEAD")
    texts = {}
    for entry in entries:
        if entry["name"].endswith(".proto"):
            if entry["object"]["isTruncated"]:
                raise FlowFormatError(f"{entry['name']} could not be read whole")
            texts["meshtastic/" + entry["name"]] = entry["object"]["text"]
    master = merge_scopes(parse_proto(t) for t in texts.values())
    by_pr, new_scopes, unread = {}, {}, []
    for pr in raw["openPullRequests"]:
        paths = [n["path"] for n in pr["files"]["nodes"] if re.fullmatch(r"meshtastic/[A-Za-z0-9_]+\.proto", n["path"])]
        truncated = pr["files"]["totalCount"] > len(pr["files"]["nodes"])
        if not paths and not truncated:
            continue
        try:
            if truncated:
                raise RuntimeError("file list truncated")
            merge_base = dump.rest(token, f"/repos/{ORG}/protobufs/compare/HEAD...{pr['headRefOid']}")[
                "merge_base_commit"]["sha"]
            if not re.fullmatch(r"[0-9a-f]{40}", merge_base):
                raise RuntimeError("no merge base")
            aliases = " ".join(
                f'{side}{i}:object(expression:"{sha}:{p}"){{... on Blob{{text isTruncated}}}}'
                for side, sha in (("h", pr["headRefOid"]), ("b", merge_base)) for i, p in enumerate(paths))
            query = ("query($owner:String!,$name:String!){rateLimit{cost remaining limit} "
                     "repository(owner:$owner,name:$name){%s}}" % aliases)
            got, _ = dump.gql(token, query, {"owner": ORG, "name": "protobufs"}, budget)
            sides = {side: [got["repository"][f"{side}{i}"] for i in range(len(paths))] for side in "hb"}
            if any(b and b.get("isTruncated") for blobs in sides.values() for b in blobs) or not any(sides["h"]):
                raise RuntimeError("head files unreadable")
        except (RuntimeError, KeyError, TypeError, urllib.error.URLError, TimeoutError):
            unread.append(pr["number"])
            continue
        head, base = (merge_scopes(parse_proto(b["text"]) for b in sides[side] if b and b.get("text")) for side in "hb")
        rows, added = claims(base, head, master)
        if rows:
            by_pr[pr["number"]] = rows
        if added:
            new_scopes[pr["number"]] = added
    wanted = {row["scope"] for rows in by_pr.values() for row in rows}
    return {"files": len(texts), "nextFree": next_free(master),
            "used": {name: used_ranges(master[name]) for name in sorted(wanted)},
            "claims": {str(k): v for k, v in sorted(by_pr.items())},
            "newScopes": {str(k): v for k, v in sorted(new_scopes.items())},
            "collisions": collisions(by_pr), "unread": unread}


def wire_changes(token, raw, listed, since, budget):
    """Each protobufs PR, open or merged since `since`, with the PRs in other repos that reference it."""
    wanted = [(p["number"], "open", p["createdAt"][:10]) for p in raw["openPullRequests"] if not p["isDraft"]]
    wanted += [(p["number"], "merged", p["mergedAt"][:10]) for p in raw["recentlyClosedPullRequests"]
               if p.get("mergedAt") and p["mergedAt"] >= since]
    rows = []
    for start in range(0, len(wanted), 25):
        chunk = wanted[start:start + 25]
        aliases = " ".join(
            "p%d:pullRequest(number:%d){timelineItems(itemTypes:[CROSS_REFERENCED_EVENT],first:40){pageInfo{hasNextPage} nodes{"
            "... on CrossReferencedEvent{source{__typename ... on PullRequest{number state repository{nameWithOwner}}}}}}}"
            % (n, n) for n, _, _ in chunk)
        query = "query($owner:String!,$name:String!){rateLimit{cost remaining limit} repository(owner:$owner,name:$name){%s}}" % aliases
        got, _ = dump.gql(token, query, {"owner": ORG, "name": "protobufs"}, budget)
        for number, state, at in chunk:
            timeline = got["repository"][f"p{number}"]["timelineItems"]
            links = link_rows(timeline["nodes"], listed, "protobufs")
            if links:
                rows.append({"n": number, "state": state, "at": at, "links": links,
                             "partial": timeline["pageInfo"]["hasNextPage"]})
    return sorted(rows, key=lambda r: -r["n"])


CI_QUEUE_REPOS = 12


def busiest(raws, limit=CI_QUEUE_REPOS):
    """The repos with the most open PRs: where queued CI is worth a call."""
    ranked = sorted(raws, key=lambda name: (-len(raws[name]["openPullRequests"]), name))
    return [name for name in ranked[:limit] if raws[name]["openPullRequests"]]


def ci_queue(token, raws):
    """Workflow runs queued and running right now, for the busiest repos. Read live on every run."""
    out = {}
    for name in busiest(raws):
        counts = {}
        for key, status in (("queued", "queued"), ("running", "in_progress")):
            total = dump.rest(token, f"/repos/{ORG}/{name}/actions/runs?status={status}&per_page=1")["total_count"]
            if type(total) is not int:
                raise FlowFormatError("run count is not a number")
            counts[key] = total
        out[name] = counts
    return out


RELEASE_COMPARES = 60  # REST calls one run may spend finding what each new release added


def released(token, raws, since, prev):
    """Per repo, the releases published since `since` with what each added. A repo that fails reads as None."""
    allowance, out = [RELEASE_COMPARES], {}
    for name, raw in sorted(raws.items()):
        try:
            out[name] = reach.scan_releases(token, name, raw, since, (prev or {}).get(name), allowance)
        except Exception:  # an odd release list: this repo is unknown, the others are still read
            out[name] = None
    return out


def collect(raw_dir, token, allow, since, prev=None, now=None):
    budget, out, errors = dump.Budget(), {}, []
    listed = {e["name"] for e in allow["repos"]}
    prev = prev or {}

    def load(repo):
        return json.loads((raw_dir / f"{repo}.json").read_text())

    def read(name, build):
        try:
            out[name] = build()
        except Exception as err:  # one unreadable source must not take the others down
            out[name] = None
            errors.append({"source": name, "error": str(err)[:200]})

    read("firmwareLine", lambda: firmware_line(token, load("firmware")))
    read("protobufs", lambda: protobuf_numbers(token, load("protobufs"), budget))
    read("wire", lambda: wire_changes(token, load("protobufs"), listed, since, budget))

    def alignment():
        req = urllib.request.Request(ALIGNMENT, headers={"User-Agent": "org-state-collector"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            return alignment_rows(json.load(resp))
    read("alignment", alignment)
    raws = {name: load(name) for name in sorted(listed) if (raw_dir / f"{name}.json").exists()}
    read("ciQueue", lambda: ci_queue(token, raws))
    read("firstTime", lambda: reach.earlier_merges(
        token, reach.lookup_pairs(raws), prev.get("firstTime"), now, budget))
    read("released", lambda: released(token, raws, since, prev.get("released")))
    read("readiness", lambda: reach.readiness(
        token, raws, json.loads((raw_dir / "_releases.json").read_text()), out["firmwareLine"], prev.get("readiness")))
    return {**out, "errors": errors, "graphqlCost": budget.cost, "rest": dict(dump.REST_SEEN)}


def main():
    import datetime as dt
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 2
    raw_dir = pathlib.Path(os.environ.get("RAW_DIR", "raw"))
    allow = json.loads((HERE / "allowlist.json").read_text())
    generated = json.loads((raw_dir / "_report.json").read_text())["generatedAt"]
    since = (dt.datetime.strptime(generated, "%Y-%m-%dT%H:%M:%SZ") - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    prev_path = pathlib.Path(os.environ.get("PREV_RAW_DIR", "raw-prev")) / "_flow.json"
    prev = json.loads(prev_path.read_text()) if prev_path.exists() else None
    result = collect(raw_dir, token, allow, since, prev, dt.datetime.strptime(generated, "%Y-%m-%dT%H:%M:%SZ"))
    (raw_dir / "_flow.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in result.items()}, indent=1))
    for error in result["errors"]:
        print(f"flow source unavailable: {error['source']}: {error['error']}", file=sys.stderr)
    return 0  # a missing flow source is published as unavailable, not a failed run


if __name__ == "__main__":
    sys.exit(main())
