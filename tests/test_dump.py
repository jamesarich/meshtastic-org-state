import datetime as dt
import unittest
import urllib.error
import urllib.request

import helpers  # noqa: F401  puts collector/ on the path

import dump

NOW = dt.datetime(2026, 12, 13, 12, 0, tzinfo=dt.timezone.utc)
PREV = {"fingerprint": "abc", "dumpedAt": "2026-12-13T09:00:00Z", "shape": dump.SHAPE}


class Carry(unittest.TestCase):
    def test_an_unchanged_repo_read_recently_is_carried(self):
        self.assertTrue(dump.should_carry(PREV, "abc", NOW))

    def test_any_visible_change_forces_a_fresh_read(self):
        self.assertFalse(dump.should_carry(PREV, "abd", NOW))

    def test_a_full_sweep_reads_everything(self):
        self.assertFalse(dump.should_carry(PREV, "abc", NOW, full=True))

    def test_an_unchanged_repo_is_still_re_read_after_six_hours(self):
        self.assertFalse(dump.should_carry(dict(PREV, dumpedAt="2026-12-13T06:00:00Z"), "abc", NOW))

    def test_a_dump_with_no_read_time_or_no_fingerprint_is_not_reused(self):
        self.assertFalse(dump.should_carry({"fingerprint": "abc"}, "abc", NOW))
        self.assertFalse(dump.should_carry({"fingerprint": None, "dumpedAt": PREV["dumpedAt"]}, None, NOW))

    def test_a_dump_from_an_older_query_shape_is_not_reused(self):
        self.assertFalse(dump.should_carry(dict(PREV, shape=dump.SHAPE - 1), "abc", NOW))
        self.assertFalse(dump.should_carry({k: v for k, v in PREV.items() if k != "shape"}, "abc", NOW))

    def test_a_repo_with_ci_running_is_re_read_within_the_hour(self):
        pending = {"openPullRequests": [{"commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": "PENDING"}}}]}}]}
        quiet = {"openPullRequests": [{"commits": {"nodes": [{"commit": {"statusCheckRollup": {"state": "SUCCESS"}}}]}},
                                      {"commits": {"nodes": []}}]}
        branch = {"openPullRequests": [], "meta": {"defaultBranchRef": {"target": {"statusCheckRollup": {"state": "PENDING"}}}}}
        self.assertEqual([dump.ci_pending(r) for r in (pending, quiet, branch, {})], [True, False, True, False])
        self.assertEqual(dump.carry_hours("firmware", True), 1)
        self.assertFalse(dump.should_carry(dict(PREV, dumpedAt="2026-12-13T10:30:00Z"), "abc", NOW, max_hours=dump.carry_hours("x", True)))

    def test_repos_expire_between_four_and_six_hours_and_not_all_at_once(self):
        hours = {dump.carry_hours(f"repo-{i}", False) for i in range(60)}
        self.assertTrue(all(4 < h <= 6 for h in hours))
        self.assertGreaterEqual(len(hours), 6)

    def test_a_fork_pr_with_no_check_state_may_be_waiting_for_approval(self):
        fork = {"openPullRequests": [{"isCrossRepository": True, "commits": {"nodes": [{"commit": {"statusCheckRollup": None}}]}}]}
        own = {"openPullRequests": [{"isCrossRepository": False, "commits": {"nodes": [{"commit": {"statusCheckRollup": None}}]}}]}
        self.assertEqual([dump.ci_pending(fork), dump.ci_pending(own)], [True, False])

    def test_a_repo_the_fingerprint_query_could_not_read_has_no_fingerprint(self):
        real, dump.gql = dump.gql, lambda *a, **k: ({"r0": None, "r1": {"pushedAt": "x"}}, [])
        try:
            got = dump.fingerprints("t", "meshtastic", ["gone", "here"], dump.Budget())
        finally:
            dump.gql = real
        self.assertEqual(got, {"gone": None, "here": '{"pushedAt": "x"}'})
        self.assertFalse(dump.should_carry(dict(PREV, fingerprint=None), got["gone"], NOW))

    def test_the_shape_number_is_raised_whenever_a_query_changes(self):
        import hashlib
        text = "".join([dump.REPO_META, dump.OPEN_PRS, dump.OPEN_ISSUES, dump.CLOSED_PRS])
        self.assertEqual((dump.SHAPE, hashlib.sha256(text.encode()).hexdigest()[:12]), (3, "3831edd8613e"),
                         "a query changed: raise SHAPE in dump.py, then record the new pair here")

    def test_a_read_time_in_the_future_is_not_trusted(self):
        self.assertFalse(dump.should_carry(dict(PREV, dumpedAt="2026-12-13T13:00:00Z"), "abc", NOW))

    def test_a_repo_name_that_could_break_the_query_is_refused(self):
        def no_network(*args, **kwargs):
            raise AssertionError("the query was sent")
        real, dump.gql = dump.gql, no_network
        try:
            with self.assertRaises(RuntimeError):
                dump.fingerprints("t", "meshtastic", ['x"){id} evil:repository(name:"y'], dump.Budget())
        finally:
            dump.gql = real


class GatewayErrors(unittest.TestCase):
    def fail_with(self, code):
        def urlopen(req, timeout):
            raise urllib.error.HTTPError(dump.API, code, "x", {}, None)
        for mod, attr, stub in ((urllib.request, "urlopen", urlopen), (dump.time, "sleep", lambda s: None)):
            self.addCleanup(setattr, mod, attr, getattr(mod, attr))
            setattr(mod, attr, stub)

    def test_a_502_after_every_retry_is_a_gateway_error(self):
        self.fail_with(502)
        with self.assertRaises(dump.Gateway):
            dump.gql("t", dump.OPEN_PRS, {}, None)

    def test_a_401_is_not_a_gateway_error(self):
        self.fail_with(401)
        with self.assertRaises(RuntimeError) as caught:
            dump.gql("t", dump.OPEN_PRS, {}, None)
        self.assertNotIsInstance(caught.exception, dump.Gateway)


class PagedShrinks(unittest.TestCase):
    def test_a_gateway_error_retries_the_same_cursor_with_a_smaller_page(self):
        asked = []

        def gql(token, query, variables, budget):
            asked.append((variables["cursor"], variables["first"]))
            if variables["first"] > 12:
                raise dump.Gateway("request failed: HTTP Error 502: Bad Gateway")
            last = variables["cursor"] == "c1"
            return {"repository": {"pullRequests": {"totalCount": 2, "nodes": [{"n": len(asked)}],
                    "pageInfo": {"hasNextPage": not last, "endCursor": "c1"}}}}, []
        real, dump.gql = dump.gql, gql
        self.addCleanup(setattr, dump, "gql", real)
        nodes, total, _ = dump.paged("t", dump.OPEN_PRS, "o", "r", "pullRequests", None)
        self.assertEqual((len(nodes), total), (2, 2))
        self.assertEqual(asked, [(None, 50), (None, 25), (None, 12), ("c1", 12)])

    def test_a_gateway_error_at_the_smallest_page_fails_the_repo(self):
        def gql(*args):
            raise dump.Gateway("request failed: HTTP Error 504: Gateway Timeout")
        real, dump.gql = dump.gql, gql
        self.addCleanup(setattr, dump, "gql", real)
        with self.assertRaises(dump.Gateway):
            dump.paged("t", dump.OPEN_PRS, "o", "r", "pullRequests", None)


class SettleMergeStates(unittest.TestCase):
    def settle(self, prs, answers):
        asked, waits = [], []

        def paged(token, query, owner, name, key, budget):
            asked.append(query)
            return [{"number": n, "mergeStateStatus": s} for n, s in answers.items()], len(answers), []
        real, dump.paged = dump.paged, paged
        self.addCleanup(setattr, dump, "paged", real)
        left = dump.settle_merge_states("t", "o", "r", prs, None, wait=waits.append)
        return left, asked, waits

    def test_states_github_had_not_worked_out_are_asked_for_again_after_a_pause(self):
        prs = [{"number": 1, "mergeStateStatus": "UNKNOWN"}, {"number": 2, "mergeStateStatus": "CLEAN"},
               {"number": 3, "mergeStateStatus": "UNKNOWN"}]
        left, asked, waits = self.settle(prs, {1: "DIRTY", 2: "BLOCKED", 3: "UNKNOWN"})
        self.assertEqual([p["mergeStateStatus"] for p in prs], ["DIRTY", "CLEAN", "UNKNOWN"])
        self.assertEqual((left, len(asked), waits), (1, 1, [dump.SETTLE_SECONDS]))

    def test_a_second_ask_that_fails_leaves_the_states_unknown_and_the_repo_readable(self):
        def paged(*args, **kwargs):
            raise RuntimeError("request failed: HTTP Error 502: Bad Gateway")
        real, dump.paged = dump.paged, paged
        self.addCleanup(setattr, dump, "paged", real)
        prs = [{"number": 1, "mergeStateStatus": "UNKNOWN"}]
        self.assertEqual(dump.settle_merge_states("t", "o", "r", prs, None, wait=lambda s: None), 1)

    def test_a_repo_with_every_state_known_costs_no_second_ask(self):
        left, asked, waits = self.settle([{"number": 1, "mergeStateStatus": "CLEAN"}], {})
        self.assertEqual((left, asked, waits), (0, [], []))

    def test_a_repo_left_with_an_unknown_merge_state_is_read_again_within_the_hour(self):
        raw = {"openPullRequests": [{"mergeStateStatus": "UNKNOWN", "isCrossRepository": False, "commits": {"nodes": [
            {"commit": {"statusCheckRollup": {"state": "SUCCESS"}}}]}}], "meta": {}}
        self.assertTrue(dump.ci_pending(raw))
        raw["openPullRequests"][0]["mergeStateStatus"] = "CLEAN"
        self.assertFalse(dump.ci_pending(raw))


if __name__ == "__main__":
    unittest.main()
