import json
import unittest

import helpers
from helpers import MAINTAINER, MERGERS, NOW, OUTSIDER, comment, issue, merged, pull, raw, review

import crunch

BOT = {"login": "reviewbot", "__typename": "Bot"}
OTHER = {"login": "passerby", "__typename": "User"}
RELEASED = "2026-11-27T00:00:00Z"


def item(**over):
    return crunch.pr_item(pull(**over), MERGERS, "meshtastic/x", (), NOW)


class HumanReview(unittest.TestCase):
    def test_a_review_from_another_person_counts_even_a_comment_only_one(self):
        self.assertTrue(item(reviews=[], seen=[review("COMMENTED", author=OTHER)])["hr"])

    def test_bot_reviews_and_the_authors_own_replies_do_not(self):
        got = item(reviews=[], seen=[review("COMMENTED", author=BOT), review("COMMENTED", author=OUTSIDER)])
        self.assertIs(got["hr"], False)

    def test_a_cut_short_review_list_with_no_person_in_it_is_unknown(self):
        got = item(reviews=[], seen=[review("COMMENTED", author=BOT)], seen_total=11)
        self.assertIsNone(got["hr"])
        self.assertIn("hr", got["partial"])

    def test_a_deleted_reviewer_is_not_counted_as_a_person(self):
        self.assertIs(item(reviews=[], seen=[review("COMMENTED", author=None)])["hr"], False)


class MergeStateUnknown(unittest.TestCase):
    def test_a_pr_github_gave_no_merge_state_for_is_flagged_and_cannot_be_a_candidate(self):
        got = item(mergeStateStatus="UNKNOWN")
        self.assertIn("ms", got["partial"])
        self.assertEqual(got["land"], "unknown")
        self.assertNotIn("ms", item().get("partial", []))

    def test_the_digest_warns_when_merge_states_are_missing_and_is_silent_when_none_are(self):
        files = helpers.built({"x": raw("x", prs=[pull(mergeStateStatus="UNKNOWN"), pull(number=2)])})
        self.assertEqual(json.loads(files["state/health.json"])["totals"]["mergeStateUnknown"], 1)
        self.assertIn("GitHub had no merge state for 1 open PRs", files["STATE.md"])
        self.assertNotIn("no merge state", helpers.built({"x": raw("x", prs=[pull()])})["STATE.md"])


class WhoseMove(unittest.TestCase):
    def test_a_fork_pr_whose_ci_needs_approval_waits_on_a_maintainer(self):
        got = item(isCrossRepository=True, suites=[helpers.suite("ACTION_REQUIRED")], ci=None, reviews=[])
        self.assertEqual(got["mv"], "maintainer")

    def test_requested_changes_failing_ci_conflicts_threads_and_drafts_wait_on_the_author(self):
        cases = [dict(reviews=[review("CHANGES_REQUESTED")]), dict(ci="FAILURE"), dict(mergeStateStatus="DIRTY"),
                 dict(threads=[False]), dict(isDraft=True)]
        self.assertEqual([item(**c)["mv"] for c in cases], ["author"] * 5)

    def test_an_approved_clean_pr_waits_on_a_merger(self):
        self.assertEqual(item()["mv"], "merger")

    def test_anything_else_waits_on_a_reviewer(self):
        self.assertEqual([item(reviews=[])["mv"], item(reviews=[review(author=OTHER)])["mv"]], ["reviewer"] * 2)


class QuietDays(unittest.TestCase):
    BASE = dict(createdAt="2026-11-01T00:00:00Z", updatedAt="2026-12-12T00:00:00Z", committed="2026-11-02T00:00:00Z",
                reviews=[])

    def test_quiet_runs_from_the_last_thing_a_person_did(self):
        got = item(**self.BASE, comments=[comment("2026-11-20T12:00:00Z")])
        self.assertEqual(got["q"], 23)

    def test_bot_comments_and_bot_reviews_do_not_reset_it(self):
        got = item(**self.BASE, comments=[comment("2026-12-12T00:00:00Z", BOT)],
                   seen=[dict(review("COMMENTED", author=BOT), submittedAt="2026-12-11T00:00:00Z")])
        self.assertEqual(got["q"], 41)

    def test_a_review_from_a_person_resets_it(self):
        got = item(**self.BASE, seen=[dict(review("COMMENTED", author=OTHER), submittedAt="2026-12-03T12:00:00Z")])
        self.assertEqual(got["q"], 10)

    def test_a_commit_dated_after_the_last_update_is_not_believed(self):
        got = item(**dict(self.BASE, committed="2027-06-01T00:00:00Z", updatedAt="2026-11-13T12:00:00Z"))
        self.assertEqual(got["q"], 30)

    def test_a_bots_own_push_does_not_reset_its_pr(self):
        got = item(**dict(self.BASE, committed="2026-12-10T00:00:00Z", author=BOT))
        self.assertEqual(got["q"], 42)

    def test_an_issue_counts_from_its_last_human_comment(self):
        got = crunch.issue_item(issue(created="2026-09-01T00:00:00Z", updated="2026-12-01T00:00:00Z",
                                      comments=[comment("2026-10-14T12:00:00Z"), comment("2026-12-01T00:00:00Z", BOT)]),
                                MERGERS, NOW, RELEASED)
        self.assertEqual(got["q"], 60)


class Untriaged(unittest.TestCase):
    def check(self, **over):
        fields = dict(created="2026-12-01T00:00:00Z", updated="2026-12-01T00:00:00Z")
        fields.update(over)
        return crunch.untriaged(issue(**fields), MERGERS, RELEASED)

    def test_a_bare_report_since_the_release_is_untriaged(self):
        self.assertEqual([self.check(), self.check(labels=["bug"]), self.check(labels=["Bug", "triage"])], [True] * 3)

    def test_a_report_from_before_the_release_is_not(self):
        self.assertIs(self.check(created="2026-11-26T00:00:00Z"), False)

    def test_a_feature_request_is_not_a_bug_report(self):
        self.assertEqual([self.check(labels=["enhancement"]), self.check(labels=["feature request", "bug"])], [False] * 2)

    def test_any_label_a_form_does_not_apply_means_someone_looked(self):
        self.assertIs(self.check(labels=["bug", "mesh"]), False)

    def test_an_assignee_or_a_milestone_means_someone_looked(self):
        self.assertEqual([self.check(assignees=1), self.check(milestone={"title": "2.8"})], [False] * 2)

    def test_a_reply_from_someone_with_merge_rights_means_someone_looked(self):
        self.assertIs(self.check(comments=[comment("2026-12-02T00:00:00Z", MAINTAINER)]), False)
        self.assertIs(self.check(comments=[comment("2026-12-02T00:00:00Z", OTHER)]), True)

    def test_a_maintainers_own_issue_or_a_bots_is_not_a_report_waiting_for_one(self):
        mine, bots = issue(created="2026-12-01T00:00:00Z"), issue(created="2026-12-01T00:00:00Z")
        mine["author"], bots["author"] = MAINTAINER, BOT
        self.assertEqual([crunch.untriaged(i, MERGERS, RELEASED) for i in (mine, bots)], [False, False])

    def test_labels_out_of_view_make_it_unknown(self):
        cut = issue(created="2026-12-01T00:00:00Z", labels=["bug"])
        cut["labels"]["totalCount"] = 12
        self.assertIsNone(crunch.untriaged(cut, MERGERS, RELEASED))

    def test_older_comments_out_of_view_make_it_unknown(self):
        self.assertIsNone(self.check(comments=[comment("2026-12-02T00:00:00Z", OTHER)], comment_total=9))


class TriageWindow(unittest.TestCase):
    def since(self, *releases):
        doc = raw("x")
        doc["meta"]["releases"]["nodes"] = [
            {"tagName": "t", "isDraft": draft, "isPrerelease": pre, "publishedAt": at} for at, pre, draft in releases]
        return crunch.last_release(doc), crunch.triage_since(doc, NOW)

    def test_a_full_release_wins_over_a_newer_prerelease_and_drafts_never_count(self):
        got = self.since(("2026-12-05T00:00:00Z", True, False), ("2026-11-20T00:00:00Z", False, False),
                         ("2026-12-09T00:00:00Z", False, True))
        self.assertEqual(got, ("2026-11-20T00:00:00Z", "2026-11-20T00:00:00Z"))

    def test_a_repo_that_only_ships_prereleases_uses_the_newest(self):
        got = self.since(("2026-11-10T00:00:00Z", True, False), ("2026-11-21T00:00:00Z", True, False))
        self.assertEqual(got[1], "2026-11-21T00:00:00Z")

    def test_a_release_today_still_looks_back_two_weeks(self):
        self.assertEqual(self.since(("2026-12-13T09:00:00Z", False, False))[1], "2026-11-29T12:00:00Z")

    def test_an_old_release_or_none_looks_back_ninety_days_at_most(self):
        self.assertEqual(self.since(("2022-12-05T00:00:00Z", False, False))[1], "2026-09-14T12:00:00Z")
        self.assertEqual(self.since(), (None, "2026-09-14T12:00:00Z"))


class CloseCandidates(unittest.TestCase):
    def raws(self, closes, state="MERGED"):
        pr = merged(40, OUTSIDER, MAINTAINER, "2026-12-03T00:00:00Z", closes=closes)
        if state != "MERGED":
            pr["mergedAt"] = None
        return {"x": raw("x", closed=[pr]), "y": raw("y")}

    def test_an_open_issue_a_merged_pr_closes_is_listed_with_its_pr(self):
        got = crunch.close_candidates(self.raws([("meshtastic/y", 9, "OPEN")]), "meshtastic", {"x", "y"})
        self.assertEqual(got, [{"repo": "y", "n": 9, "by": "x", "pr": 40, "merged": "2026-12-03", "base": "main", "default": True}])

    def test_a_merge_into_another_branch_is_listed_apart_and_not_counted(self):
        raws = self.raws([("meshtastic/y", 9, "OPEN")])
        raws["x"]["recentlyClosedPullRequests"][0]["baseRefName"] = "feature"
        got = crunch.close_candidates(raws, "meshtastic", {"x", "y"})
        self.assertEqual([(r["base"], r["default"]) for r in got], [("feature", False)])
        files = crunch.build(raws, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x", "y"), NOW, "g")
        totals = json.loads(files["state/health.json"])["totals"]
        self.assertEqual((totals["closeCandidates"], totals["closeOnOtherBranch"]), (0, 1))
        self.assertIn("merged to the default branch: 0; by a PR merged to another branch: 1", files["STATE.md"])

    def test_an_issue_already_closed_is_not(self):
        self.assertEqual(crunch.close_candidates(self.raws([("meshtastic/y", 9, "CLOSED")]), "meshtastic", {"x", "y"}), [])

    def test_a_pr_closed_without_merging_proves_nothing(self):
        raws = self.raws([("meshtastic/y", 9, "OPEN")], state="CLOSED")
        self.assertEqual(crunch.close_candidates(raws, "meshtastic", {"x", "y"}), [])

    def test_an_issue_outside_the_swept_repos_is_never_named(self):
        raws = self.raws([("meshtastic/secret", 9, "OPEN"), ("elsewhere/y", 9, "OPEN")])
        self.assertEqual(crunch.close_candidates(raws, "meshtastic", {"x", "y"}), [])


class HealthFile(unittest.TestCase):
    def build(self, flow=None, prev_trends=(), stale=None):
        quiet = dict(createdAt="2026-10-01T00:00:00Z", updatedAt="2026-10-05T00:00:00Z", committed="2026-10-02T00:00:00Z")
        prs = [pull(number=1, reviews=[], **quiet), pull(number=2, **quiet), pull(number=3, isDraft=True, reviews=[], **quiet),
               pull(number=4, reviews=[], createdAt="2026-12-10T00:00:00Z", updatedAt="2026-12-10T00:00:00Z",
                    committed="2026-12-10T00:00:00Z")]
        issues = [issue(number=7, created="2026-12-01T00:00:00Z", updated="2026-12-01T00:00:00Z"), issue(number=8)]
        landed = [merged(50, OUTSIDER, MAINTAINER, "2026-12-03T00:00:00Z")]  # makes MAINTAINER a known merger
        raws = {"x": raw("x", prs=prs, issues=issues, closed=landed), "empty": raw("empty")}
        allow = helpers.allow("x", "empty")
        if stale:
            allow["repos"][0]["stale"] = stale
        files = crunch.build(raws, {"edges": [], "errors": []}, {"github": {}}, allow, NOW, "g", flow=flow,
                             prev_trends=prev_trends)
        return files, json.loads(files["state/health.json"])

    def test_counts_skip_drafts_and_split_stale_by_whose_move(self):
        _, health = self.build()
        repo = health["repos"]["x"]
        self.assertEqual((repo["needsReview"], repo["stale"], repo["untriaged"], repo["staleIssues"]),
                         (2, {"author": 0, "reviewer": 1, "merger": 1, "maintainer": 0}, 1, 0))
        self.assertEqual([(r["n"], r["mv"]) for r in health["stale"]], [(1, "reviewer"), (2, "merger")])
        self.assertEqual([r["n"] for r in health["needsReview"]], [1, 4])

    def test_a_repo_with_nothing_open_is_left_out(self):
        self.assertEqual(list(self.build()[1]["repos"]), ["x"])

    def test_a_per_repo_limit_from_the_allowlist_overrides_the_default(self):
        self.assertEqual(self.build(stale={"pr": 100})[1]["totals"]["stale"], 0)

    def test_an_unread_ci_queue_is_unknown_not_zero(self):
        files, health = self.build()
        self.assertEqual((health["ciQueueAvailable"], health["totals"]["ciQueued"]), (False, None))
        self.assertIn("workflow runs in the unknown busiest repos: queued unknown, running unknown", files["STATE.md"])

    def test_a_read_ci_queue_is_summed(self):
        files, health = self.build(flow={"ciQueue": {"x": {"queued": 3, "running": 2}, "y": {"queued": 4, "running": 0}}})
        self.assertEqual((health["totals"]["ciQueued"], health["totals"]["ciRunning"]), (7, 2))
        self.assertIn("workflow runs in the 2 busiest repos: queued 7, running 2", files["STATE.md"])

    def test_the_digest_and_index_carry_the_totals(self):
        files, _ = self.build()
        self.assertIn("no person but the author has reviewed: 2 (0 more unknown)", files["STATE.md"])
        self.assertIn("quiet for more than 30 days: 2, waiting on: author 0, reviewer 1, merger 1, maintainer 0",
                      files["STATE.md"])
        self.assertEqual(json.loads(files["state/index.json"])["health"]["untriaged"], 1)

    def test_bot_prs_are_not_waiting_for_a_first_review_and_cut_short_lists_are_counted_apart(self):
        prs = [pull(number=1, reviews=[]), pull(number=2, reviews=[], author=BOT),
               pull(number=3, reviews=[], seen=[review("COMMENTED", author=BOT)], seen_total=11)]
        files = crunch.build({"x": raw("x", prs=prs)}, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x"),
                             NOW, "g")
        health = json.loads(files["state/health.json"])
        self.assertEqual((health["totals"]["needsReview"], health["totals"]["reviewUnknown"]), (1, 1))
        self.assertEqual([(r["n"], r["who"]) for r in health["needsReview"]], [(1, "outsider")])
        self.assertIn("has reviewed: 1 (1 more unknown)", files["STATE.md"])

    def test_a_long_queue_publishes_its_oldest_rows_and_the_full_count(self):
        prs = [pull(number=n, reviews=[], createdAt=f"2026-{1 + n // 28:02d}-{1 + n % 28:02d}T00:00:00Z") for n in range(60)]
        files = crunch.build({"x": raw("x", prs=prs)}, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x"),
                             NOW, "g")
        health = json.loads(files["state/health.json"])
        self.assertEqual((health["totals"]["needsReview"], len(health["needsReview"])), (60, 40))
        self.assertEqual(health["needsReview"][0]["n"], 0)


class Trends(unittest.TestCase):
    HEALTH = {"x": {"outsiderWait": {"openN": 3, "openMedianD": 12, "mergedN": 0, "mergedMedianH": None},
                    "needsReview": 2, "stale": {"author": 1, "reviewer": 2, "merger": 0, "maintainer": 0}},
              "small": {"outsiderWait": {"openN": 2, "openMedianD": 1, "mergedN": 2, "mergedMedianH": 5},
                        "needsReview": 0, "stale": {"author": 0, "reviewer": 0, "merger": 0, "maintainer": 0}}}
    TOTALS = {"needsReview": 2, "stale": 3, "untriaged": 0, "closeCandidates": 0, "ciQueued": None}

    def test_todays_row_replaces_itself_and_earlier_days_stay(self):
        prev = [{"day": "2026-12-12", "org": {}, "repos": {}}, {"day": "2026-12-13", "org": {"stale": 99}, "repos": {}}]
        rows = crunch.trend_rows(prev, self.HEALTH, self.TOTALS, NOW)
        self.assertEqual([r["day"] for r in rows], ["2026-12-12", "2026-12-13"])
        self.assertEqual(rows[1]["org"], {"needsReview": 2, "stale": 3, "untriaged": 0, "closeCandidates": 0})

    def test_only_repos_with_three_outside_prs_get_a_row(self):
        rows = crunch.trend_rows([], self.HEALTH, self.TOTALS, NOW)
        self.assertEqual(rows[0]["repos"], {"x": [3, 12, 0, None, 2, 3]})

    def test_rows_past_ninety_days_fall_off(self):
        prev = [{"day": f"2026-{m:02d}-{d:02d}", "org": {}, "repos": {}} for m in range(6, 12) for d in range(1, 29)]
        rows = crunch.trend_rows(prev, self.HEALTH, self.TOTALS, NOW)
        self.assertEqual((len(rows), rows[-1]["day"], rows[0]["day"]), (90, "2026-12-13", "2026-08-24"))


if __name__ == "__main__":
    unittest.main()
