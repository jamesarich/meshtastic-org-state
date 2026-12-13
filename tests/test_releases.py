import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "collector"))
FIX = ROOT / "tests" / "fixtures"

import releases  # noqa: E402


class FirmwareChannels(unittest.TestCase):
    def test_reads_each_channel_and_treats_an_absent_one_as_empty(self):
        got = releases.firmware_channels(json.loads((FIX / "firmware-list.json").read_text()))
        self.assertEqual(got["stable"][0], "v2.7.26.54e0d8d")
        self.assertEqual((len(got["stable"]), len(got["beta"]), len(got["alpha"])), (2, 0, 22))

    def test_an_error_page_is_not_an_empty_channel_list(self):
        with self.assertRaises(releases.ReleaseFormatError):
            releases.firmware_channels({"message": "rate limited"})


class Pypi(unittest.TestCase):
    def test_reads_the_current_version_and_its_upload_date(self):
        got = releases.pypi_latest(json.loads((FIX / "pypi.json").read_text()))
        self.assertEqual(got, {"version": "2.7.11", "date": "2026-07-17T17:37:10.352133Z"})

    def test_a_version_with_no_files_is_an_error(self):
        with self.assertRaises(releases.ReleaseFormatError):
            releases.pypi_latest({"info": {"version": "9.9.9"}, "releases": {"9.9.9": []}})


class AppStore(unittest.TestCase):
    def test_reads_the_listing_for_the_bundle(self):
        got = releases.apple_store(json.loads((FIX / "apple-lookup.json").read_text()), "gvh.MeshtasticClient")
        self.assertEqual(got, {"version": "2.7.30", "date": "2026-11-27T17:32:49Z"})

    def test_a_result_for_another_app_is_not_ours(self):
        payload = {"resultCount": 1, "results": [
            {"bundleId": "com.example.other", "version": "1.0", "currentVersionReleaseDate": "2026-01-01T00:00:00Z"}]}
        with self.assertRaises(releases.ReleaseFormatError):
            releases.apple_store(payload, "gvh.MeshtasticClient")


class PlayStore(unittest.TestCase):
    def test_reads_the_version_without_the_build_suffix(self):
        self.assertEqual(releases.play_store((FIX / "play-listing.html").read_text()), "2.8.5")

    def test_a_changed_page_is_unknown_not_a_version(self):
        self.assertIsNone(releases.play_store((FIX / "play-listing-changed.html").read_text()))


class GithubLatest(unittest.TestCase):
    NODES = [
        {"tagName": "v3.0.0", "isDraft": True, "isPrerelease": False, "publishedAt": None},
        {"tagName": "v2.9.0-rc1", "isDraft": False, "isPrerelease": True, "publishedAt": "2026-12-01T00:00:00Z"},
        {"tagName": "v2.8.5", "isDraft": False, "isPrerelease": False, "publishedAt": "2026-11-27T00:00:00Z"},
        {"tagName": "v2.8.4", "isDraft": False, "isPrerelease": False, "publishedAt": "2026-11-01T00:00:00Z"},
    ]

    def test_newest_full_release_skips_drafts_and_prereleases(self):
        self.assertEqual(releases.github_latest(self.NODES)["full"],
                         {"tag": "v2.8.5", "date": "2026-11-27T00:00:00Z"})

    def test_prerelease_is_reported_apart(self):
        self.assertEqual(releases.github_latest(self.NODES)["prerelease"]["tag"], "v2.9.0-rc1")


if __name__ == "__main__":
    unittest.main()
