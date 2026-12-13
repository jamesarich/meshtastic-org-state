import datetime as dt
import re
import unittest

import helpers
from helpers import MAINTAINER, MERGERS, NOW, OUTSIDER, comment, merged, pull, raw, review

import crunch
import flow
import reach

BOT = {"login": "renovate[bot]", "__typename": "Bot"}
SINCE = "2026-11-13T12:00:00Z"
SHA = "c" * 40


def labeled(*names, **over):
    return pull(labels={"totalCount": len(names), "nodes": [{"name": n} for n in names]}, **over)


def release(tag, at, draft=False, pre=False):
    return {"tagName": tag, "isDraft": draft, "isPrerelease": pre, "publishedAt": at}


def with_releases(*nodes):
    doc = raw("x")
    doc["meta"]["releases"]["nodes"] = list(nodes)
    return doc


def row(tag, at, shas=(), prs=(), partial=False, pre=False):
    return {"key": f"old...{tag}", "tag": tag, "at": at, "pre": pre, "shas": list(shas), "prs": list(prs),
            "partial": partial}


class Stub:
    """Swap one function on a module for the length of a test."""

    def __init__(self, case, module, name, fake):
        real = getattr(module, name)
        setattr(module, name, fake)
        case.addCleanup(setattr, module, name, real)


class FirstTimeFromTheDump(unittest.TestCase):
    def test_the_label_says_yes_even_for_an_author_with_a_later_merge(self):
        self.assertIs(reach.first_time_from_dump(labeled("first-contribution"), {"newcomer"}), True)

    def test_a_merged_pr_in_the_dump_says_no(self):
        self.assertIs(reach.first_time_from_dump(pull(), {"newcomer"}), False)

    def test_an_author_the_dump_has_never_seen_merge_is_unknown_not_new(self):
        self.assertIsNone(reach.first_time_from_dump(pull(), {"somebody-else"}))

    def test_only_merged_closed_prs_make_an_author_known(self):
        closed = dict(merged(3, OUTSIDER, MAINTAINER, "2026-12-01T00:00:00Z"), mergedAt=None)
        self.assertEqual(reach.merged_authors(raw("x", closed=[closed])), set())


class LookupPairs(unittest.TestCase):
    def test_only_authors_the_dump_cannot_place_are_asked_about(self):
        odd = {"login": 'x" OR author:y', "__typename": "User"}
        known = {"login": "regular", "__typename": "User"}
        raws = {"x": raw("x", prs=[pull(), pull(number=2, author=BOT), pull(number=3, author=odd),
                                   pull(number=4, author=known), labeled("first-contribution", number=5,
                                                                         author={"login": "tagged", "__typename": "User"}),
                                   pull(number=6, author=None)],
                         closed=[merged(9, known, MAINTAINER, "2026-12-01T00:00:00Z")])}
        self.assertEqual(reach.lookup_pairs(raws), [("x", "newcomer")])


class EarlierMerges(unittest.TestCase):
    def ask(self, pairs, prev=None, counts=()):
        asked, answers = [], iter(counts)

        def gql(token, query, variables, budget):
            names = re.findall(r"\b(a[0-9]+):search", query)
            asked.append(query)
            return {name: {"issueCount": next(answers)} for name in names}, []
        Stub(self, reach.dump, "gql", gql)
        return reach.earlier_merges("t", pairs, prev, NOW, None), asked

    def test_each_pair_is_asked_once_and_a_count_above_zero_means_merged(self):
        got, asked = self.ask([("x", "a"), ("x", "b")], counts=[0, 3])
        self.assertEqual(len(asked), 1)
        self.assertIn('"repo:meshtastic/x is:pr is:merged author:b"', asked[0])
        self.assertEqual({k: v["merged"] for k, v in got["x"].items()}, {"a": False, "b": True})

    def test_more_pairs_than_one_request_holds_are_all_answered(self):
        pairs = [("x", f"u{i}") for i in range(reach.SEARCH_BATCH + 1)]
        got, asked = self.ask(pairs, counts=[0] * len(pairs))
        self.assertEqual((len(asked), len(got["x"])), (2, len(pairs)))

    def test_a_failed_or_empty_answer_leaves_the_author_unknown_and_keeps_what_was_held(self):
        prev = {"x": {"regular": {"merged": True, "at": "2026-01-01T00:00:00Z"}}}

        def gql(token, query, variables, budget):
            if "author:u0" in query:
                raise RuntimeError("502")
            return {"a0": None, "a1": {"issueCount": 0}}, []
        Stub(self, reach.dump, "gql", gql)
        pairs = [("x", f"u{i}") for i in range(reach.SEARCH_BATCH)] + [("x", "v1"), ("x", "v2"), ("x", "regular")]
        got = reach.earlier_merges("t", sorted(pairs), prev, NOW, None)
        self.assertEqual(sorted(got["x"]), ["regular", "v2"])

    def test_has_merged_is_kept_for_good_and_never_merged_is_asked_again_after_a_day(self):
        old = (NOW - dt.timedelta(hours=reach.RECHECK_HOURS + 1)).strftime(reach.ISO)
        recent = (NOW - dt.timedelta(hours=1)).strftime(reach.ISO)
        prev = {"x": {"regular": {"merged": True, "at": old}, "stale": {"merged": False, "at": old},
                      "recent": {"merged": False, "at": recent}}}
        got, asked = self.ask([("x", "recent"), ("x", "regular"), ("x", "stale")], prev, counts=[1])
        self.assertEqual(len(asked), 1)
        self.assertNotIn("author:regular", asked[0])
        self.assertNotIn("author:recent", asked[0])
        self.assertEqual({k: v["merged"] for k, v in got["x"].items()},
                         {"recent": False, "regular": True, "stale": True})


class ReleasePairs(unittest.TestCase):
    def test_each_release_in_the_window_is_paired_with_the_one_published_before_it(self):
        doc = with_releases(release("v2.1.0", "2026-12-01T00:00:00Z"), release("v2.0.0", "2026-10-01T00:00:00Z"),
                            release("v2.0.1", "2026-11-20T00:00:00Z"))
        self.assertEqual([(before, rel["tagName"]) for before, rel in reach.release_pairs(doc, SINCE)],
                         [("v2.0.0", "v2.0.1"), ("v2.0.1", "v2.1.0")])

    def test_drafts_unpublished_and_rolling_tags_are_not_releases_to_measure_from(self):
        doc = with_releases(release("v2.1.0", "2026-12-01T00:00:00Z"), release("snapshot", "2026-11-30T00:00:00Z"),
                            release("v2.0.9", "2026-11-29T00:00:00Z", draft=True), release("v2.0.8", None),
                            release("v2.0.0", "2026-10-01T00:00:00Z"))
        self.assertEqual([(before, rel["tagName"]) for before, rel in reach.release_pairs(doc, SINCE)],
                         [("v2.0.0", "v2.1.0")])

    def test_a_hotfix_on_an_older_line_does_not_come_between_two_releases_of_a_newer_one(self):
        doc = with_releases(release("v2.8.2.aaaaaaa", "2026-11-04T00:00:00Z", pre=True),
                            release("v2.7.27.bbbbbbb", "2026-11-20T00:00:00Z"),
                            release("v2.8.3.ccccccc", "2026-11-30T00:00:00Z", pre=True),
                            release("v2.7.26.ddddddd", "2026-06-24T00:00:00Z"))
        self.assertEqual([(before, rel["tagName"]) for before, rel in reach.release_pairs(doc, SINCE)],
                         [("v2.7.26.ddddddd", "v2.7.27.bbbbbbb"), ("v2.8.2.aaaaaaa", "v2.8.3.ccccccc")])

    def test_the_first_release_of_a_line_is_measured_from_the_release_before_it(self):
        doc = with_releases(release("v2.7.26", "2026-10-01T00:00:00Z"), release("v2.8.0", "2026-12-01T00:00:00Z"))
        self.assertEqual([before for before, _ in reach.release_pairs(doc, SINCE)], ["v2.7.26"])

    def test_the_oldest_release_the_dump_holds_has_nothing_to_measure_from(self):
        doc = with_releases(release("v0.1.0", "2026-12-01T00:00:00Z"))
        self.assertEqual([before for before, _ in reach.release_pairs(doc, SINCE)], [None])


class SubjectRefs(unittest.TestCase):
    def test_the_number_a_subject_ends_in_is_the_pr_and_a_revert_is_not_a_release_of_it(self):
        got = reach.subject_refs(["Fix GPS (#12)\n\nSee (#99)", 'Revert "Fix GPS (#16)" (#13)', "Mention #14 in passing",
                                  "Backport (#15) ", "Fix LoRa (#20) (#21)"])
        self.assertEqual(got, {12, 15, 20, 21})


class ScanReleases(unittest.TestCase):
    KEY = "v2.0.0...v2.1.0@2026-12-01T00:00:00Z"

    def setUp(self):
        self.calls = []
        self.pages = {}
        Stub(self, reach.dump, "rest", self.rest)
        self.doc = with_releases(release("v2.0.0", "2026-10-01T00:00:00Z"), release("v2.1.0", "2026-12-01T00:00:00Z"))

    def rest(self, token, path):
        self.calls.append(path)
        page = int(path.rsplit("page=", 1)[1])
        commits = self.pages.get(page, [])
        return {"total_commits": self.total, "commits": [{"sha": s, "commit": {"message": m}} for s, m in commits]}

    def test_a_release_is_read_page_by_page_until_every_commit_is_in(self):
        self.total = 3
        self.pages = {1: [("a", "One (#1)"), ("b", "Two (#2)")], 2: [("c", "Three (#3)")]}
        got = reach.scan_releases("t", "x", self.doc, SINCE, None, [9])
        self.assertEqual((got[0]["shas"], got[0]["prs"], got[0]["partial"]), (["a", "b", "c"], [1, 2, 3], False))
        self.assertIn("/compare/v2.0.0...v2.1.0?", self.calls[0])
        self.assertEqual(len(self.calls), 2)

    def test_a_release_too_big_to_read_whole_is_marked_partial(self):
        self.total = 10_000
        self.pages = {n: [(f"s{n}", "x")] for n in range(1, 50)}
        got = reach.scan_releases("t", "x", self.doc, SINCE, None, [99])
        self.assertTrue(got[0]["partial"])
        self.assertEqual(len(self.calls), reach.COMPARE_PAGES)

    def test_a_release_read_on_an_earlier_run_costs_nothing(self):
        prev = [dict(row("v2.1.0", "2026-12-01T00:00:00Z", ["a"], [1]), key=self.KEY)]
        got = reach.scan_releases("t", "x", self.doc, SINCE, prev, [0])
        self.assertEqual((got[0]["shas"], self.calls), (["a"], []))

    def test_a_release_cut_again_on_the_same_tag_is_read_again(self):
        self.total, self.pages = 1, {1: [("old", "One (#1)")]}
        first = reach.scan_releases("t", "x", self.doc, SINCE, None, [9])
        self.doc["meta"]["releases"]["nodes"][1]["publishedAt"] = "2026-12-02T00:00:00Z"
        self.pages = {1: [("new", "One (#1)")]}
        got = reach.scan_releases("t", "x", self.doc, SINCE, first, [9])
        self.assertEqual((first[0]["shas"], got[0]["shas"]), (["old"], ["new"]))

    def test_each_page_read_is_counted_against_the_allowance(self):
        self.total, self.pages = 3, {1: [("a", "x"), ("b", "x")], 2: [("c", "x")]}
        allowance = [9]
        reach.scan_releases("t", "x", self.doc, SINCE, None, allowance)
        self.assertEqual(allowance, [7])

    def test_a_release_that_could_not_be_read_is_unknown_now_and_asked_again_next_run(self):
        doc = with_releases(release("v2.0.0", "2026-10-01T00:00:00Z"), release("v2.0.1", "2026-11-20T00:00:00Z"),
                            release("v2.1.0", "2026-12-01T00:00:00Z"))
        good = dict(row("v2.0.1", "2026-11-20T00:00:00Z", ["kept"], [4]), key="v2.0.0...v2.0.1@2026-11-20T00:00:00Z")
        self.total = 1
        got = reach.scan_releases("t", "x", doc, SINCE, [good], [0])
        self.assertEqual([(r["tag"], r["shas"], r["partial"], r.get("failed", False)) for r in got],
                         [("v2.0.1", ["kept"], False, False), ("v2.1.0", [], True, True)])
        self.pages = {1: [("a", "One (#1)")]}
        again = reach.scan_releases("t", "x", doc, SINCE, got, [9])
        self.assertEqual((again[1]["shas"], again[1].get("failed", False)), (["a"], False))

    def test_the_first_release_of_a_repo_is_partial_and_spends_no_call(self):
        doc = with_releases(release("v0.1.0", "2026-12-01T00:00:00Z"))
        got = reach.scan_releases("t", "x", doc, SINCE, None, [0])
        self.assertEqual((got[0]["partial"], self.calls), (True, []))

    def test_a_spent_allowance_reads_nothing_and_does_not_guess(self):
        self.total = 1
        got = reach.scan_releases("t", "x", self.doc, SINCE, None, [0])
        self.assertEqual((got[0]["partial"], self.calls), (True, []))
        merged_pr = {"number": 1, "mergedAt": "2026-11-20T00:00:00Z", "mergeCommit": {"oid": SHA}}
        self.assertEqual(crunch.release_of(merged_pr, got, lambda tag: None), "unknown")

    def test_one_repo_that_cannot_be_read_does_not_take_the_others_down(self):
        self.total, self.pages = 1, {1: [("a", "One (#1)")]}
        broken = with_releases(release("v1", "bad"))
        broken["meta"]["releases"] = None
        got = flow.released("t", {"broken": broken, "x": self.doc}, SINCE, None)
        self.assertIsNone(got["broken"])
        self.assertEqual(got["x"][0]["shas"], ["a"])


class FirstRelease(unittest.TestCase):
    AT = "2026-11-20T00:00:00Z"

    def test_the_merge_commit_in_a_release_names_it_and_the_oldest_wins(self):
        rows = [row("v2", "2026-11-25T00:00:00Z", [SHA], pre=True), row("v3", "2026-12-01T00:00:00Z", [SHA])]
        self.assertEqual(reach.first_release(7, SHA, self.AT, rows), {"tag": "v2", "by": "sha", "pre": True})

    def test_a_cherry_pick_is_matched_by_the_pr_number_on_its_subject(self):
        rows = [row("v2", "2026-11-25T00:00:00Z", ["other"], [7])]
        self.assertEqual(reach.first_release(7, SHA, self.AT, rows)["by"], "ref")

    def test_a_release_published_before_the_merge_cannot_hold_it(self):
        rows = [row("v1", "2026-11-19T00:00:00Z", [], [7])]
        self.assertIsNone(reach.first_release(7, SHA, self.AT, rows))

    def test_a_release_not_read_whole_makes_the_answer_unknown_not_a_later_tag(self):
        rows = [row("v2", "2026-11-25T00:00:00Z", partial=True), row("v3", "2026-12-01T00:00:00Z", [SHA])]
        self.assertEqual(reach.first_release(7, SHA, self.AT, rows), "unknown")

    def test_no_release_since_the_merge_holds_it(self):
        self.assertIsNone(reach.first_release(7, SHA, self.AT, [row("v2", "2026-11-25T00:00:00Z", ["other"])]))


class ClientRelease(unittest.TestCase):
    def test_a_store_version_maps_to_the_tag_with_or_without_a_v(self):
        doc = with_releases(release("v2.8.5", "2026-11-27T00:00:00Z"), release("2.7.11", "2026-07-17T00:00:00Z"),
                            release("v9.9.9", "2026-12-01T00:00:00Z", draft=True))
        self.assertEqual([reach.release_tag(v, doc) for v in ("2.8.5", "2.7.11", "9.9.9", "1.0.0")],
                         ["v2.8.5", "2.7.11", None, None])

    def test_the_production_version_comes_from_where_users_get_it(self):
        releases = {"playStore": {"version": "2.8.5"}, "pypi": {"version": "2.7.11"},
                    "github": {"web": {"full": {"tag": "v2.8.2"}, "prerelease": {"tag": "v2.9.0-rc1"}},
                               "Meshtastic-Android": {"full": {"tag": "v2.8.6"}}}}
        by_repo = {c["repo"]: reach.production_version(c, releases) for c in reach.CLIENTS}
        self.assertEqual(by_repo, {"Meshtastic-Android": "2.8.5", "Meshtastic-Apple": None, "web": "v2.8.2",
                                   "python": "2.7.11"})

    def test_the_minimum_firmware_is_read_only_when_exactly_one_line_declares_it(self):
        android, apple = (c["min"][1] for c in reach.CLIENTS[:2])
        self.assertEqual(reach.declared_minimum("A=1\nMIN_FW_VERSION=2.5.14\nABS_MIN_FW_VERSION=2.3.15\n", android), "2.5.14")
        self.assertEqual(reach.declared_minimum('\tlet minimumVersion = "2.5.14"\n\t/// below `minimumVersion`.\n', apple),
                         "2.5.14")
        with self.assertRaises(reach.pins.PinFormatError):
            reach.declared_minimum('let minimumVersion = "2.5.14"\nlet minimumVersion = "2.6.9"\n', apple)
        with self.assertRaises(reach.pins.PinFormatError):
            reach.declared_minimum("nothing here", android)

    def test_the_channel_is_the_list_the_api_puts_the_tag_in(self):
        releases = {"firmwareChannels": {"stable": ["v2.7.26"], "beta": [], "alpha": ["v2.8.3"]}}
        self.assertEqual([reach.line_channel(t, releases) for t in ("v2.8.3", "v2.7.26", "v1")],
                         ["alpha", "stable", None])


class Readiness(unittest.TestCase):
    LINE = {"branch": "2.8", "sinceTag": {"tag": "v2.8.3.abcdef1", "commits": 4}}
    RELEASES = {"playStore": {"version": "2.8.5"}, "appStore": {"version": "2.7.30"}, "pypi": {"version": "2.7.11"},
                "github": {"web": {"full": {"tag": "v2.8.2"}}}, "firmwareChannels": {"alpha": ["v2.8.3.abcdef1"]}}

    def setUp(self):
        self.rows = []
        proto = raw("protobufs")
        proto["meta"]["refs"] = {"nodes": [{"name": "v2.8.3"}]}
        self.raws = {"protobufs": proto}
        Stub(self, reach, "_submodule", lambda token, repo, path, ref: "f" * 40)
        Stub(self, reach.pins, "describe", lambda sha, tags, compare: {"tag": "v2.8.3", "ahead": 12})
        Stub(self, reach, "_client_row", self.client_row)

    def client_row(self, token, client, raws, releases, line_sha, proto_tags):
        self.rows.append(client["repo"])
        return {"repo": client["repo"], "source": client["source"], "version": reach.production_version(client, releases),
                "tag": "t", "pin": "p", "missing": None if client["repo"] == "web" else 12,
                "minFirmware": "2.5.14" if client["min"] else None, "minDeclared": client["min"] is not None}

    def test_the_line_and_every_client_are_read_on_a_first_run(self):
        got = reach.readiness("t", self.raws, self.RELEASES, self.LINE, None)
        self.assertEqual((got["line"], got["tag"], got["channel"], got["protobufs"]["commit"]),
                         ("2.8", "v2.8.3.abcdef1", "alpha", "f" * 40))
        self.assertEqual(len(self.rows), 4)

    def test_only_a_client_with_a_new_release_or_an_unknown_answer_is_read_again(self):
        first = reach.readiness("t", self.raws, self.RELEASES, self.LINE, None)
        del self.rows[:]
        later = dict(self.RELEASES, appStore={"version": "2.7.31"})
        got = reach.readiness("t", self.raws, later, self.LINE, first)
        self.assertEqual(self.rows, ["Meshtastic-Apple", "web"])
        self.assertEqual(got["clients"][1]["version"], "2.7.31")

    def test_a_new_firmware_release_on_the_line_reads_everything_again(self):
        first = reach.readiness("t", self.raws, self.RELEASES, self.LINE, None)
        del self.rows[:]
        line = dict(self.LINE, sinceTag={"tag": "v2.8.4.def", "commits": 0})
        reach.readiness("t", self.raws, self.RELEASES, line, first)
        self.assertEqual(len(self.rows), 4)

    def test_a_line_with_no_release_is_an_error_not_an_empty_table(self):
        with self.assertRaises(reach.pins.PinFormatError):
            reach.readiness("t", self.raws, self.RELEASES, dict(self.LINE, sinceTag=None), None)


class ClientRow(unittest.TestCase):
    def test_a_store_version_with_no_release_tag_leaves_the_rest_unknown(self):
        client = reach.CLIENTS[0]
        Stub(self, reach.dump, "rest", lambda token, path: self.fail(f"read {path} with no tag to read it at"))
        got = reach._client_row("t", client, {client["repo"]: raw("a", tag="v2.8.4")}, {"playStore": {"version": "2.8.5"}},
                                "f" * 40, [])
        self.assertEqual((got["version"], got["tag"], got["missing"], got["minDeclared"]), ("2.8.5", None, None, True))

    def test_a_file_that_cannot_be_read_keeps_what_was_found_and_no_more(self):
        client = reach.CLIENTS[0]

        def rest(token, path):
            if "config.properties" in path:
                import base64
                return {"content": base64.b64encode(b"MIN_FW_VERSION=2.5.14\n").decode()}
            raise OSError("boom")
        Stub(self, reach.dump, "rest", rest)
        got = reach._client_row("t", client, {client["repo"]: raw("a", tag="v2.8.5")}, {"playStore": {"version": "2.8.5"}},
                                "f" * 40, [])
        self.assertEqual((got["tag"], got["minFirmware"], got["pin"], got["missing"]), ("v2.8.5", "2.5.14", None, None))


class ClientPins(unittest.TestCase):
    """Each kind of pin is read at the client's release tag and compared the right way round."""
    LINE = "f" * 40

    def read(self, index, answers):
        import base64
        asked = []

        def rest(token, path):
            asked.append(path)
            for part, answer in answers.items():
                if part in path:
                    return {"content": base64.b64encode(answer.encode()).decode()} if isinstance(answer, str) else answer
            raise OSError(path)
        Stub(self, reach.dump, "rest", rest)
        client = reach.CLIENTS[index]
        version = {"Meshtastic-Android": "2.8.5", "Meshtastic-Apple": "2.7.30", "web": "v2.8.2", "python": "2.7.11"}
        releases = {"playStore": {"version": "2.8.5"}, "appStore": {"version": "2.7.30"}, "pypi": {"version": "2.7.11"},
                    "github": {"web": {"full": {"tag": "v2.8.2"}}}}
        tag = version[client["repo"]]
        raws = {client["repo"]: raw("c", tag=tag if tag in ("v2.8.2", "2.7.11") else f"v{tag}")}
        return reach._client_row("t", client, raws, releases, self.LINE, ["v2.8.4", "v2.8.3"] + [f"v1.{i}" for i in range(9)]), asked

    def test_a_maven_pin_is_the_catalog_version_at_the_release_tag(self):
        got, asked = self.read(0, {"config.properties?ref=v2.8.5": "MIN_FW_VERSION=2.5.14\n",
                                   "libs.versions.toml?ref=v2.8.5": '[versions]\nmeshtastic-protobufs = "2.8.3"\n',
                                   f"/protobufs/compare/v2.8.3...{self.LINE}": {"ahead_by": 12}})
        self.assertEqual((got["pin"], got["missing"], got["minFirmware"]), ("v2.8.3", 12, "2.5.14"))

    def test_a_submodule_pin_is_the_commit_at_the_release_tag(self):
        sha = "a" * 40
        got, asked = self.read(3, {"/python/contents/protobufs?ref=2.7.11": {"type": "submodule", "sha": sha},
                                   f"/protobufs/compare/{sha}...{self.LINE}": {"ahead_by": 384}})
        self.assertEqual((got["pin"], got["missing"], got["minDeclared"]), (sha, 384, False))

    def test_a_vendored_copy_is_matched_to_the_protobufs_tag_with_the_same_tree(self):
        def listing(oid):
            return [{"name": "meshtastic", "type": "dir", "sha": oid}]
        got, asked = self.read(2, {"/web/contents/packages/protobufs?ref=v2.8.2": listing("t83"),
                                   "/protobufs/contents/?ref=v2.8.4": listing("t84"),
                                   "/protobufs/contents/?ref=v2.8.3": listing("t83"),
                                   f"/protobufs/compare/v2.8.3...{self.LINE}": {"ahead_by": 87}})
        self.assertEqual((got["pin"], got["missing"]), ("v2.8.3", 87))

    def test_only_the_newest_protobufs_tags_are_tried_for_a_vendored_copy(self):
        got, asked = self.read(2, {"/web/contents/packages/protobufs?ref=v2.8.2": [
            {"name": "meshtastic", "type": "dir", "sha": "nomatch"}], "/protobufs/contents/": [
            {"name": "meshtastic", "type": "dir", "sha": "other"}]})
        self.assertEqual((got["pin"], got["missing"]), (None, None))
        self.assertEqual(sum("/protobufs/contents/" in path for path in asked), reach.TREE_REFS)

    def test_an_unreadable_minimum_does_not_stop_the_pin_from_being_read(self):
        got, asked = self.read(0, {"config.properties": "MIN_FW_VERSION=2.5.14\nMIN_FW_VERSION=2.6.0\n",
                                   "libs.versions.toml": '[versions]\nmeshtastic-protobufs = "2.8.3"\n',
                                   "/protobufs/compare/": {"ahead_by": 0}})
        self.assertEqual((got["minFirmware"], got["pin"], got["missing"]), (None, "v2.8.3", 0))


class CarriedBetweenRuns(unittest.TestCase):
    def test_a_run_right_after_another_asks_github_for_none_of_the_reach_answers(self):
        import json
        import pathlib
        import tempfile
        calls = []
        folder = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, folder)
        doc = with_releases(release("v2.0.0", "2026-10-01T00:00:00Z"), release("v2.1.0", "2026-12-01T00:00:00Z"))
        doc["openPullRequests"] = [pull(reviews=[])]
        (folder / "x.json").write_text(json.dumps(doc))
        (folder / "_releases.json").write_text("{}")
        line = {"branch": "2.8", "sinceTag": {"tag": "v2.8.3.abcdef1", "commits": 1}}
        client = {"version": None, "missing": 0, "minFirmware": None, "minDeclared": False}
        prev = {"firstTime": {"x": {"newcomer": {"merged": True, "at": "2026-01-01T00:00:00Z"}}},
                "released": {"x": [dict(row("v2.1.0", "2026-12-01T00:00:00Z", ["a"], [1]),
                                        key="v2.0.0...v2.1.0@2026-12-01T00:00:00Z")]},
                "readiness": {"tag": "v2.8.3.abcdef1", "protobufs": {"commit": "f" * 40, "tag": None, "ahead": None},
                              "clients": [dict(client, repo=c["repo"]) for c in reach.CLIENTS]}}

        def refuse(*args, **kwargs):
            calls.append(args[1:2])
            raise OSError("no network in this test")
        for module, name in ((flow.dump, "rest"), (flow.dump, "gql"), (flow.urllib.request, "urlopen")):
            Stub(self, module, name, refuse)
        Stub(self, flow, "firmware_line", lambda token, raw: line)
        for name in ("protobuf_numbers", "wire_changes", "ci_queue"):
            Stub(self, flow, name, lambda *a, **k: {})
        (folder / "firmware.json").write_text(json.dumps(doc))
        proto = dict(doc)
        proto["meta"] = dict(doc["meta"], refs={"nodes": []})
        (folder / "protobufs.json").write_text(json.dumps(proto))
        prev["released"].update(firmware=prev["released"]["x"], protobufs=prev["released"]["x"])
        prev["firstTime"].update(firmware=prev["firstTime"]["x"], protobufs=prev["firstTime"]["x"])
        got = flow.collect(folder, "t", helpers.allow("x", "firmware", "protobufs"), SINCE, prev, NOW)
        self.assertEqual([e["source"] for e in got["errors"]], ["alignment"])
        self.assertEqual(calls, [()])  # the alignment fetch, which this test refuses
        self.assertEqual(got["released"]["x"][0]["shas"], ["a"])
        self.assertTrue(got["firstTime"]["x"]["newcomer"]["merged"])
        self.assertEqual(got["readiness"]["clients"][0]["missing"], 0)


def item(pr, looked=None, authors=()):
    return crunch.pr_item(pr, MERGERS, "meshtastic/x", (), NOW, set(authors), looked)


class FirstTimeOnAPr(unittest.TestCase):
    def test_a_first_pr_nobody_with_merge_rights_has_answered_is_waiting(self):
        got = item(labeled("first-contribution", reviews=[], comments=[comment("2026-12-03T00:00:00Z")]))
        self.assertEqual(got["ft"], "waiting")

    def test_a_maintainer_comment_or_review_answers_it(self):
        said = item(labeled("first-contribution", reviews=[], comments=[comment("2026-12-03T00:00:00Z", MAINTAINER)]))
        reviewed = item(labeled("first-contribution", reviews=[review("COMMENTED")]))
        self.assertEqual((said["ft"], reviewed["ft"]), ("answered", "answered"))

    def test_a_cut_short_thread_with_no_maintainer_in_view_is_unknown(self):
        pr = labeled("first-contribution", reviews=[])
        pr["comments"] = {"totalCount": 9, "nodes": [comment("2026-12-03T00:00:00Z")]}
        self.assertIsNone(item(pr)["ft"])

    def test_the_lookup_settles_an_author_the_dump_could_not_place(self):
        new = item(pull(reviews=[]), {"newcomer": {"merged": False, "at": "x"}})
        old = item(pull(reviews=[]), {"newcomer": {"merged": True, "at": "x"}})
        self.assertEqual((new["ft"], old["ft"], item(pull(reviews=[]))["ft"]), ("waiting", "no", None))

    def test_a_pr_from_a_deleted_account_is_unknown_and_counted_as_such(self):
        self.assertIsNone(item(pull(author=None, reviews=[]))["ft"])

    def test_a_maintainer_or_a_bot_is_never_a_first_timer(self):
        self.assertEqual(item(labeled("first-contribution", author=MAINTAINER))["ft"], "no")
        self.assertEqual(item(labeled("first-contribution", author=BOT))["ft"], "no")

    def test_health_counts_waiting_first_prs_that_are_not_drafts(self):
        prs = [labeled("first-contribution", reviews=[]), labeled("first-contribution", number=2, reviews=[], isDraft=True),
               pull(number=3, reviews=[])]
        index = helpers.built({"x": raw("x", prs=prs, closed=[merged(9, MAINTAINER, MAINTAINER, "2026-12-01T00:00:00Z")])})
        import json
        health = json.loads(index["state/health.json"])
        self.assertEqual((health["totals"]["firstTimeWaiting"], health["totals"]["firstTimeUnknown"]), (1, 1))
        self.assertEqual([(r["repo"], r["n"]) for r in health["firstTime"]], [("x", 1)])


class ReleaseOfAMergedPr(unittest.TestCase):
    PR = {"number": 7, "mergedAt": "2026-11-20T00:00:00Z", "mergeCommit": {"oid": SHA}}

    def test_an_unread_scan_is_unknown_and_an_empty_one_is_not_released(self):
        self.assertEqual(crunch.release_of(self.PR, None, lambda tag: None), "unknown")
        self.assertIsNone(crunch.release_of(self.PR, [], lambda tag: None))

    def test_the_channel_is_the_firmware_list_when_there_is_one_and_the_github_flag_otherwise(self):
        rows = [row("v2.0.0", "2026-11-25T00:00:00Z", [SHA], pre=True)]
        self.assertEqual(crunch.release_of(self.PR, rows, lambda tag: "alpha"), {"tag": "v2.0.0", "by": "sha", "ch": "alpha"})
        self.assertEqual(crunch.release_of(self.PR, rows, lambda tag: None)["ch"], "prerelease")
        rows[0]["pre"] = False
        self.assertEqual(crunch.release_of(self.PR, rows, lambda tag: None)["ch"], "release")

    def test_merged_prs_carry_their_release_and_the_repo_its_merge_targets(self):
        import json
        closed = [merged(7, OUTSIDER, MAINTAINER, "2026-11-20T00:00:00Z"),
                  dict(merged(8, OUTSIDER, MAINTAINER, "2026-12-05T00:00:00Z"), baseRefName="2.8",
                       mergeCommit={"oid": "d" * 40})]
        flow_doc = {"released": {"x": [row("v2.0.0", "2026-11-25T00:00:00Z", [SHA])]}}
        files = crunch.build({"x": raw("x", closed=closed)}, {"edges": [], "errors": []}, {}, helpers.allow("x"), NOW,
                             "g", flow=flow_doc)
        doc = json.loads(files["state/repos/x.json"])
        self.assertEqual({m["n"]: m["rel"] and m["rel"]["tag"] for m in doc["merged"]}, {7: "v2.0.0", 8: None})
        self.assertEqual(doc["mergeTargets"], [{"base": "2.8", "n": 1}, {"base": "main", "n": 1}])

    def test_a_release_whose_tag_is_not_shaped_like_a_version_is_unknown_not_a_tag_called_unknown(self):
        rows = [row("v2.8.6-internal.3", "2026-11-25T00:00:00Z", [SHA])]
        self.assertEqual(crunch.release_of(self.PR, rows, lambda tag: None), "unknown")

    def test_a_firmware_release_takes_its_channel_from_the_firmware_list(self):
        import json
        tag = "v2.8.3.65961e2"
        flow_doc = {"released": {"firmware": [row(tag, "2026-11-25T00:00:00Z", [SHA], pre=True)]}}
        files = crunch.build({"firmware": raw("firmware", closed=[merged(7, OUTSIDER, MAINTAINER, "2026-11-20T00:00:00Z")])},
                             {"edges": [], "errors": []}, {"firmwareChannels": {"alpha": [tag]}},
                             helpers.allow("firmware"), NOW, "g", flow=flow_doc)
        self.assertEqual(json.loads(files["state/repos/firmware.json"])["merged"][0]["rel"]["ch"], "alpha")

    def test_merge_targets_list_the_most_used_branches_and_stop(self):
        rows = [{"base": "main"}] * 3 + [{"base": f"side-{i}"} for i in range(9)] + [{"base": "2.8"}] * 2
        got = crunch.merge_targets(rows)
        self.assertEqual(got[:2], [{"base": "main", "n": 3}, {"base": "2.8", "n": 2}])
        self.assertEqual(len(got), crunch.MERGE_TARGETS)


class ReadinessDoc(unittest.TestCase):
    def test_a_client_holds_the_line_only_when_nothing_is_missing_and_unknown_stays_unknown(self):
        client = {"repo": "web", "source": "GitHub release", "version": "v2.8.2", "tag": "v2.8.2", "pin": "v2.8.1",
                  "minFirmware": None, "minDeclared": False}
        flow_doc = {"readiness": {"line": "2.8", "tag": "v2.8.3.abcdef1", "channel": "alpha",
                                  "protobufs": {"commit": "f" * 40, "tag": "v2.8.3", "ahead": 12},
                                  "clients": [dict(client, missing=m) for m in (0, 87, None)]}}
        got = crunch.readiness(flow_doc)
        self.assertEqual([c["holds"] for c in got["clients"]], [True, False, None])
        self.assertIsNone(crunch.readiness({}))

    def test_the_digest_says_unknown_for_a_client_that_could_not_be_read(self):
        client = {"repo": "web", "source": "GitHub release", "version": "v2.8.2", "tag": "v2.8.2", "pin": "v2.8.1",
                  "minFirmware": None, "minDeclared": False}
        flow_doc = {"readiness": {"line": "2.8", "tag": "v2.8.3.abcdef1", "channel": "alpha",
                                  "protobufs": {"commit": "f" * 40, "tag": "v2.8.3", "ahead": 12},
                                  "clients": [dict(client, missing=None), dict(client, repo="python", missing=0)]}}
        files = crunch.build({"x": raw("x")}, {"edges": [], "errors": []}, {}, helpers.allow("x"), NOW, "g",
                             flow=flow_doc)
        self.assertIn("lacks: web unknown, python 0", files["STATE.md"])

    def test_text_read_from_a_client_file_is_published_only_when_it_looks_like_a_version(self):
        client = {"repo": "web", "source": "GitHub release", "version": "v2.8.2", "tag": "v2.8.2", "pin": "v2.8.1",
                  "missing": 0, "minFirmware": "2.5 <script>", "minDeclared": True}
        flow_doc = {"readiness": {"line": "2.8", "tag": "v2.8.3.abcdef1", "channel": "alpha",
                                  "protobufs": {"commit": "f" * 40, "tag": None, "ahead": None}, "clients": [client]}}
        self.assertIsNone(crunch.readiness(flow_doc)["clients"][0]["minFirmware"])


class SkippedScopes(unittest.TestCase):
    def test_scopes_too_deep_to_publish_are_counted_not_dropped_in_silence(self):
        deep = "A.B.C.D.E.F"
        data = {"nextFree": {"A": 3, deep: 2}, "claims": {}, "collisions": [], "newScopes": {}, "unread": []}
        got = crunch.protobufs_doc({"protobufs": data})
        self.assertEqual((sorted(got["nextFree"]), got["skippedScopes"]), (["A"], 1))


class BehindItsBase(unittest.TestCase):
    def test_a_pr_behind_its_base_with_no_review_still_waits_on_a_reviewer(self):
        """Characterization: being behind does not stop a review, so it does not move the PR to its author."""
        self.assertEqual(item(pull(reviews=[], mergeStateStatus="BEHIND"))["mv"], "reviewer")


if __name__ == "__main__":
    unittest.main()
