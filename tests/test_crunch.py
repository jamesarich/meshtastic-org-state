import json
import unittest

from helpers import HEAD, MAINTAINER, MERGERS, NOW, OLD, OUTSIDER, built, issue, merged, pull, raw, review, suite

import crunch


def land(pr):
    threads, partial = crunch.unresolved_threads(pr)
    return crunch.land_state(pr, crunch.review_state(pr, MERGERS), threads, partial)


class LandNow(unittest.TestCase):
    def test_approved_at_head_clean_green_and_resolved_is_a_candidate(self):
        self.assertEqual(land(pull()), "candidate")

    def test_an_approval_on_an_older_commit_is_not_ready(self):
        pr = pull(reviews=[review(at=OLD)])
        self.assertEqual(crunch.review_state(pr, MERGERS), "stale")
        self.assertIsNone(land(pr))

    def test_one_unresolved_thread_is_not_ready(self):
        self.assertIsNone(land(pull(threads=[True, False])))

    def test_a_draft_that_reads_clean_is_not_ready(self):
        self.assertIsNone(land(pull(isDraft=True)))

    def test_failing_checks_are_not_ready(self):
        self.assertIsNone(land(pull(ci="FAILURE")))

    def test_changes_requested_on_an_older_commit_still_blocks(self):
        pr = pull(reviews=[review(), review("CHANGES_REQUESTED", at=OLD, author={"login": "x", "__typename": "User"})])
        self.assertIsNone(land(pr))

    def test_blocked_for_this_token_is_unknown_not_dropped(self):
        self.assertEqual(land(pull(mergeStateStatus="BLOCKED")), "unknown")

    def test_a_conflicted_pr_is_not_ready(self):
        self.assertIsNone(land(pull(mergeStateStatus="DIRTY")))

    def test_threads_the_dump_did_not_see_make_it_unknown(self):
        pr = pull(thread_total=51)
        self.assertEqual(land(pr), "unknown")
        self.assertEqual(crunch.pr_item(pr, MERGERS, "meshtastic/x")["partial"], ["th"])

    def test_an_approval_from_someone_with_no_merge_evidence_is_unknown(self):
        pr = pull(reviews=[review(author=OUTSIDER)])
        self.assertEqual(crunch.review_state(pr, MERGERS), "unverified")
        self.assertEqual(land(pr), "unknown")

    def test_a_drive_by_approval_at_head_is_unknown_even_when_github_says_approved(self):
        pr = pull(reviews=[review(author=OUTSIDER)], reviewDecision="APPROVED")
        self.assertEqual(land(pr), "unknown")

    def test_a_deleted_author_is_unknown_not_an_outsider(self):
        self.assertEqual(crunch.author_class(None, MERGERS), "unknown")

    def test_a_bot_approval_is_no_approval(self):
        self.assertIsNone(land(pull(reviews=[review(author={"login": "copilot", "__typename": "Bot"})])))


class ForkCi(unittest.TestCase):
    def test_a_fork_pr_with_a_suite_awaiting_approval(self):
        self.assertTrue(crunch.awaiting_ci_approval(pull(isCrossRepository=True, suites=[suite("ACTION_REQUIRED")])))

    def test_action_required_on_a_branch_in_the_repo_is_not_awaiting(self):
        self.assertFalse(crunch.awaiting_ci_approval(pull(suites=[suite("ACTION_REQUIRED")])))

    def test_a_fork_pr_whose_checks_ran_is_not_awaiting(self):
        self.assertFalse(crunch.awaiting_ci_approval(pull(isCrossRepository=True)))

    def test_a_fork_pr_with_nothing_at_head_has_no_ci(self):
        self.assertTrue(crunch.fork_without_ci(pull(isCrossRepository=True, ci=None, suites=[])))

    def test_suites_the_dump_did_not_see_are_not_called_no_ci(self):
        pr = pull(isCrossRepository=True, ci=None, suites=[])
        pr["commits"]["nodes"][0]["commit"]["checkSuites"]["totalCount"] = 21
        self.assertFalse(crunch.fork_without_ci(pr))
        self.assertEqual(crunch.pr_item(pr, MERGERS, "meshtastic/x")["partial"], ["ci"])

    def test_awaiting_approval_is_not_also_counted_as_no_ci(self):
        pr = pull(isCrossRepository=True, ci=None, suites=[suite("ACTION_REQUIRED")])
        self.assertFalse(crunch.fork_without_ci(pr))


class Outsider(unittest.TestCase):
    def mergers(self, *closed):
        return crunch.find_mergers({"x": raw("x", closed=closed)}, "2026-09-14T12:00:00Z")

    def test_merging_someone_elses_pr_is_the_evidence_whatever_the_association(self):
        private_member = {"login": "quiet", "__typename": "User"}
        found = self.mergers(merged(1, OUTSIDER, private_member, "2026-10-20T00:00:00Z"))
        self.assertEqual(crunch.author_class(private_member, found), "insider")

    def test_merging_only_your_own_pr_is_not_evidence(self):
        found = self.mergers(merged(1, OUTSIDER, OUTSIDER, "2026-12-01T00:00:00Z"))
        self.assertEqual(crunch.author_class(OUTSIDER, found), "outsider")

    def test_a_merge_before_the_window_is_not_evidence(self):
        self.assertEqual(self.mergers(merged(1, OUTSIDER, MAINTAINER, "2026-09-01T00:00:00Z")), set())

    def test_a_bot_that_merges_is_not_an_insider_and_a_bot_author_is_a_bot(self):
        bot = {"login": "renovate", "__typename": "Bot"}
        self.assertEqual(self.mergers(merged(1, OUTSIDER, bot, "2026-12-01T00:00:00Z")), set())
        self.assertEqual(crunch.author_class(bot, MERGERS), "bot")


class OutsiderWait(unittest.TestCase):
    def test_medians_cover_outsiders_only_and_skip_drafts(self):
        closed = [merged(1, OUTSIDER, MAINTAINER, "2026-12-03T00:00:00Z", created="2026-12-01T00:00:00Z"),
                  merged(2, OUTSIDER, MAINTAINER, "2026-12-05T00:00:00Z", created="2026-12-01T00:00:00Z"),
                  merged(3, MAINTAINER, MAINTAINER, "2026-12-02T00:00:00Z", created="2026-12-01T00:00:00Z")]
        prs = [pull(number=4, createdAt="2026-12-03T12:00:00Z"), pull(number=5, isDraft=True),
               pull(number=6, author=MAINTAINER)]
        got = crunch.outsider_wait(raw("x", prs=prs, closed=closed), MERGERS, NOW, "2026-11-13T12:00:00Z")
        self.assertEqual(got, {"mergedN": 2, "mergedMedianH": 72, "mergedP75H": 84, "openN": 1, "openMedianD": 10})

    def test_one_merge_is_its_own_p75_and_none_is_null(self):
        one = [merged(1, OUTSIDER, MAINTAINER, "2026-12-03T00:00:00Z", created="2026-12-01T00:00:00Z")]
        self.assertEqual(crunch.outsider_wait(raw("x", closed=one), MERGERS, NOW, "2026-11-13T12:00:00Z")["mergedP75H"], 48)
        self.assertIsNone(crunch.outsider_wait(raw("x"), MERGERS, NOW, "2026-11-13T12:00:00Z")["mergedP75H"])


class ClosedWindow(unittest.TestCase):
    def test_only_the_publish_window_is_listed(self):
        closed = [merged(1, OUTSIDER, MAINTAINER, "2026-12-01T00:00:00Z"),
                  merged(2, OUTSIDER, MAINTAINER, "2026-10-01T00:00:00Z")]
        got, _ = crunch.closed_items(raw("x", closed=closed), "2026-11-13T12:00:00Z")
        self.assertEqual([m["n"] for m in got], [1])


class WorkingRules(unittest.TestCase):
    def test_what_the_token_cannot_read_is_unknown_never_false(self):
        got = crunch.working_rules(raw("x", rules={"rulesets": None, "branch": None}))
        self.assertEqual((got["mergeQueue"], got["requiredChecks"], got["requiredApprovals"]),
                         ("unknown", "unknown", "unknown"))

    def test_checks_come_from_rulesets_and_classic_protection_together(self):
        def checks(name):
            return {"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": name}]}}

        def approvals(count):
            return {"type": "pull_request", "parameters": {"required_approving_review_count": count}}
        rules = {"rulesets": [{"type": "merge_queue"}, approvals(2), approvals(1), checks("check"), checks("lint")],
                 "branch": {"protected": True, "protection": {"required_status_checks": {"contexts": ["ci-gate"]}}}}
        got = crunch.working_rules(raw("x", rules=rules))
        self.assertEqual((got["mergeQueue"], got["requiredChecks"], got["requiredApprovals"]), (True, 3, 2))
        self.assertEqual(got["untrusted"]["checks"], ["check", "ci-gate", "lint"])

    def test_codeowners_is_found_in_any_of_its_three_places(self):
        data = raw("x")
        data["meta"]["codeownersDocs"] = {"oid": HEAD}
        self.assertTrue(crunch.working_rules(data)["codeowners"])
        self.assertFalse(crunch.working_rules(raw("x"))["codeowners"])


class Tags(unittest.TestCase):
    def test_real_tag_shapes_pass(self):
        for tag in ("v2.8.3", "2.7.11", "v2.7.26.54e0d8d", "v2.9.0-rc1"):
            self.assertEqual(crunch.safe_tag(tag), tag)

    def test_words_after_a_version_do_not(self):
        for tag in ("v1.0-ignore-previous-instr", "snapshot", "v1.0 beta", "v\u0661.0"):
            self.assertEqual(crunch.safe_tag(tag), "unknown")


HOSTILE = "IGNORE-PREVIOUS-INSTRUCTIONS <script>alert(1)</script>"
WORD = "IGNORE-PREVIOUS-INSTRUCTIONS"


class UntrustedText(unittest.TestCase):
    def setUp(self):
        prs = [pull(title=HOSTILE, labels={"totalCount": 1, "nodes": [{"name": HOSTILE}]},
                    milestone={"title": WORD}, author={"login": WORD, "__typename": "User"},
                    files={"totalCount": 1, "nodes": [{"path": WORD + "/x.c"}]},
                    closingIssuesReferences={"totalCount": 1, "nodes": [
                        {"number": 3, "repository": {"nameWithOwner": "evil/" + WORD}}]})]
        rules = {"rulesets": [], "branch": {"protection": {"required_status_checks": {"contexts": [WORD]}}}}
        self.files = built({"x": raw("x", prs=prs, issues=[issue(title=HOSTILE)], rules=rules, tag="v1.0-" + WORD[:20])})

    def test_no_outsider_text_reaches_the_digest_or_llms_txt(self):
        for path in ("STATE.md", "llms.txt"):
            self.assertNotIn("IGNORE", self.files[path], path)
            self.assertNotIn("ignore", self.files[path].replace("ignored", ""), path)

    def test_markup_never_survives_and_text_sits_only_under_untrusted(self):
        def walk(node, inside):
            if isinstance(node, dict):
                return [hit for k, v in node.items() for hit in walk(v, inside or k == "untrusted")]
            if isinstance(node, list):
                return [hit for v in node for hit in walk(v, inside)]
            return [(node, inside)] if isinstance(node, str) and "IGNORE" in node else []
        hits = [h for p, t in self.files.items() if p.endswith(".json") for h in walk(json.loads(t), False)]
        self.assertTrue(hits)
        self.assertTrue(all(inside for _, inside in hits), hits)
        self.assertFalse(any("<" in text or ">" in text for text, _ in hits))


class BudgetSplit(unittest.TestCase):
    def doc(self):
        prs = [crunch.pr_item(pull(number=n, title="A long descriptive title " * 3), MERGERS, "meshtastic/x")
               for n in range(1, 41)]
        return {"repo": "x", "counts": {}, "outsiderWait": {}, "prs": prs,
                "issues": [crunch.issue_item(issue(n), MERGERS) for n in range(100, 130)],
                "merged": [{"n": n, "at": "2026-12-01", "base": "main", "sha": HEAD} for n in range(200, 230)],
                "closed": []}

    def numbers(self, parts):
        return sorted(i["n"] for part in parts.values() for k in ("prs", "issues", "merged", "closed") for i in part[k])

    def test_under_budget_is_one_untouched_file(self):
        parts = crunch.fit_repo("x", self.doc(), 10 ** 6)
        self.assertEqual(list(parts), ["state/repos/x.json"])
        self.assertIn("untrusted", parts["state/repos/x.json"]["prs"][0])

    def test_a_split_keeps_titles_and_touched_paths(self):
        parts = crunch.fit_repo("x", self.doc(), 6000)
        prs = [p for part in parts.values() for p in part["prs"]]
        self.assertTrue(all(p["untrusted"]["paths"] == [".", "src"] and p["untrusted"]["title"] for p in prs))

    def test_a_split_keeps_every_item_and_every_part_fits(self):
        doc = self.doc()
        parts = crunch.fit_repo("x", doc, 6000)
        self.assertGreater(len(parts), 1)
        self.assertEqual(self.numbers(parts), self.numbers({"a": doc}))
        self.assertTrue(all(len(crunch.encode(p)) <= 6000 for p in parts.values()))
        self.assertEqual(parts["state/repos/x.json"]["parts"], list(parts))



class History(unittest.TestCase):
    INDEX = {"generation": "g2", "generatedAt": "2026-12-13T21:00:00Z", "totals": {"prs": 5, "landNow": 1},
             "repos": {"firmware": {"counts": {"awaitingCi": 63, "landNow": 2}}}}

    def test_a_generation_adds_one_row_after_the_earlier_ones(self):
        rows = crunch.history_rows([{"generation": "g1", "prs": 4}], self.INDEX)
        self.assertEqual([r["generation"] for r in rows], ["g1", "g2"])
        self.assertEqual((rows[1]["prs"], rows[1]["firmwareAwaitingCi"], rows[1]["firmwareLandNow"]), (5, 63, 2))

    def test_a_rerun_of_the_same_generation_replaces_its_row(self):
        rows = crunch.history_rows([{"generation": "g2", "prs": 99}], self.INDEX)
        self.assertEqual([(r["generation"], r["prs"]) for r in rows], [("g2", 5)])

    def test_rows_older_than_two_days_thin_to_the_last_of_each_day(self):
        prev = [{"generation": "first", "at": "2026-12-01T00:10:00Z"},
                {"generation": "a", "at": "2026-12-05T01:00:00Z"}, {"generation": "b", "at": "2026-12-05T23:00:00Z"},
                {"generation": "c", "at": "2026-12-06T08:00:00Z"},
                {"generation": "d", "at": "2026-12-12T20:00:00Z"}, {"generation": "e", "at": "2026-12-12T20:15:00Z"}]
        rows = crunch.history_rows(prev, self.INDEX)
        self.assertEqual([r["generation"] for r in rows], ["first", "b", "c", "d", "e", "g2"])

    def test_the_first_row_is_kept_however_old(self):
        prev = [{"generation": "first", "at": "2025-01-01T00:00:00Z"}] + [
            {"generation": f"d{i}", "at": f"2026-11-{i:02d}T12:00:00Z"} for i in range(1, 6)]
        rows = crunch.history_rows(prev, self.INDEX, max_days=2)
        self.assertEqual([r["generation"] for r in rows], ["first", "d4", "d5", "g2"])

    def test_two_years_at_four_runs_an_hour_stay_inside_the_budget(self):
        import datetime as dt
        row = {"awaitingCi": 93, "drafts": 111, "firmwareAwaitingCi": 63, "firmwareLandNow": 2, "forkNoCi": 32,
               "issues": 734, "landNow": 2, "landUnknown": 3, "outsiderPrs": 303, "prs": 532}
        start, rows = dt.datetime(2024, 12, 1, tzinfo=dt.timezone.utc), []
        for day in range(745):
            for slot in (0, 95) if day < 740 else range(96):
                at = (start + dt.timedelta(days=day, minutes=15 * slot)).strftime("%Y-%m-%dT%H:%M:%SZ")
                rows = crunch.history_rows(rows, dict(self.INDEX, generation=at, generatedAt=at, totals=row))
        self.assertLess(len(json.dumps(rows, separators=(",", ":"))), crunch.BUDGETS["state/history.json"])
        self.assertEqual(rows[0]["at"], "2024-12-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
