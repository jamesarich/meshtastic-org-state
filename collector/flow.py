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

def parse_proto(text):
    """{scope: {"kind": "message"|"enum", "numbers": {number: name}}} for every message and enum."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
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
            scopes[path] = {"kind": kind, "numbers": {}}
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
                    span = re.fullmatch(r"\s*([0-9]+)(?:\s+to\s+([0-9]+))?\s*", part)
                    if span:
                        for number in range(int(span.group(1)), int(span.group(2) or span.group(1)) + 1):
                            scope["numbers"].setdefault(number, "reserved")
                continue
            field = re.search(r"(%s)\s*=\s*(-?[0-9]+)\s*$" % IDENT, statement)
            if field and not statement.startswith("option"):
                scope["numbers"][int(field.group(2))] = field.group(1)
    return scopes


def merge_scopes(files):
    """One scope table from several parsed files; proto scope names are unique across the package."""
    out = {}
    for scopes in files:
        for name, scope in scopes.items():
            out.setdefault(name, {"kind": scope["kind"], "numbers": {}})["numbers"].update(scope["numbers"])
    return out


def next_free(master):
    return {name: max(scope["numbers"], default=-1 if scope["kind"] == "enum" else 0) + 1
            for name, scope in sorted(master.items())}


def claims(master, head):
    """Numbers a PR head assigns that master does not: new, or `taken` when master gave the number another name."""
    out, new_scopes = [], 0
    for name, scope in head.items():
        if name not in master:
            new_scopes += 1
            continue
        known = master[name]["numbers"]
        names = set(known.values())
        for number, field in scope["numbers"].items():
            if field == "reserved" or field in names:
                continue
            out.append({"scope": name, "number": number, "name": field, "taken": number in known})
    return sorted(out, key=lambda c: (c["scope"], c["number"])), new_scopes


def collisions(by_pr):
    """Numbers two or more open PRs assign to different names in the same scope."""
    seen = {}
    for pr, rows in by_pr.items():
        for row in rows:
            seen.setdefault((row["scope"], row["number"]), {})[pr] = row["name"]
    return [{"scope": scope, "number": number, "prs": sorted(prs), "names": len(set(prs.values()))}
            for (scope, number), prs in sorted(seen.items()) if len(set(prs.values())) > 1]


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
    if not isinstance(payload, dict) or not isinstance(payload.get("topics"), list):
        raise FlowFormatError("alignment data has no topics list")
    platforms = [p["id"] for p in payload.get("platforms", []) if re.fullmatch(r"[a-z]{2,12}", p.get("id", ""))]
    rows = []
    for topic in payload["topics"]:
        if topic.get("state") != "OPEN" or not isinstance(topic.get("id"), int):
            continue
        cells = {p: c["state"] for p, c in topic.get("cells", {}).items()
                 if p in platforms and c.get("state") in CELL_STATES}
        percent = topic.get("percent")
        rows.append({"id": topic["id"], "percent": percent if isinstance(percent, int) else None, "cells": cells,
                     "untrusted": {"title": topic.get("title") or ""}})
    return {"platforms": platforms, "topics": sorted(rows, key=lambda r: r["id"])}


# --- collection ------------------------------------------------------------

def _compare(token, repo, base, head):
    data = dump.rest(token, f"/repos/{ORG}/{repo}/compare/{base}...{head}")
    return {"ahead": data["ahead_by"], "behind": data["behind_by"],
            "subjects": [c["commit"]["message"] for c in data["commits"]]}


def firmware_line(token, raw):
    names = []
    for page in range(1, 6):
        batch = dump.rest(token, f"/repos/{ORG}/firmware/branches?per_page=100&page={page}")
        names += [b["name"] for b in batch]
        if len(batch) < 100:
            break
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
        if not paths:
            continue
        aliases = " ".join(f'f{i}:object(expression:"{pr["headRefOid"]}:{p}"){{... on Blob{{text isTruncated}}}}'
                           for i, p in enumerate(paths))
        query = "query($owner:String!,$name:String!){rateLimit{cost remaining limit} repository(owner:$owner,name:$name){%s}}" % aliases
        try:
            got, _ = dump.gql(token, query, {"owner": ORG, "name": "protobufs"}, budget)
        except RuntimeError:
            unread.append(pr["number"])
            continue
        blobs = [got["repository"][f"f{i}"] for i in range(len(paths))]
        if any(b and b.get("isTruncated") for b in blobs):
            unread.append(pr["number"])
            continue
        head = merge_scopes(parse_proto(b["text"]) for b in blobs if b and b.get("text"))
        rows, added = claims(master, head)
        if rows:
            by_pr[pr["number"]] = rows
        if added:
            new_scopes[pr["number"]] = added
    return {"files": len(texts), "nextFree": next_free(master),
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


def collect(raw_dir, token, allow, since):
    budget, out, errors = dump.Budget(), {}, []
    listed = {e["name"] for e in allow["repos"]}

    def load(repo):
        return json.loads((raw_dir / f"{repo}.json").read_text())

    def read(name, build):
        try:
            out[name] = build()
        except (FlowFormatError, RuntimeError, KeyError, urllib.error.URLError, TimeoutError,
                json.JSONDecodeError) as err:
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
    return {**out, "errors": errors, "graphqlCost": budget.cost}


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
    result = collect(raw_dir, token, allow, since)
    (raw_dir / "_flow.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps({k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in result.items()}, indent=1))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
