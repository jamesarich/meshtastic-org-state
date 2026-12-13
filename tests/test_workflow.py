import pathlib
import re
import unittest

WORKFLOWS = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows"


class Workflow(unittest.TestCase):
    def test_every_action_is_pinned_to_a_commit(self):
        """A tag can be moved to other code; this job holds a token that can write the data branch."""
        used = [line.split("uses:")[1].split("#")[0].strip()
                for path in WORKFLOWS.glob("*.yml") for line in path.read_text().splitlines() if "uses:" in line]
        self.assertTrue(used)
        self.assertEqual([u for u in used if not re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", u)], [])


if __name__ == "__main__":
    unittest.main()
