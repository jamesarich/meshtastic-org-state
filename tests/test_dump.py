import datetime as dt
import unittest

import helpers  # noqa: F401  puts collector/ on the path

import dump

NOW = dt.datetime(2026, 12, 13, 12, 0, tzinfo=dt.timezone.utc)
PREV = {"fingerprint": "abc", "dumpedAt": "2026-12-13T09:00:00Z"}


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


if __name__ == "__main__":
    unittest.main()
