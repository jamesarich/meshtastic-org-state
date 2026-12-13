import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "collector"))
FIX = ROOT / "tests" / "fixtures"

import pins  # noqa: E402


class CatalogVersion(unittest.TestCase):
    def test_reads_the_version_from_the_catalog(self):
        text = (FIX / "libs.versions.toml").read_text()
        self.assertEqual(pins.toml_version(text, "meshtastic-protobufs"), "2.8.3")

    def test_the_same_key_in_another_table_is_not_the_pin(self):
        text = '[versions]\nkotlin = "2.5.0"\n[plugins]\nmeshtastic-protobufs = "9.9.9"\n'
        with self.assertRaises(pins.PinFormatError):
            pins.toml_version(text, "meshtastic-protobufs")


class MavenProtobufsVersion(unittest.TestCase):
    def test_tagged_release_has_no_commit(self):
        self.assertEqual(pins.maven_protobufs("2.8.3"), {"tag": "v2.8.3", "ahead": 0, "commit": None})

    def test_snapshot_carries_commits_past_the_tag_and_the_commit(self):
        self.assertEqual(pins.maven_protobufs("2.8.2.46-g62b09ed-SNAPSHOT"),
                         {"tag": "v2.8.2", "ahead": 46, "commit": "62b09ed"})

    def test_unknown_shape_is_an_error(self):
        with self.assertRaises(pins.PinFormatError):
            pins.maven_protobufs("latest.release")


class PlatformioArchive(unittest.TestCase):
    def test_reads_the_device_ui_commit_among_other_archives(self):
        text = (FIX / "platformio.ini").read_text()
        self.assertEqual(pins.platformio_archive_commit(text, "meshtastic/device-ui"),
                         "71ec6f544dfe6a396304401f98744977e7c5a72d")

    def test_a_file_without_the_archive_line_is_an_error(self):
        with self.assertRaises(pins.PinFormatError):
            pins.platformio_archive_commit("[env]\nlib_deps =\n", "meshtastic/device-ui")


class VersionFile(unittest.TestCase):
    def test_reads_a_version_with_or_without_a_trailing_newline(self):
        text = (FIX / "web.version").read_text()
        self.assertEqual(pins.version_file(text), "2.6.7")
        self.assertEqual(pins.version_file(text + "\n"), "2.6.7")

    def test_anything_else_is_an_error(self):
        with self.assertRaises(pins.PinFormatError):
            pins.version_file("<html>Not Found</html>")


class Submodule(unittest.TestCase):
    META = {"submodules": {"nodes": [
        {"path": "meshtestic", "subprojectCommitOid": "aaaa"},
        {"path": "protobufs", "subprojectCommitOid": "bbbb"}]}}

    def test_picks_the_submodule_by_path(self):
        self.assertEqual(pins.submodule_commit(self.META, "protobufs"), "bbbb")

    def test_a_removed_submodule_is_an_error(self):
        with self.assertRaises(pins.PinFormatError):
            pins.submodule_commit(self.META, "static/design")


class Describe(unittest.TestCase):
    def test_skips_tags_the_commit_does_not_contain(self):
        answers = {"v2.8.4": {"status": "diverged", "ahead_by": 3},
                   "v2.8.3": {"status": "ahead", "ahead_by": 43}}
        got = pins.describe("sha", ["v2.8.4", "v2.8.3", "v2.8.2"], lambda tag, sha: answers[tag])
        self.assertEqual(got, {"tag": "v2.8.3", "ahead": 43})

    def test_a_commit_exactly_on_a_tag_is_zero_ahead(self):
        got = pins.describe("sha", ["v2.8.3"], lambda tag, sha: {"status": "identical", "ahead_by": 0})
        self.assertEqual(got, {"tag": "v2.8.3", "ahead": 0})


class VendoredTree(unittest.TestCase):
    def test_names_the_ref_with_the_same_tree(self):
        refs = [("master", "7d97"), ("v2.8.3", "40e7"), ("v2.8.1", "0bcd")]
        self.assertEqual(pins.match_tree("0bcd", refs), "v2.8.1")

    def test_an_edited_copy_matches_nothing(self):
        self.assertIsNone(pins.match_tree("ffff", [("master", "7d97")]))


if __name__ == "__main__":
    unittest.main()
