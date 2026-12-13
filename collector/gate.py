#!/usr/bin/env python3
"""Decide whether a built generation may be published. Standard library only."""
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import crunch  # noqa: E402

FIXED_FILES = ("STATE.md", "llms.txt", "state/index.json", "state/queues.json", "state/history.json",
               "state/protobufs.json", "state/changes.json", "state/health.json", "state/trends.json")
DRIFT = 2  # items opened or closed while the dump was paging
TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}


def schema_errors(value, schema, where="$"):
    """Check the subset of JSON Schema the published files use: type, required, properties, items, enum."""
    errors = []
    kinds = schema.get("type")
    if kinds:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        ok = any(isinstance(value, TYPES[k]) and not (k == "integer" and isinstance(value, bool)) for k in kinds)
        if not ok:
            return [f"{where}: expected {'/'.join(kinds)}"]
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{where}: {value!r} not allowed")
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{where}: missing {key}")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                errors += schema_errors(value[key], sub, f"{where}.{key}")
        extra = schema.get("additionalProperties")
        if isinstance(extra, dict):
            for key, item in value.items():
                if key not in schema.get("properties", {}):
                    errors += schema_errors(item, extra, f"{where}.{key}")
    if isinstance(value, list) and "items" in schema:
        for i, item in enumerate(value):
            errors += schema_errors(item, schema["items"], f"{where}[{i}]")
    return errors[:20]


def unexplained_drops(index, prev, closed_since):
    """Repos whose open PR count fell by more than 10 percent with too few closes to explain it."""
    out = []
    for name, entry in index["repos"].items():
        before = (prev.get("repos", {}).get(name) or {}).get("counts", {}).get("prs")
        if before is None:
            continue
        fell = before - entry["counts"]["prs"]
        if fell > 0.1 * before and fell > closed_since.get(name, 0):
            out.append(f"{name}: open PRs fell {before} to {entry['counts']['prs']}, "
                       f"{closed_since.get(name, 0)} closed since")
    return out


def check(files, allow, report, schemas, prev=None, closed_since=None):
    """Reasons this generation must not be published; empty means publish."""
    problems = [f"dump failed for {f['repo']}" for f in report.get("failed", [])]
    for row in report.get("perRepo", []):
        if row.get("partialErrors"):
            problems.append(f"{row['repo']}: {row['partialErrors']} partial API errors")
        for got, total in (("openPRs", "openPRTotal"), ("openIssues", "openIssueTotal")):
            if abs(row.get(total, row[got]) - row[got]) > DRIFT:
                problems.append(f"{row['repo']}: read {row[got]} of {row[total]} {got}")
    listed = {e["name"] for e in allow["repos"]}
    try:
        index = json.loads(files["state/index.json"])
        queues = json.loads(files["state/queues.json"])
    except (KeyError, json.JSONDecodeError) as err:
        return problems + [f"index or queues unreadable: {err}"]
    present = set(index.get("repos", {}))
    problems += [f"missing repo {n}" for n in sorted(listed - present)]
    problems += [f"unlisted repo {n}" for n in sorted(present - listed)]
    for path in files:
        part = re.fullmatch(r"state/repos/(.+?)(\.[0-9]+)?\.json", path)
        if path not in FIXED_FILES and not (part and part.group(1) in listed):
            problems.append(f"unlisted file {path}")
    for name, entry in index.get("repos", {}).items():
        problems += [f"{name}: no {k} count" for k in crunch.COUNT_KEYS
                     if type(entry.get("counts", {}).get(k)) is not int]
        problems += [f"{name}: file {p} not built" for p in entry.get("files", []) if p not in files]
    problems += [f"queues: no {k}" for k in crunch.QUEUE_KEYS if not isinstance(queues.get(k), list)]
    for path, text in files.items():
        budget = crunch.BUDGETS.get(path, crunch.BUDGETS["repo"] if path.startswith("state/repos/") else None)
        if budget and len(text.encode()) > budget:
            problems.append(f"{path}: {len(text.encode())} bytes over the {budget} budget")
        kind = "repo" if path.startswith("state/repos/") else path
        if kind in schemas:
            problems += [f"{path} {e}" for e in schema_errors(json.loads(text), schemas[kind])]
    if prev:
        problems += unexplained_drops(index, prev, closed_since or {})
    return problems


def closed_since_prev(raw_dir, allow, prev):
    out = {}
    for entry in allow["repos"]:
        path = raw_dir / f"{entry['name']}.json"
        if path.exists():
            closed = json.loads(path.read_text())["recentlyClosedPullRequests"]
            out[entry["name"]] = sum(1 for p in closed if (p.get("closedAt") or "") >= prev["generatedAt"])
    return out


def main():
    raw_dir = pathlib.Path(os.environ.get("RAW_DIR", "raw"))
    out = pathlib.Path(os.environ.get("OUT_DIR", "out"))
    prev_path = pathlib.Path(os.environ.get("PREV_DIR", "prev")) / "state" / "index.json"
    allow = json.loads((HERE / "allowlist.json").read_text())
    schemas = {p.stem.replace("__", "/") + ("" if p.stem == "repo" else ".json"): json.loads(p.read_text())
               for p in (HERE.parent / "schema").glob("*.json")}
    files = {str(p.relative_to(out)): p.read_text() for p in out.rglob("*") if p.is_file()}
    prev = json.loads(prev_path.read_text()) if prev_path.exists() else None
    problems = check(files, allow, json.loads((raw_dir / "_report.json").read_text()), schemas, prev,
                     closed_since_prev(raw_dir, allow, prev) if prev else None)
    for line in problems:
        print(f"GATE: {line}")
    print(f"gate: {'blocked, ' + str(len(problems)) + ' problems' if problems else 'ok'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
