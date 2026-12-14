import json
import pathlib
import unittest

from helpers import ROOT, allow, built, issue, pull, raw

import crunch
import gate

SCHEMAS = {p.stem.replace("__", "/") + ("" if p.stem == "repo" else ".json"): json.loads(p.read_text())
           for p in (pathlib.Path(ROOT) / "schema").glob("*.json")}
OK = {"failed": []}


def raws():
    return {"a": raw("a", prs=[pull(number=n) for n in range(1, 21)], issues=[issue()]), "b": raw("b")}


def edit(files, path, change):
    doc = json.loads(files[path])
    change(doc)
    return dict(files, **{path: crunch.encode(doc)})


class Gate(unittest.TestCase):
    def test_a_complete_generation_passes(self):
        self.assertEqual(gate.check(built(raws()), allow("a", "b"), OK, SCHEMAS), [])

    def test_a_pr_whose_merge_state_github_never_worked_out_passes(self):
        files = built({"a": raw("a", prs=[pull(number=1, mergeStateStatus="UNKNOWN")]), "b": raw("b")})
        self.assertEqual(gate.check(files, allow("a", "b"), OK, SCHEMAS), [])

    def test_a_repo_the_dump_reported_failed_blocks(self):
        report = {"failed": [{"repo": "b", "error": "timeout"}]}
        self.assertIn("dump failed for b", gate.check(built(raws()), allow("a", "b"), report, SCHEMAS))

    def test_a_repo_read_with_partial_api_errors_blocks(self):
        report = {"failed": [], "perRepo": [{"repo": "a", "partialErrors": 1, "openPRs": 20, "openIssues": 1}]}
        self.assertIn("a: 1 partial API errors", gate.check(built(raws()), allow("a", "b"), report, SCHEMAS))

    def test_fewer_items_read_than_the_api_counted_blocks(self):
        row = {"repo": "a", "partialErrors": 0, "openPRs": 20, "openPRTotal": 25, "openIssues": 1, "openIssueTotal": 1}
        problems = gate.check(built(raws()), allow("a", "b"), {"failed": [], "perRepo": [row]}, SCHEMAS)
        self.assertIn("a: read 20 of 25 openPRs", problems)

    def test_a_count_off_by_the_paging_drift_passes(self):
        row = {"repo": "a", "partialErrors": 0, "openPRs": 20, "openPRTotal": 22, "openIssues": 1, "openIssueTotal": 1}
        self.assertEqual(gate.check(built(raws()), allow("a", "b"), {"failed": [], "perRepo": [row]}, SCHEMAS), [])

    def test_a_stray_file_beside_a_listed_repo_blocks(self):
        files = dict(built(raws()), **{"state/repos/a.evil.json": "{}", "notes.txt": "x"})
        problems = gate.check(files, allow("a", "b"), OK, SCHEMAS)
        self.assertIn("unlisted file state/repos/a.evil.json", problems)
        self.assertIn("unlisted file notes.txt", problems)

    def test_an_allowlisted_repo_missing_from_the_output_blocks(self):
        files = built({"a": raws()["a"]}, names=["a", "b"])
        self.assertIn("missing repo b", gate.check(files, allow("a", "b"), OK, SCHEMAS))

    def test_a_repo_off_the_allowlist_in_the_output_blocks(self):
        problems = gate.check(built(raws()), allow("a"), OK, SCHEMAS)
        self.assertIn("unlisted repo b", problems)
        self.assertIn("unlisted file state/repos/b.json", problems)

    def test_a_missing_detector_count_blocks(self):
        files = edit(built(raws()), "state/index.json", lambda d: d["repos"]["a"]["counts"].pop("awaitingCi"))
        self.assertTrue(any("a: no awaitingCi count" in p for p in gate.check(files, allow("a", "b"), OK, SCHEMAS)))

    def test_a_field_missing_from_an_item_breaks_the_schema(self):
        files = edit(built(raws()), "state/repos/a.json", lambda d: d["prs"][0].pop("sha"))
        self.assertTrue(any("missing sha" in p for p in gate.check(files, allow("a", "b"), OK, SCHEMAS)))

    def test_a_retyped_field_breaks_the_schema(self):
        files = edit(built(raws()), "state/repos/a.json", lambda d: d["prs"][0].update(th="0"))
        self.assertTrue(any("prs[0].th" in p for p in gate.check(files, allow("a", "b"), OK, SCHEMAS)))

    def test_a_digest_over_budget_blocks(self):
        files = dict(built(raws()), **{"STATE.md": "x" * 6001})
        self.assertTrue(any(p.startswith("STATE.md: 6001 bytes") for p in gate.check(files, allow("a", "b"), OK, SCHEMAS)))

    def test_a_listed_part_that_was_not_built_blocks(self):
        files = edit(built(raws()), "state/index.json", lambda d: d["repos"]["a"]["files"].append("state/repos/a.2.json"))
        self.assertTrue(any("a.2.json not built" in p for p in gate.check(files, allow("a", "b"), OK, SCHEMAS)))


class Drops(unittest.TestCase):
    def prev(self, count):
        return {"generation": "g1", "generatedAt": "2026-12-13T06:00:00Z",
                "repos": {"a": {"counts": {"prs": count}}}}

    def test_a_fall_with_no_closes_to_explain_it_blocks(self):
        problems = gate.check(built(raws()), allow("a", "b"), OK, SCHEMAS, self.prev(30), {"a": 2})
        self.assertTrue(any(p.startswith("a: open PRs fell 30 to 20") for p in problems))

    def test_a_fall_matched_by_closes_passes(self):
        self.assertEqual(gate.check(built(raws()), allow("a", "b"), OK, SCHEMAS, self.prev(30), {"a": 10}), [])

    def test_a_fall_of_ten_percent_or_less_passes(self):
        self.assertEqual(gate.check(built(raws()), allow("a", "b"), OK, SCHEMAS, self.prev(22), {}), [])


if __name__ == "__main__":
    unittest.main()
