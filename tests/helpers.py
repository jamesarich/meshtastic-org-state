"""Hand-built raw API shapes for the crunch and gate tests."""
import datetime as dt
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "collector"))

NOW = dt.datetime(2026, 12, 13, 12, 0, tzinfo=dt.timezone.utc)
HEAD = "a" * 40
OLD = "b" * 40
MAINTAINER = {"login": "maintainer", "__typename": "User"}
OUTSIDER = {"login": "newcomer", "__typename": "User"}
MERGERS = {"maintainer"}


def review(state="APPROVED", at=HEAD, author=MAINTAINER):
    return {"state": state, "author": author, "commit": {"oid": at}}


def suite(conclusion="SUCCESS"):
    return {"conclusion": conclusion, "status": "COMPLETED", "workflowRun": {"event": "pull_request"}}


def pull(**over):
    """An open PR that passes every land-now check unless a field is overridden."""
    reviews = over.pop("reviews", [review()])
    threads = over.pop("threads", [True])
    thread_total = over.pop("thread_total", len(threads))
    suites = over.pop("suites", [suite()])
    ci = over.pop("ci", "SUCCESS")
    seen = over.pop("seen", [r for r in reviews if r["author"] != OUTSIDER])
    comments = over.pop("comments", [])
    pr = {
        "latestReviews": {"totalCount": over.pop("seen_total", len(seen)), "nodes": [
            {"state": r["state"], "author": r["author"], "submittedAt": r.get("submittedAt", "2026-12-05T00:00:00Z")}
            for r in seen]},
        "comments": {"totalCount": len(comments), "nodes": comments},
        "number": 1, "title": "Fix the thing", "isDraft": False,
        "createdAt": "2026-12-01T00:00:00Z", "updatedAt": "2026-12-10T00:00:00Z",
        "baseRefName": "main", "headRefOid": HEAD, "isCrossRepository": False,
        "authorAssociation": "CONTRIBUTOR", "mergeStateStatus": "CLEAN", "reviewDecision": None,
        "author": OUTSIDER, "milestone": None, "labels": {"totalCount": 0, "nodes": []},
        "latestOpinionatedReviews": {"totalCount": len(reviews), "nodes": reviews},
        "reviewThreads": {"totalCount": thread_total, "nodes": [{"isResolved": r} for r in threads]},
        "closingIssuesReferences": {"totalCount": 0, "nodes": []},
        "files": {"totalCount": 2, "nodes": [{"path": "src/a.c"}, {"path": "README.md"}]},
        "commits": {"nodes": [{"commit": {
            "committedDate": over.pop("committed", "2026-12-02T00:00:00Z"),
            "statusCheckRollup": {"state": ci} if ci else None,
            "checkSuites": {"totalCount": len(suites), "nodes": suites}}}]},
    }
    pr.update(over)
    return pr


def comment(at, author=OUTSIDER):
    return {"createdAt": at, "author": author}


def merged(number, author, by, at, created="2026-11-01T00:00:00Z", closes=()):
    return {"number": number, "state": "MERGED", "createdAt": created, "updatedAt": at, "closedAt": at,
            "mergedAt": at, "baseRefName": "main", "isCrossRepository": True, "author": author,
            "mergedBy": by, "mergeCommit": {"oid": "c" * 40},
            "closingIssuesReferences": {"totalCount": len(closes), "nodes": [
                {"number": n, "state": state, "repository": {"nameWithOwner": repo}} for repo, n, state in closes]}}


def issue(number=7, title="Radio reboots", created="2026-10-01T00:00:00Z", updated="2026-10-02T00:00:00Z",
          labels=(), comments=(), comment_total=None, assignees=0, milestone=None):
    return {"number": number, "title": title, "createdAt": created,
            "updatedAt": updated, "authorAssociation": "NONE", "author": OUTSIDER,
            "milestone": milestone, "labels": {"totalCount": len(labels), "nodes": [{"name": n} for n in labels]},
            "assignees": {"totalCount": assignees},
            "comments": {"totalCount": len(comments) if comment_total is None else comment_total,
                         "nodes": list(comments)}}


def raw(name, prs=(), issues=(), closed=(), rules=None, tag="v1.2.3"):
    return {
        "repo": f"meshtastic/{name}",
        "meta": {"isPrivate": False, "mergeCommitAllowed": False, "squashMergeAllowed": True,
                 "rebaseMergeAllowed": False, "autoMergeAllowed": True, "mergeQueue": None, "codeowners": None, "codeownersRoot": None, "codeownersDocs": None,
                 "defaultBranchRef": {"name": "main", "target": {"oid": HEAD, "statusCheckRollup": {"state": "SUCCESS"}}},
                 "releases": {"nodes": [{"tagName": tag, "isDraft": False, "isPrerelease": False,
                                         "publishedAt": "2026-11-27T00:00:00Z"}]}},
        "rules": rules,
        "openPullRequests": list(prs), "openIssues": list(issues),
        "recentlyClosedPullRequests": list(closed),
    }


def allow(*names):
    return {"org": "meshtastic", "repos": [{"name": n} for n in names]}


def built(raws, names=None, prev=None, generation="g2"):
    import crunch
    import releases
    rel = {"github": {n: releases.github_latest(r["meta"]["releases"]["nodes"]) for n, r in raws.items()}}
    return crunch.build(raws, {"edges": [], "errors": []}, rel, allow(*(names or raws)), NOW, generation, prev)
