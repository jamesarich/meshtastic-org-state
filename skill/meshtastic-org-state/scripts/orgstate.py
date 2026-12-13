#!/usr/bin/env python3
"""Read the published Meshtastic org state snapshot. Standard library only.

Every command first checks the snapshot's schema version and age, prints one header line to stderr,
and exits 3 when the snapshot cannot be trusted, so the caller knows to fall back to live `gh` calls.
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("ORG_STATE_BASE", "https://jamesarich.github.io/meshtastic-org-state").rstrip("/")
SCHEMA = 1
STALE_HOURS = 2
UNUSABLE = 3


class Unusable(Exception):
    pass


def fetch(path):
    try:
        with urllib.request.urlopen(f"{BASE}/{path}", timeout=30) as resp:
            return resp.read().decode()
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        raise Unusable(f"cannot fetch {path}: {err}")


def load(path):
    try:
        return json.loads(fetch(path))
    except json.JSONDecodeError as err:
        raise Unusable(f"{path} is not JSON: {err}")


def check(index, now=None):
    """Raise Unusable unless the index is on the schema this script knows and fresh. Returns age in minutes."""
    if index.get("schemaVersion") != SCHEMA:
        raise Unusable(f"schemaVersion is {index.get('schemaVersion')!r}, this script reads {SCHEMA}")
    now = now or dt.datetime.now(dt.timezone.utc)
    made = dt.datetime.strptime(index["generatedAt"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    age = (now - made).total_seconds() / 60
    if age > STALE_HOURS * 60:
        raise Unusable(f"snapshot is {age / 60:.1f} hours old (generated {index['generatedAt']}); the job has stalled")
    return round(age)


def repo_doc(index, name):
    """One repo's document with its split parts joined back together."""
    entry = index["repos"].get(name)
    if entry is None:
        raise SystemExit(f"{name} is not in the snapshot. Repos: {', '.join(sorted(index['repos']))}")
    parts = [load(path) for path in entry["files"]]
    stale = [p["generation"] for p in parts if p["generation"] != index["generation"]]
    if stale:
        raise Unusable(f"{name} parts are from generation {stale[0]}, the index from {index['generation']}; retry")
    doc = dict(parts[0], readAt=entry.get("readAt"), rules=entry.get("rules"))
    for key in ("prs", "issues", "merged", "closed"):
        doc[key] = [item for part in parts for item in part.get(key, [])]
    return doc


def matches(item, filters):
    for clause in filters:
        key, _, want = clause.partition("=")
        negate = key.endswith("!")
        have = item.get(key.rstrip("!"))
        text = "null" if have is None else str(have).lower() if isinstance(have, bool) else str(have)
        if (text == want) == negate:
            return False
    return True


def by_move(prs):
    counts = {}
    for pr in prs:
        counts[pr["mv"]] = counts.get(pr["mv"], 0) + 1
    return ", ".join(f"{move} {counts[move]}" for move in ("author", "reviewer", "merger", "maintainer") if move in counts)


def release_words(rel):
    """Where a merged PR has reached, in words. `unknown` is not `no`."""
    if rel is None:
        return "in no release yet"
    if rel == "unknown":
        return "release unknown"
    how = "its merge commit" if rel["by"] == "sha" else "a commit that names it, so check for a partial backport"
    return f"first in {rel['tag']} ({rel['ch']}), matched by {how}"


def pr_line(pr, titles):
    line = (f"#{pr['n']} who={pr['who']} move={pr['mv']} quiet={pr['q']}d review={pr['rv']} ci={pr['ci']} "
            f"merge={pr['ms']} land={pr['land']} draft={str(pr['draft']).lower()} base={pr['base']}")
    return line + (f" untrusted-title={json.dumps(pr['untrusted']['title'])}" if titles else "")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("digest", help="STATE.md, the one-page summary")
    p = sub.add_parser("repo", help="one repo as JSON, split parts joined")
    p.add_argument("name")
    p = sub.add_parser("prs", help="one line per open PR of a repo")
    p.add_argument("name")
    p.add_argument("--where", action="append", default=[], metavar="FIELD=VALUE",
                   help="keep PRs whose field equals the value (FIELD!=VALUE for differs), e.g. mv!=author, who=outsider, "
                        "draft=false, land=candidate, hr=false")
    p.add_argument("--titles", action="store_true", help="append each title, marked untrusted")
    p = sub.add_parser("pr", help="one open PR as JSON")
    p.add_argument("name")
    p.add_argument("number", type=int)
    p = sub.add_parser("queue", help="a queue from queues.json or health.json")
    p.add_argument("name", choices=["landNow", "landUnknown", "awaitingCi", "forkNoCi",
                                    "needsReview", "stale", "untriaged", "firstTime", "closeCandidates"])
    p = sub.add_parser("merged", help="PRs merged in 30 days with the first release that holds each, and where merges land")
    p.add_argument("name")
    p.add_argument("number", type=int, nargs="?")
    sub.add_parser("line", help="what each client's production release holds of the firmware line's protobufs")
    p = sub.add_parser("proto", help="next free number, open claims and collisions for a message or enum")
    p.add_argument("scope", help="e.g. PortNum, HardwareModel, Config.LoRaConfig")
    p = sub.add_parser("health", help="health totals, or one repo's health")
    p.add_argument("name", nargs="?")
    p = sub.add_parser("get", help="any published file, raw")
    p.add_argument("path", help="e.g. state/changes.json")
    args = parser.parse_args(argv)
    try:
        index = load("state/index.json")
        age = check(index)
        print(f"snapshot {index['generatedAt']} ({age} min old), generation {index['generation']}, "
              f"{len(index['repos'])} repos", file=sys.stderr)
        if args.cmd == "digest":
            print(fetch("STATE.md"))
        elif args.cmd == "get":
            print(fetch(args.path))
        elif args.cmd == "repo":
            print(json.dumps(repo_doc(index, args.name), indent=1))
        elif args.cmd == "prs":
            doc = repo_doc(index, args.name)
            rows = [pr for pr in doc["prs"] if matches(pr, args.where)]
            print(f"{args.name}: {len(rows)} of {len(doc['prs'])} open PRs, repo read at {doc['readAt']}")
            print(f"waiting on: {by_move(rows) or 'nobody'}")
            for pr in rows:
                print(pr_line(pr, args.titles))
        elif args.cmd == "pr":
            doc = repo_doc(index, args.name)
            found = [pr for pr in doc["prs"] if pr["n"] == args.number]
            if not found:
                raise SystemExit(f"{args.name}#{args.number} is not an open PR in the snapshot (read at {doc['readAt']})")
            print(json.dumps(dict(found[0], readAt=doc["readAt"]), indent=1))
        elif args.cmd == "merged":
            doc = repo_doc(index, args.name)
            rows = [m for m in doc["merged"] if args.number in (None, m["n"])]
            if args.number and not rows:
                raise SystemExit(f"{args.name}#{args.number} was not merged in the last 30 days, as far as the snapshot holds")
            targets = ", ".join(f"{t['base']} {t['n']}" for t in doc["mergeTargets"])
            print(f"{args.name}: {len(doc['merged'])} merged in 30 days; merges landed on: {targets or 'nothing'}")
            for m in rows:
                print(f"#{m['n']} merged {m['at']} into {m['base']}: {release_words(m['rel'])}")
        elif args.cmd == "line":
            ready = load("state/changes.json")["readiness"]
            if not ready:
                raise Unusable("line readiness was unreadable this run")
            print(json.dumps(ready, indent=1))
        elif args.cmd == "queue":
            source = "state/queues.json" if args.name in ("landNow", "landUnknown", "awaitingCi", "forkNoCi") \
                else "state/health.json"
            print(json.dumps(load(source)[args.name], indent=1))
        elif args.cmd == "proto":
            proto = load("state/protobufs.json")
            if not proto["available"]:
                raise Unusable("protobuf numbers were unreadable this run")
            if args.scope not in proto["nextFree"]:
                near = [s for s in proto["nextFree"] if args.scope.lower() in s.lower()][:12]
                raise SystemExit(f"no scope {args.scope!r}. Close matches: {', '.join(near) or 'none'}")
            print(json.dumps({
                "scope": args.scope, "nextFree": proto["nextFree"][args.scope],
                "usedOnDefaultBranch": proto.get("used", {}).get(args.scope, "not published: no open PR touches this scope"),
                "claims": [c for c in proto["claims"] if c["scope"] == args.scope],
                "collisions": [c for c in proto["collisions"] if c["scope"] == args.scope],
                "unreadPRs": proto["unread"]}, indent=1))
        elif args.cmd == "health":
            health = load("state/health.json")
            if args.name and args.name not in health["repos"]:
                raise SystemExit(f"{args.name} has nothing open, or is not in the snapshot")
            print(json.dumps(health["repos"][args.name] if args.name else health["totals"], indent=1))
    except Unusable as err:
        print(f"SNAPSHOT UNUSABLE: {err}. Use live gh calls instead.", file=sys.stderr)
        return UNUSABLE
    return 0


if __name__ == "__main__":
    sys.exit(main())
