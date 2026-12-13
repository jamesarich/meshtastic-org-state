import pathlib
import tempfile
import unittest
import zipfile

import helpers  # noqa: F401  puts collector/ on the path

import package_skill

SOURCE = helpers.ROOT / "skills" / package_skill.NAME


class Package(unittest.TestCase):
    def build(self):
        out = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, out)
        return out, package_skill.package(SOURCE, out)

    def test_the_skill_ships_whole_and_its_test_cases_stay_behind(self):
        out, listed = self.build()
        self.assertEqual(listed, ["SKILL.md", "references/fields.md", "scripts/orgstate.py"])
        shipped = sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
        self.assertEqual(shipped, ["skill/meshtastic-org-state.skill"] + [f"skill/meshtastic-org-state/{f}" for f in listed])

    def test_the_archive_holds_the_same_files_under_the_skill_name(self):
        out, listed = self.build()
        with zipfile.ZipFile(out / "skill" / "meshtastic-org-state.skill") as archive:
            self.assertEqual(archive.namelist(), [f"meshtastic-org-state/{f}" for f in listed])
            self.assertEqual(archive.read("meshtastic-org-state/SKILL.md"), (SOURCE / "SKILL.md").read_bytes())

    def test_the_same_files_give_the_same_archive_bytes(self):
        first, second = self.build()[0], self.build()[0]
        name = "skill/meshtastic-org-state.skill"
        self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())
        with zipfile.ZipFile(first / name) as archive:  # a wall-clock stamp would differ on the next run
            self.assertEqual({i.date_time for i in archive.infolist()}, {(2020, 1, 1, 0, 0, 0)})

    def test_a_file_removed_from_the_skill_leaves_the_published_copy(self):
        out, _ = self.build()
        stale = out / "skill" / package_skill.NAME / "old.md"
        stale.write_text("gone")
        package_skill.package(SOURCE, out)
        self.assertFalse(stale.exists())


if __name__ == "__main__":
    unittest.main()
