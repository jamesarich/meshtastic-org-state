"""How far work has reached: whether an author is new, the first release holding a merged PR, and what each
client's production release holds of the protobufs the firmware line was built on.

Every answer is yes, no or unknown. A source that cannot settle a question leaves it unknown.
"""
import base64
import datetime as dt
import re
import urllib.parse

import dump
import pins

ORG = pins.ORG
ISO = "%Y-%m-%dT%H:%M:%SZ"
UNKNOWN = "unknown"

def is_bot(actor):
    if not actor:
        return False
    return actor.get("__typename") != "User" or actor["login"].lower().endswith("[bot]")


# --- first-time authors -----------------------------------------------------

FIRST_LABEL = re.compile(r"first[- ]?(time|contribution)", re.I)
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
SEARCH_BATCH = 40
RECHECK_HOURS = 24  # a "never merged" answer is asked again after this; "has merged" is kept


def merged_authors(raw):
    """Logins with a merged PR among the closed PRs the dump holds."""
    return {pr["author"]["login"] for pr in raw["recentlyClosedPullRequests"] if pr.get("mergedAt") and pr.get("author")}


def first_time_from_dump(pr, merged):
    """True when a label says so, False when the author has a merged PR in the dump, None when neither settles it."""
    if any(FIRST_LABEL.search(n["name"]) for n in pr["labels"]["nodes"]):
        return True
    return False if (pr.get("author") or {}).get("login") in merged else None


def lookup_pairs(raws):
    """(repo, login) for each open-PR author the dump cannot place."""
    pairs = set()
    for name, raw in raws.items():
        merged = merged_authors(raw)
        for pr in raw["openPullRequests"]:
            login = (pr.get("author") or {}).get("login")
            if login and not is_bot(pr["author"]) and LOGIN.fullmatch(login) \
                    and first_time_from_dump(pr, merged) is None:
                pairs.add((name, login))
    return sorted(pairs)


def fresh(answer, now):
    """Whether a carried answer still stands."""
    if answer["merged"]:
        return True
    return answer["at"] > (now - dt.timedelta(hours=RECHECK_HOURS)).strftime(ISO)


def earlier_merges(token, pairs, prev, now, budget):
    """{repo: {login: {"merged": bool, "at": iso}}}: whether the author has ever had a PR merged in the repo."""
    out, todo = {}, []
    for repo, login in pairs:
        answer = ((prev or {}).get(repo) or {}).get(login)
        if answer and fresh(answer, now):
            out.setdefault(repo, {})[login] = answer
        else:
            todo.append((repo, login))
    stamp = now.strftime(ISO)
    for start in range(0, len(todo), SEARCH_BATCH):
        batch = todo[start:start + SEARCH_BATCH]
        aliases = " ".join(
            f'a{i}:search(query:"repo:{ORG}/{repo} is:pr is:merged author:{login}",type:ISSUE,first:1){{issueCount}}'
            for i, (repo, login) in enumerate(batch))
        try:
            data, _ = dump.gql(token, "query{rateLimit{cost remaining limit} %s}" % aliases, {}, budget)
        except (RuntimeError, OSError, ValueError):
            continue  # these authors stay unknown this run; the answers already held are kept
        for i, (repo, login) in enumerate(batch):
            count = (data.get(f"a{i}") or {}).get("issueCount")
            if isinstance(count, int):
                out.setdefault(repo, {})[login] = {"merged": count > 0, "at": stamp}
    return out


# --- first release holding a merged PR --------------------------------------

VERSION_TAG = re.compile(r"[0-9]+\.[0-9]+")
COMPARE_PAGES = 6  # 100 commits each


def release_pairs(raw, since):
    """(tag to measure from, release) for each versioned release published since `since`, oldest first.

    The tag to measure from is the newest earlier release on the same `major.minor` line, so a hotfix on an
    older line does not come between two releases of a newer one. With none on the line it is the release before.
    """
    rels = sorted((n for n in raw["meta"]["releases"]["nodes"]
                   if not n["isDraft"] and n.get("publishedAt") and VERSION_TAG.search(n["tagName"])),
                  key=lambda n: n["publishedAt"])
    pairs = []
    for i, rel in enumerate(rels):
        if rel["publishedAt"] < since:
            continue
        line = VERSION_TAG.search(rel["tagName"]).group(0)
        same = [r["tagName"] for r in rels[:i] if VERSION_TAG.search(r["tagName"]).group(0) == line]
        pairs.append((same[-1] if same else rels[i - 1]["tagName"] if i else None, rel))
    return pairs


def subject_refs(messages):
    """PR numbers in `(#n)` on commit subjects, as squash merges, cherry-picks and backports write them.

    A revert's subject names the PR it undoes, so reverts are left out whole.
    """
    found = set()
    for message in messages:
        subject = message.split("\n")[0]
        if not re.match(r"\s*revert\b", subject, re.I):
            found.update(int(n) for n in re.findall(r"\(#([0-9]+)\)", subject))
    return found


def _commits_between(token, repo, before, tag, allowance):
    quote = urllib.parse.quote
    shas, messages, total = [], [], None
    for page in range(1, COMPARE_PAGES + 1):
        if allowance[0] <= 0:
            raise RuntimeError("no compare calls left for this run")
        allowance[0] -= 1
        data = dump.rest(token, f"/repos/{ORG}/{repo}/compare/{quote(before, safe='')}...{quote(tag, safe='')}"
                                f"?per_page=100&page={page}")
        total = data["total_commits"]
        shas += [c["sha"] for c in data["commits"]]
        messages += [c["commit"]["message"] for c in data["commits"]]
        if len(shas) >= total or not data["commits"]:
            break
    return {"shas": shas, "prs": sorted(subject_refs(messages)), "partial": len(shas) < total}


def scan_releases(token, repo, raw, since, prev, allowance):
    """One row per release published since `since`: the commits and PR numbers it added over the release before."""
    carried = {row["key"]: row for row in prev or [] if not row.get("failed")}
    rows = []
    for before, rel in release_pairs(raw, since):
        key = f"{before}...{rel['tagName']}@{rel['publishedAt']}"  # a re-cut release is a new key
        if key in carried:
            row = {k: carried[key][k] for k in ("shas", "prs", "partial")}
        elif before is None:
            row = {"shas": [], "prs": [], "partial": True}  # nothing older to measure from
        else:
            try:
                row = _commits_between(token, repo, before, rel["tagName"], allowance)
            except (RuntimeError, KeyError, TypeError, ValueError, OSError):
                # unread this run: unknown for now, asked again next run, and the other rows are kept
                row = {"shas": [], "prs": [], "partial": True, "failed": True}
        rows.append({"key": key, "tag": rel["tagName"], "at": rel["publishedAt"], "pre": rel["isPrerelease"], **row})
    return rows


def first_release(number, sha, merged_at, rows):
    """The oldest scanned release holding a merged PR, by its merge commit or by `(#n)` on a commit subject.

    None means no scanned release holds it. "unknown" means a release that might was not read whole.
    """
    for row in rows:
        if row["at"] < merged_at:
            continue
        if sha and sha in row["shas"]:
            return {"tag": row["tag"], "by": "sha", "pre": row["pre"]}
        if number in row["prs"]:
            return {"tag": row["tag"], "by": "ref", "pre": row["pre"]}
        if row["partial"]:
            return UNKNOWN
    return None


# --- firmware line readiness -------------------------------------------------

CLIENTS = (
    {"repo": "Meshtastic-Android", "store": "playStore", "source": "Play Store", "pin": "maven",
     "min": ("config.properties", r"^MIN_FW_VERSION=([0-9.]+)[ \t]*$")},
    {"repo": "Meshtastic-Apple", "store": "appStore", "source": "App Store", "pin": "submodule",
     "min": ("Meshtastic/Accessory/Accessory Manager/AccessoryManager.swift",
             r'^[ \t]*let minimumVersion = "([0-9.]+)"[ \t]*$')},
    {"repo": "web", "store": "github", "source": "GitHub release", "pin": "tree", "min": None},
    {"repo": "python", "store": "pypi", "source": "PyPI", "pin": "submodule", "min": None},
)
TREE_REFS = 8


def production_version(client, releases):
    """The version users are offered, from the store or index that serves it."""
    if client["store"] == "github":
        return (((releases.get("github") or {}).get(client["repo"]) or {}).get("full") or {}).get("tag")
    return (releases.get(client["store"]) or {}).get("version")


def release_tag(version, raw):
    """The repo's release tag for a version, or None when no published release carries it."""
    names = {n["tagName"] for n in raw["meta"]["releases"]["nodes"] if not n["isDraft"]}
    return next((tag for tag in (version, f"v{version}") if tag in names), None)


def declared_minimum(text, pattern):
    found = re.findall(pattern, text, flags=re.M)
    if len(found) != 1:
        raise pins.PinFormatError(f"expected one minimum firmware version, found {len(found)}")
    return found[0]


def line_channel(tag, releases):
    channels = releases.get("firmwareChannels") or {}
    return next((name for name in ("stable", "beta", "alpha") if tag in (channels.get(name) or [])), None)


def _contents(token, repo, path, ref):
    quote = urllib.parse.quote
    return dump.rest(token, f"/repos/{ORG}/{repo}/contents/{quote(path)}?ref={quote(ref, safe='')}")


def _text(token, repo, path, ref):
    return base64.b64decode(_contents(token, repo, path, ref)["content"]).decode()


def _submodule(token, repo, path, ref):
    entry = _contents(token, repo, path, ref)
    if not isinstance(entry, dict) or entry.get("type") != "submodule":
        raise pins.PinFormatError(f"{path} is not a submodule in {repo}@{ref}")
    return entry["sha"]


def _dir_oid(token, repo, parent, name, ref):
    for entry in _contents(token, repo, parent, ref):
        if entry["name"] == name and entry["type"] == "dir":
            return entry["sha"]
    raise pins.PinFormatError(f"no directory {name} in {repo}@{ref}")


def _client_pin(token, client, tag, proto_tags):
    """The protobufs ref a client release was built on: a commit or a tag."""
    repo = client["repo"]
    if client["pin"] == "maven":
        parsed = pins.maven_protobufs(pins.toml_version(_text(token, repo, "gradle/libs.versions.toml", tag),
                                                        "meshtastic-protobufs"))
        return parsed["commit"] or parsed["tag"]
    if client["pin"] == "submodule":
        return _submodule(token, repo, "protobufs", tag)
    oid = _dir_oid(token, repo, "packages/protobufs", "meshtastic", tag)
    found = pins.match_tree(oid, ((ref, _dir_oid(token, "protobufs", "", "meshtastic", ref))
                                  for ref in proto_tags[:TREE_REFS]))
    if not found:
        raise pins.PinFormatError("the vendored protobufs match no recent tag")
    return found


def _client_row(token, client, raws, releases, line_sha, proto_tags):
    row = {"repo": client["repo"], "source": client["source"], "version": production_version(client, releases),
           "tag": None, "pin": None, "missing": None, "minFirmware": None, "minDeclared": client["min"] is not None}
    if not row["version"]:
        return row
    row["tag"] = release_tag(row["version"], raws[client["repo"]])
    if not row["tag"]:
        return row
    failures = (pins.PinFormatError, KeyError, TypeError, ValueError, OSError)
    if client["min"]:
        try:
            path, pattern = client["min"]
            row["minFirmware"] = declared_minimum(_text(token, client["repo"], path, row["tag"]), pattern)
        except failures:
            pass  # unknown; the pin is still worth reading
    try:
        row["pin"] = _client_pin(token, client, row["tag"], proto_tags)
        quote = urllib.parse.quote
        row["missing"] = dump.rest(
            token, f"/repos/{ORG}/protobufs/compare/{quote(row['pin'], safe='')}...{line_sha}")["ahead_by"]
    except failures:
        pass  # what was read stays; the rest is unknown
    return row


def readiness(token, raws, releases, line, prev):
    """What each client's production release holds of the protobufs the line's newest release was built on.

    `missing` counts the protobufs commits the firmware release has that the client release lacks.
    """
    tag = ((line or {}).get("sinceTag") or {}).get("tag")
    if not tag:
        raise pins.PinFormatError("the release line has no release")
    same_line = bool(prev) and prev.get("tag") == tag
    proto_tags = [n["name"] for n in raws["protobufs"]["meta"]["refs"]["nodes"]]
    if same_line:
        proto = prev["protobufs"]
    else:
        sha = _submodule(token, "firmware", "protobufs", tag)
        proto = {"commit": sha, **pins.describe(sha, proto_tags, pins._comparer(token, "protobufs"))}
    kept = {c["repo"]: c for c in prev["clients"]} if same_line else {}
    clients = []
    for client in CLIENTS:
        before = kept.get(client["repo"])
        version = production_version(client, releases)
        if before and before["version"] == version and before["missing"] is not None \
                and (before["minFirmware"] or not before["minDeclared"]):
            clients.append(before)
        else:
            clients.append(_client_row(token, client, raws, releases, proto["commit"], proto_tags))
    return {"line": line["branch"], "tag": tag, "channel": line_channel(tag, releases), "protobufs": proto,
            "clients": clients}
