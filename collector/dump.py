#!/usr/bin/env python3
"""Dump raw state for each allowlisted public repo. Standard library only."""
import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

API = "https://api.github.com/graphql"
HERE = pathlib.Path(__file__).resolve().parent
CLOSED_DAYS = 90  # the outsider rule reads 90 days of merges; crunch publishes 30
REST = "https://api.github.com"

OPEN_PRS = """
query($owner:String!,$name:String!,$cursor:String){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    pullRequests(states:OPEN,first:50,after:$cursor,orderBy:{field:CREATED_AT,direction:ASC}){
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
        reviewThreads(first:50){totalCount nodes{isResolved}}
        closingIssuesReferences(first:5){totalCount nodes{number repository{nameWithOwner}}}
        files(first:100){totalCount nodes{path}}
        commits(last:1){nodes{commit{
          statusCheckRollup{state}
          checkSuites(first:20){totalCount nodes{conclusion status workflowRun{event}}}
        }}}
      }
    }
  }
}"""

OPEN_ISSUES = """
query($owner:String!,$name:String!,$cursor:String){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    issues(states:OPEN,first:100,after:$cursor,orderBy:{field:CREATED_AT,direction:ASC}){
      totalCount pageInfo{hasNextPage endCursor}
      nodes{
        number title createdAt updatedAt authorAssociation
        author{login __typename}
        milestone{title}
        labels(first:10){totalCount nodes{name}}
        assignees{totalCount}
        comments{totalCount}
      }
    }
  }
}"""

CLOSED_PRS = """
query($owner:String!,$name:String!,$cursor:String){
  rateLimit{cost remaining limit}
  repository(owner:$owner,name:$name){
    pullRequests(states:[MERGED,CLOSED],first:100,after:$cursor,orderBy:{field:UPDATED_AT,direction:DESC}){
      pageInfo{hasNextPage endCursor}
      nodes{
        number state createdAt updatedAt closedAt mergedAt baseRefName
        isCrossRepository
        author{login __typename}
        mergedBy{login __typename}
        mergeCommit{oid}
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
                raise RuntimeError(f"request failed: {err}") from err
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
    while True:
        data, errs = gql(token, query, {"owner": owner, "name": name, "cursor": cursor}, budget)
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
    assoc, drafts = {}, 0
    for entry in allow["repos"]:
        name = entry["name"]
        if only and name not in only:
            continue
        before, t0 = budget.cost, time.time()
        try:
            raw = dump_repo(token, allow["org"], name, budget, cutoff,
                            entry.get("files", ()), entry.get("trees", ()))
        except RuntimeError as err:
            failed.append({"repo": name, "error": str(err)[:300]})
            print(f"FAIL {name}: {err}", file=sys.stderr)
            continue
        (out / f"{name}.json").write_text(json.dumps(raw, separators=(",", ":")))
        for pr in raw["openPullRequests"]:
            assoc[pr["authorAssociation"]] = assoc.get(pr["authorAssociation"], 0) + 1
        drafts += sum(1 for r in raw["meta"]["releases"]["nodes"] if r["isDraft"])
        rows.append({"repo": name, "cost": budget.cost - before, "seconds": round(time.time() - t0, 1),
                     "openPRs": len(raw["openPullRequests"]), "openIssues": len(raw["openIssues"]),
                     "openPRTotal": raw["openPullRequestTotal"], "openIssueTotal": raw["openIssueTotal"],
                     "recentlyClosed": len(raw["recentlyClosedPullRequests"]),
                     "partialErrors": len(raw["partialErrors"])})
    report = {
        "generatedAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repos": len(rows), "failed": failed,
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
