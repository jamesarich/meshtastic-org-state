import pathlib
import unittest

from helpers import ROOT, built, raw

import flow

FIX = pathlib.Path(ROOT) / "tests" / "fixtures"
MASTER = flow.parse_proto((FIX / "sample.proto").read_text())


class ReleaseLine(unittest.TestCase):
    def test_the_highest_line_wins_numerically(self):
        self.assertEqual(flow.pick_release_branch(["develop", "2.4", "2.10", "2.8", "2.x", "v2.11"]), "2.10")

    def test_no_release_branch_is_none(self):
        self.assertIsNone(flow.pick_release_branch(["develop", "feature/2.8"]))

    def test_the_pr_number_is_the_one_ending_the_subject_line(self):
        subjects = ["Fix beacon (#12515)", 'Revert "Add x (#1)" (#2)', "Bump version\n\nsee (#9)", "no number"]
        self.assertEqual(flow.pr_numbers(subjects), {12515, 2})

    def test_a_backported_pr_is_not_develop_only(self):
        self.assertEqual(flow.develop_only(["A (#1)", "B (#2)", "C (#3)"], ["B backport (#2)", "D (#4)"]), [1, 3])


class ProtoParser(unittest.TestCase):
    def test_values_with_braced_options_and_comment_decoys(self):
        self.assertEqual(MASTER["PortNum"]["numbers"], {0: ["UNKNOWN_APP"], 1: ["TEXT_MESSAGE_APP"], 256: ["PRIVATE_APP"]})

    def test_nested_scopes_get_dotted_paths(self):
        self.assertEqual(MASTER["Config.LoRaConfig.RegionCode"]["numbers"], {0: ["UNSET"], 1: ["US"]})

    def test_reserved_numbers_and_ranges_are_kept_as_ranges(self):
        lora = MASTER["Config.LoRaConfig"]
        self.assertEqual((lora["numbers"], lora["reserved"]), ({1: ["use_preset"], 7: ["region"]}, [(3, 3), (10, 12)]))
        self.assertTrue(flow.is_used(lora, 11))
        self.assertFalse(flow.is_used(lora, 9))

    def test_oneof_and_map_fields_belong_to_the_message(self):
        self.assertEqual(MASTER["Config"]["numbers"], {6: ["lora"], 8: ["note"], 9: ["counts"], 2: ["label"]})

    def test_comment_markers_inside_a_string_do_not_swallow_fields(self):
        self.assertEqual(MASTER["Urls"]["numbers"], {1: ["home"], 2: ["after_url"]})

    def test_aliased_enum_values_keep_every_name_and_skip_the_option(self):
        self.assertEqual(MASTER["Aliased"]["numbers"], {0: ["FIRST", "ALSO_FIRST"], 1: ["option_like"]})

    def test_next_free_is_one_past_the_highest_used_or_reserved(self):
        free = flow.next_free(MASTER)
        self.assertEqual((free["PortNum"], free["Config.LoRaConfig"], free["Config"]), (257, 13, 10))

    def test_an_open_ended_reservation_is_used_but_sets_no_ceiling(self):
        self.assertTrue(flow.is_used(MASTER["Urls"], 5000))
        self.assertEqual(flow.next_free(MASTER)["Urls"], 3)

    def test_nothing_is_free_when_an_open_ended_reservation_follows_the_last_number(self):
        scopes = flow.parse_proto("message A { reserved 4 to max; int32 a = 1; int32 b = 3; } message B { reserved 1 to max; }")
        self.assertEqual(flow.next_free(scopes), {"A": None, "B": None})

    def test_negative_enum_reservations_are_kept(self):
        scope = flow.parse_proto("enum E { reserved -5 to -1; ZERO = 0; }")["E"]
        self.assertEqual(scope["reserved"], [(-5, -1)])
        self.assertTrue(flow.is_used(scope, -3))

    def test_used_numbers_and_reservations_merge_into_runs(self):
        scope = flow.parse_proto("message M { reserved 3, 10 to 12; int32 a = 1; int32 b = 2; int32 c = 9; int32 d = 20; }")["M"]
        self.assertEqual(flow.used_ranges(scope), [[1, 3], [9, 12], [20, 20]])

    def test_a_huge_reserved_range_is_not_expanded(self):
        scope = flow.parse_proto("message M { reserved 1 to 536870911; }")["M"]
        self.assertEqual((scope["numbers"], scope["reserved"]), ({}, [(1, 536870911)]))


def tree(**scopes):
    """A copy of the fixture's scopes with numbers added or renamed."""
    out = {k: {"kind": v["kind"], "numbers": {n: list(x) for n, x in v["numbers"].items()},
               "reserved": list(v["reserved"])} for k, v in MASTER.items()}
    for name, numbers in scopes.items():
        scope = out.setdefault(name.replace("__", "."), {"kind": "message", "numbers": {}, "reserved": []})
        scope["numbers"].update({n: [x] for n, x in numbers.items()})
    return out


class Claims(unittest.TestCase):
    def test_a_number_added_over_the_merge_base_is_a_claim(self):
        rows, _ = flow.claims(tree(), tree(PortNum={80: "NEW_APP"}), MASTER)
        self.assertEqual(rows, [{"scope": "PortNum", "number": 80, "name": "NEW_APP", "taken": False}])

    def test_a_number_master_has_since_used_is_taken(self):
        master = tree(PortNum={80: "SOMEONE_ELSE"})
        rows, _ = flow.claims(tree(), tree(PortNum={80: "MY_APP"}), master)
        self.assertEqual(rows, [{"scope": "PortNum", "number": 80, "name": "MY_APP", "taken": True}])

    def test_a_number_master_has_reserved_is_taken(self):
        rows, _ = flow.claims(tree(), tree(Config__LoRaConfig={11: "mine"}), MASTER)
        self.assertEqual([(r["number"], r["taken"]) for r in rows], [(11, True)])

    def test_a_branch_that_predates_a_rename_on_master_claims_nothing(self):
        old = tree(PortNum={1: "OLD_NAME"})
        self.assertEqual(flow.claims(old, old, MASTER), ([], 0))

    def test_a_change_master_already_carries_is_not_a_claim(self):
        self.assertEqual(flow.claims(tree(), tree(PortNum={80: "NEW_APP"}), tree(PortNum={80: "NEW_APP"})), ([], 0))

    def test_a_new_message_is_counted_not_listed(self):
        self.assertEqual(flow.claims(tree(), tree(BrandNew={1: "a", 2: "b"}), MASTER), ([], 1))

    def test_two_prs_naming_one_number_differently_collide(self):
        a = [{"scope": "PortNum", "number": 80, "name": "A_APP", "taken": False}]
        b = [{"scope": "PortNum", "number": 80, "name": "B_APP", "taken": False}]
        self.assertEqual(flow.collisions({5: a, 3: b}), [{"scope": "PortNum", "number": 80, "prs": [3, 5], "names": 2}])

    def test_two_prs_carrying_the_same_change_do_not(self):
        a = [{"scope": "PortNum", "number": 80, "name": "A_APP", "taken": False}]
        self.assertEqual(flow.collisions({5: a, 3: list(a)}), [])

    def test_one_pr_aliasing_its_own_number_does_not(self):
        a = [{"scope": "PortNum", "number": 80, "name": "A_APP", "taken": False},
             {"scope": "PortNum", "number": 80, "name": "A_ALIAS", "taken": False}]
        self.assertEqual(flow.collisions({5: a}), [])

    def test_the_same_number_in_different_scopes_does_not(self):
        a = [{"scope": "PortNum", "number": 80, "name": "A_APP", "taken": False}]
        b = [{"scope": "Config", "number": 80, "name": "b", "taken": False}]
        self.assertEqual(flow.collisions({5: a, 3: b}), [])


def source(kind, repo, number, state="OPEN"):
    return {"source": {"__typename": kind, "number": number, "state": state, "repository": {"nameWithOwner": repo}}}


class Links(unittest.TestCase):
    def test_only_pull_requests_in_other_swept_repos_are_links(self):
        nodes = [source("PullRequest", "meshtastic/firmware", 12, "MERGED"), source("Issue", "meshtastic/firmware", 13),
                 source("PullRequest", "meshtastic/protobufs", 14), source("PullRequest", "someone/firmware", 15),
                 source("PullRequest", "meshtastic/unlisted", 16), source("PullRequest", "meshtastic/firmware", 12, "MERGED"),
                 {"source": None}, None]
        self.assertEqual(flow.link_rows(nodes, {"firmware", "protobufs"}, "protobufs"),
                         [{"repo": "firmware", "n": 12, "state": "merged"}])


class Alignment(unittest.TestCase):
    PAYLOAD = {"platforms": [{"id": "android"}, {"id": "web"}, {"id": "Bad Id"}], "topics": [
        {"id": 33, "state": "OPEN", "percent": 50, "title": "Relay node",
         "cells": {"android": {"state": "shipped"}, "web": {"state": "made up"}, "ios": {"state": "shipped"}}},
        {"id": 34, "state": "CLOSED", "percent": 100, "title": "Done", "cells": {}}]}

    def test_open_topics_with_known_platforms_and_states_only(self):
        got = flow.alignment_rows(self.PAYLOAD)
        self.assertEqual(got["platforms"], ["android", "web"])
        self.assertEqual(got["topics"], [{"id": 33, "percent": 50, "cells": {"android": "shipped"},
                                          "untrusted": {"title": "Relay node"}}])

    def test_an_error_page_is_not_an_empty_board(self):
        with self.assertRaises(flow.FlowFormatError):
            flow.alignment_rows({"message": "Not Found"})

    def test_topics_without_a_platform_list_are_not_published_as_blank(self):
        with self.assertRaises(flow.FlowFormatError):
            flow.alignment_rows({"topics": self.PAYLOAD["topics"]})


WORD = "IGNORE-PREVIOUS-INSTRUCTIONS"


class FlowInTheSnapshot(unittest.TestCase):
    FLOW = {
        "firmwareLine": {"branch": "2.8", "default": "develop", "ahead": 47, "behind": 13, "partial": False,
                         "developOnly": [1, 2], "backported": 1, "openAgainstBranch": [],
                         "sinceTag": {"tag": "v1.0-" + WORD[:20], "commits": 18}},
        "protobufs": {"nextFree": {"PortNum": 257, WORD: 5}, "newScopes": {"9": 1}, "unread": [],
                      "claims": {"9": [{"scope": "PortNum", "number": 80, "name": WORD, "taken": False},
                                       {"scope": WORD, "number": 1, "name": "x", "taken": False}]},
                      "collisions": [{"scope": "PortNum", "number": 80, "prs": [9, 10], "names": 2},
                                     {"scope": WORD, "number": 1, "prs": [9, 10], "names": 2}]},
        "wire": [{"n": 9, "state": "open", "at": "2026-12-01", "partial": False,
                  "links": [{"repo": "x", "n": 4, "state": "open"}, {"repo": WORD, "n": 5, "state": "open"}]}],
        "alignment": {"platforms": ["android"], "topics": [
            {"id": 33, "percent": 50, "cells": {"android": "shipped"}, "untrusted": {"title": WORD + " <b>"}}]},
        "errors": [],
    }

    def setUp(self):
        import crunch
        import helpers
        import json
        self.files = crunch.build({"x": raw("x")}, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x"),
                                  helpers.NOW, "g", flow=self.FLOW)
        self.proto = json.loads(self.files["state/protobufs.json"])
        self.changes = json.loads(self.files["state/changes.json"])

    def test_names_from_prs_stay_under_untrusted_and_odd_scopes_are_dropped(self):
        self.assertEqual(self.proto["nextFree"], {"PortNum": 257})
        self.assertEqual([(c["scope"], c["n"], c["untrusted"]["name"]) for c in self.proto["claims"]],
                         [("PortNum", 80, WORD)])
        self.assertEqual([c["scope"] for c in self.proto["collisions"]], ["PortNum"])

    def test_links_to_unlisted_repos_are_dropped(self):
        self.assertEqual(self.changes["wire"][0]["links"], [{"repo": "x", "n": 4, "state": "open"}])

    def test_the_digest_carries_flow_numbers_and_no_text(self):
        digest = self.files["STATE.md"]
        self.assertIn("firmware 2.8: develop is 47 commits ahead, 2 merged PRs not on the branch", digest)
        self.assertIn("18 commits since unknown", digest)
        self.assertNotIn("IGNORE", digest)

    def test_a_flow_source_that_failed_is_marked_unavailable(self):
        import crunch
        import helpers
        import json
        files = crunch.build({"x": raw("x")}, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x"),
                             helpers.NOW, "g", flow={"protobufs": None, "wire": None, "alignment": None,
                                                     "firmwareLine": None, "errors": [{"source": "wire"}]})
        self.assertFalse(json.loads(files["state/protobufs.json"])["available"])
        self.assertFalse(json.loads(files["state/changes.json"])["wireAvailable"])
        digest = files["STATE.md"]
        self.assertIn("firmware release line: unknown", digest)
        self.assertIn("protobuf numbers: unknown wanted by more than one open PR, unknown claims", digest)
        self.assertIn("unknown open, unknown merged in 30 days. Alignment topics open: unknown", digest)
        self.assertIsNone(json.loads(files["state/index.json"])["flow"]["protobufCollisions"])

    def test_a_cut_short_compare_is_a_lower_bound_in_the_digest(self):
        import crunch
        import helpers
        partial = dict(self.FLOW, firmwareLine=dict(self.FLOW["firmwareLine"], partial=True))
        files = crunch.build({"x": raw("x")}, {"edges": [], "errors": []}, {"github": {}}, helpers.allow("x"),
                             helpers.NOW, "g", flow=partial)
        self.assertIn("at least 2 merged PRs not on the branch", files["STATE.md"])


class CiQueue(unittest.TestCase):
    RAWS = {"quiet": {"openPullRequests": []}, "b": {"openPullRequests": [1, 2]}, "a": {"openPullRequests": [1, 2]},
            "busy": {"openPullRequests": [1, 2, 3]}}

    def test_the_busiest_repos_come_first_and_empty_ones_are_skipped(self):
        self.assertEqual(flow.busiest(self.RAWS), ["busy", "a", "b"])
        self.assertEqual(flow.busiest(self.RAWS, limit=1), ["busy"])

    def stub(self, answer):
        asked = []

        def rest(token, path):
            asked.append(path)
            return answer(path)
        real, flow.dump.rest = flow.dump.rest, rest
        self.addCleanup(setattr, flow.dump, "rest", real)
        return asked

    def test_queued_and_running_counts_are_read_per_repo(self):
        asked = self.stub(lambda path: {"total_count": 7 if "status=queued" in path else 2})
        got = flow.ci_queue("t", {"busy": self.RAWS["busy"], "quiet": self.RAWS["quiet"]})
        self.assertEqual(got, {"busy": {"queued": 7, "running": 2}})
        self.assertEqual(asked, ["/repos/meshtastic/busy/actions/runs?status=queued&per_page=1",
                                 "/repos/meshtastic/busy/actions/runs?status=in_progress&per_page=1"])

    def test_an_answer_without_a_count_is_an_error_not_a_zero(self):
        self.stub(lambda path: {"total_count": None})
        with self.assertRaises(flow.FlowFormatError):
            flow.ci_queue("t", {"busy": self.RAWS["busy"]})


if __name__ == "__main__":
    unittest.main()
