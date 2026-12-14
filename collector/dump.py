#!/usr/bin/env python3
"""Dump raw state for each allowlisted public repo. Standard library only."""
import datetime as dt
import json
import os
import pathlib
import re
import sys
import time
import zlib
import urllib.error
import urllib.request

API = "https://api.github.com/graphql"
HERE = pathlib.Path(__file__).resolve().parent
CLOSED_DAYS = 90  # the outsider rule reads 90 days of merges; crunch publishes 30
REST = "https://api.github.com"
CARRY_HOURS = 6  # a repo with no visible change is still re-read this often: CI and merge state move silently
PENDING_HOURS = 1  # sooner when its last read had CI still running
SHAPE = 3  # raise when a query gains a field crunch reads, so an older cached dump is not reused
ISO = "%Y-%m-%dT%H:%M:%SZ"

OPEN_PRS = """
query($owner:String!,$name:String!,$cursor:String,$first:Int=50){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    pullRequests(states:OPEN,first:$first,after:$cursor,orderBy:{field:CREATED_AT,direction:ASC}){
      totalCount pageInfo{hasNextPage endCursor}
      nodes{
        number title isDraft createdAt updatedAt baseRefName headRefOid
        isCrossRepository authorAssociation mergeStateStatus reviewDecision
        author{login __typename}
        milestone{title}
        labels(first:10){totalCount nodes{name}}
        assignees{totalCount}
        reviewRequests{totalCount}
        latestOpinionatedReviews(first:10){totalCount nodes{state author{login __typename} commit{oid}}}
        latestReviews(first:10){totalCount nodes{state submittedAt author{login __typename}}}
        comments(last:5){totalCount nodes{createdAt author{login __typename}}}
        reviewThreads(first:50){totalCount nodes{isResolved}}
        closingIssuesReferences(first:5){totalCount nodes{number repository{nameWithOwner}}}
        files(first:100){totalCount nodes{path}}
        commits(last:1){nodes{commit{
          committedDate
          statusCheckRollup{state}
          checkSuites(first:20){totalCount nodes{conclusion status workflowRun{event}}}
        }}}
      }
    }
  }
}"""

OPEN_ISSUES = """
query($owner:String!,$name:String!,$cursor:String,$first:Int=100){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    issues(states:OPEN,first:$first,after:$cursor,orderBy:{field:CREATED_AT,direction:ASC}){
      totalCount pageInfo{hasNextPage endCursor}
      nodes{
        number title createdAt updatedAt authorAssociation
        author{login __typename}
        milestone{title}
        labels(first:10){totalCount nodes{name}}
        assignees{totalCount}
        comments(last:5){totalCount nodes{createdAt author{login __typename}}}
      }
    }
  }
}"""

CLOSED_PRS = """
query($owner:String!,$name:String!,$cursor:String,$first:Int=100){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    pullRequests(states:[MERGED,CLOSED],first:$first,after:$cursor,orderBy:{field:UPDATED_AT,direction:DESC}){
      pageInfo{hasNextPage endCursor}
      nodes{
        number state createdAt updatedAt closedAt mergedAt baseRefName
        isCrossRepository
        author{login __typename}
        mergedBy{login __typename}
        mergeCommit{oid}
        closingIssuesReferences(first:5){totalCount nodes{number state repository{nameWithOwner}}}
      }
    }
  }
}"""

REPO_META = """
query($owner:String!,$name:String!){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    isPrivate isArchived
    defaultBranchRef{name target{... on Commit{oid statusCheckRollup{state}}}}
    mergeCommitAllowed squashMergeAllowed rebaseMergeAllowed autoMergeAllowed
    mergeQueue{id}
    codeowners:object(expression:"HEAD:.github/CODEOWNERS"){oid}
    codeownersRoot:object(expression:"HEAD:CODEOWNERS"){oid}
    codeownersDocs:object(expression:"HEAD:docs/CODEOWNERS"){oid}
    submodules(first:10){nodes{path gitUrl subprojectCommitOid}}
    releases(first:30,orderBy:{field:CREATED_AT,direction:DESC}){
      nodes{tagName name isDraft isPrerelease publishedAt}
    }
    refs(refPrefix:"refs/tags/",first:20,orderBy:{field:TAG_COMMIT_DATE,direction:DESC}){
      nodes{name target{oid}}
    }
  }
}"""

OBJECT = """
query($owner:String!,$name:String!,$expr:String!){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    object(expression:$expr){__typename oid ... on Blob{text isTruncated}}
  }
}"""


FINGERPRINT = """
    r%d:repository(owner:$owner,name:"%s"){
      pushedAt
      defaultBranchRef{target{oid}}
      pullRequests(first:1,orderBy:{field:UPDATED_AT,direction:DESC}){totalCount nodes{updatedAt}}
      issues(first:1,orderBy:{field:UPDATED_AT,direction:DESC}){totalCount nodes{updatedAt}}
    }"""


def fingerprints(token, owner, names, budget):
    """One cheap query: what changed in each repo since anything was last touched."""
    for name in names:
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,100}", name):
            raise RuntimeError(f"refusing repo name {name!r}")
    query = "query($owner:String!){rateLimit{cost remaining limit}%s}" % "".join(
        FINGERPRINT % (i, name) for i, name in enumerate(names))
    data, _ = gql(token, query, {"owner": owner}, budget)
    return {name: json.dumps(data[f"r{i}"], sort_keys=True) if data.get(f"r{i}") else None
            for i, name in enumerate(names)}


def ci_pending(raw):
    """True when the last read saw CI still running on the default branch or on any open PR."""
    def state(commit):
        return ((commit or {}).get("statusCheckRollup") or {}).get("state")
    prs = raw.get("openPullRequests", [])
    heads = [((pr.get("commits") or {}).get("nodes") or [{}])[0].get("commit") for pr in prs]
    default = ((raw.get("meta") or {}).get("defaultBranchRef") or {}).get("target")
    # a fork PR with no rollup may be waiting for a maintainer to approve its run; approval moves no timestamp
    waiting = any(pr.get("isCrossRepository") and not state(c) for pr, c in zip(prs, heads))
    unsettled = any(pr.get("mergeStateStatus") == "UNKNOWN" for pr in prs)  # GitHub had not worked it out yet
    return waiting or unsettled or any(state(c) in ("PENDING", "EXPECTED") for c in heads + [default])


def carry_hours(name, pending):
    """How long a dump may be reused. Repos expire up to two hours apart so they are not all re-read in one run."""
    if pending:
        return PENDING_HOURS
    return CARRY_HOURS - (zlib.crc32(name.encode()) % 8) / 4


def should_carry(prev, fingerprint, now, full=False, max_hours=CARRY_HOURS):
    """Reuse the last dump of a repo only when nothing visible changed and it is recent enough."""
    if full or not prev or not fingerprint or prev.get("fingerprint") != fingerprint or prev.get("shape") != SHAPE:
        return False
    try:
        read = dt.datetime.strptime(prev["dumpedAt"], ISO).replace(tzinfo=dt.timezone.utc)
    except (KeyError, TypeError, ValueError):
        return False
    return dt.timedelta(0) <= now - read < dt.timedelta(hours=max_hours)


REST_SEEN = {"calls": 0, "limit": None, "remaining": None}


class Budget:
    def __init__(self):
        self.cost = 0
        self.calls = 0
        self.remaining = None
        self.limit = None

    def note(self, rate):
        self.cost += rate["cost"]
        self.calls += 1
        self.remaining = rate["remaining"]
        self.limit = rate["limit"]


GATEWAY_CODES = (502, 503, 504)
MIN_PAGE = 10


class Gateway(RuntimeError):
    """GitHub gave up building the response; the same query with a smaller page usually succeeds."""


def gql(token, query, variables, budget, attempts=3):
    body = json.dumps({"query": query, "variables": variables}).encode()
    for attempt in range(attempts):
        req = urllib.request.Request(API, data=body, headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "org-state-collector",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.load(resp)
        except (urllib.error.URLError, TimeoutError) as err:
            if attempt == attempts - 1:
                gave_up = isinstance(err, TimeoutError) or getattr(err, "code", None) in GATEWAY_CODES
                raise (Gateway if gave_up else RuntimeError)(f"request failed: {err}") from err
            time.sleep(2 * (attempt + 1))
            continue
        if payload.get("errors") and not payload.get("data"):
            raise RuntimeError(json.dumps(payload["errors"])[:500])
        data = payload["data"]
        budget.note(data["rateLimit"])
        return data, payload.get("errors") or []
    raise RuntimeError("unreachable")


def paged(token, query, owner, name, key, budget, keep=lambda n: True):
    nodes, errors, cursor, total = [], [], None, None
    size = int(re.search(r"\$first:Int=(\d+)", query).group(1))
    while True:
        try:
            data, errs = gql(token, query, {"owner": owner, "name": name, "cursor": cursor, "first": size}, budget)
        except Gateway:
            if size // 2 < MIN_PAGE:
                raise
            size //= 2
            continue
        errors += errs
        conn = data["repository"][key]
        total = conn.get("totalCount", total)
        page = [n for n in conn["nodes"] if n]
        kept = [n for n in page if keep(n)]
        nodes += kept
        if not conn["pageInfo"]["hasNextPage"] or len(kept) < len(page):
            return nodes, total, errors
        cursor = conn["pageInfo"]["endCursor"]


def read_object(token, owner, name, path, kind, budget):
    data, _ = gql(token, OBJECT, {"owner": owner, "name": name, "expr": f"HEAD:{path}"}, budget)
    obj = data["repository"]["object"]
    if obj is None or obj["__typename"] != kind:
        raise RuntimeError(f"{path} is not a {kind} at HEAD")
    if kind == "Blob":
        if obj["isTruncated"] or obj["text"] is None:
            raise RuntimeError(f"{path} could not be read whole")
        return obj["text"]
    return obj["oid"]


def rest(token, path):
    req = urllib.request.Request(f"{REST}{path}", headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "org-state-collector"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        REST_SEEN.update(calls=REST_SEEN["calls"] + 1, limit=resp.headers.get("x-ratelimit-limit"),
                         remaining=resp.headers.get("x-ratelimit-remaining"))
        return json.load(resp)


def branch_rules(token, owner, name, branch):
    """Rulesets and classic protection as this token sees them; None where it cannot read."""
    out = {}
    for key, path in (("rulesets", f"/repos/{owner}/{name}/rules/branches/{branch}"),
                      ("branch", f"/repos/{owner}/{name}/branches/{branch}")):
        try:
            out[key] = rest(token, path)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            out[key] = None
    if isinstance(out["branch"], dict):
        out["branch"] = {"protected": out["branch"].get("protected"),
                         "protection": out["branch"].get("protection")}
    return out


MERGE_STATES = """
query($owner:String!,$name:String!,$cursor:String,$first:Int=25){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    pullRequests(states:OPEN,first:$first,after:$cursor){
      totalCount pageInfo{hasNextPage endCursor} nodes{number mergeStateStatus}}
  }
}"""
SETTLE_SECONDS = 5


def settle_merge_states(token, owner, name, prs, budget, wait=time.sleep):
    """GitHub works out a merge state only once it is asked, and answers UNKNOWN meanwhile: ask those again.

    Returns how many are still unknown.
    """
    if not any(pr["mergeStateStatus"] == "UNKNOWN" for pr in prs):
        return 0
    wait(SETTLE_SECONDS)
    try:  # small pages: working out many merge states in one request can time out on GitHub's side
        fresh, _, _ = paged(token, MERGE_STATES, owner, name, "pullRequests", budget)
    except RuntimeError:
        fresh = []  # the states stay unknown and flagged; the rest of the repo is still good
    known = {n["number"]: n["mergeStateStatus"] for n in fresh if n["mergeStateStatus"] != "UNKNOWN"}
    for pr in prs:
        if pr["mergeStateStatus"] == "UNKNOWN" and pr["number"] in known:
            pr["mergeStateStatus"] = known[pr["number"]]
    return sum(pr["mergeStateStatus"] == "UNKNOWN" for pr in prs)


def dump_repo(token, owner, name, budget, cutoff, files=(), trees=()):
    meta, errs = gql(token, REPO_META, {"owner": owner, "name": name}, budget)
    repo = meta["repository"]
    if repo is None:
        raise RuntimeError("repository not visible")
    if repo["isPrivate"]:
        raise RuntimeError("repository is private; refusing to dump")
    if name == os.environ.get("FORCE_FAIL_REPO"):
        raise RuntimeError("forced failure")
    default = repo["defaultBranchRef"]
    rules = branch_rules(token, owner, name, default["name"]) if default else None
    prs, pr_total, e1 = paged(token, OPEN_PRS, owner, name, "pullRequests", budget)
    issues, issue_total, e2 = paged(token, OPEN_ISSUES, owner, name, "issues", budget)
    settle_merge_states(token, owner, name, prs, budget)  # after the issues, to give GitHub time
    closed, _, e3 = paged(token, CLOSED_PRS, owner, name, "pullRequests", budget,
                          keep=lambda n: n["updatedAt"] >= cutoff)
    return {
        "repo": f"{owner}/{name}",
        "meta": repo,
        "rules": rules,
        "files": {p: read_object(token, owner, name, p, "Blob", budget) for p in files},
        "trees": {p: read_object(token, owner, name, p, "Tree", budget) for p in trees},
        "openPullRequests": prs, "openPullRequestTotal": pr_total,
        "openIssues": issues, "openIssueTotal": issue_total,
        "recentlyClosedPullRequests": closed,
        "partialErrors": [e.get("message", "")[:200] for e in errs + e1 + e2 + e3],
    }


def main(argv):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 2
    allow = json.loads((HERE / "allowlist.json").read_text())
    only = set(argv[1:])
    out = pathlib.Path(os.environ.get("RAW_DIR", "raw"))
    out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    cutoff = (now - dt.timedelta(days=CLOSED_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    budget, started, failed, rows = Budget(), time.time(), [], []
    assoc, drafts, carried = {}, 0, 0
    prev_dir = pathlib.Path(os.environ.get("PREV_RAW_DIR", "raw-prev"))
    full = os.environ.get("FULL_SWEEP", "") not in ("", "0", "false")
    stamp = now.strftime(ISO)
    try:
        prints = fingerprints(token, allow["org"], [e["name"] for e in allow["repos"]], budget)
    except RuntimeError as err:
        print(f"fingerprints unavailable, reading every repo: {err}", file=sys.stderr)
        prints = {}
    for entry in allow["repos"]:
        name = entry["name"]
        if only and name not in only:
            continue
        before, t0 = budget.cost, time.time()
        prev = None
        if (prev_dir / f"{name}.json").exists() and name != os.environ.get("FORCE_FAIL_REPO"):
            try:
                prev = json.loads((prev_dir / f"{name}.json").read_text())
            except json.JSONDecodeError:
                prev = None
        try:
            if should_carry(prev, prints.get(name), now, full, carry_hours(name, ci_pending(prev or {}))):
                raw, carried = prev, carried + 1
            else:
                raw = dump_repo(token, allow["org"], name, budget, cutoff,
                                entry.get("files", ()), entry.get("trees", ()))
                raw["fingerprint"], raw["dumpedAt"], raw["shape"] = prints.get(name), stamp, SHAPE
        except RuntimeError as err:
            failed.append({"repo": name, "error": str(err)[:300]})
            print(f"FAIL {name}: {err}", file=sys.stderr)
            continue
        (out / f"{name}.json").write_text(json.dumps(raw, separators=(",", ":")))
        for pr in raw["openPullRequests"]:
            assoc[pr["authorAssociation"]] = assoc.get(pr["authorAssociation"], 0) + 1
        drafts += sum(1 for r in raw["meta"]["releases"]["nodes"] if r["isDraft"])
        rows.append({"repo": name, "readAt": raw["dumpedAt"], "cost": budget.cost - before, "seconds": round(time.time() - t0, 1),
                     "openPRs": len(raw["openPullRequests"]), "openIssues": len(raw["openIssues"]),
                     "openPRTotal": raw["openPullRequestTotal"], "openIssueTotal": raw["openIssueTotal"],
                     "recentlyClosed": len(raw["recentlyClosedPullRequests"]),
                     "partialErrors": len(raw["partialErrors"])})
    report = {
        "generatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repos": len(rows), "carried": carried, "fullSweep": full, "rest": dict(REST_SEEN), "failed": failed,
        "graphqlCost": budget.cost, "graphqlCalls": budget.calls,
        "rateRemaining": budget.remaining, "rateLimit": budget.limit,
        "seconds": round(time.time() - started, 1),
        "authorAssociationSeen": assoc, "draftReleasesSeen": drafts,
        "perRepo": rows,
    }
    (out / "_report.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "perRepo"}, indent=1))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
