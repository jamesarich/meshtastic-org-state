import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

import helpers
from helpers import MAINTAINER, NOW, merged, pull, raw

import crunch

HERE = pathlib.Path(__file__).resolve().parent
NODE = shutil.which("node")
CLIENT = {"repo": "web", "source": "GitHub release", "version": "v2.8.2", "tag": "v2.8.2", "pin": "v2.8.1",
          "missing": 87, "minFirmware": None, "minDeclared": False}
FLOW = {"readiness": {"line": "2.8", "tag": "v2.8.3.abcdef1", "channel": "alpha",
                      "protobufs": {"commit": "f" * 40, "tag": "v2.8.3", "ahead": 12},
                      "clients": [CLIENT, dict(CLIENT, repo="python", missing=None, minDeclared=True)]}}


@unittest.skipUnless(NODE, "node is not installed")
class Page(unittest.TestCase):
    """Runs the page script against files the crunch step built, so a renamed field fails here and not in a browser."""

    def render(self, flow=None):
        first = pull(number=41, reviews=[], labels={"totalCount": 1, "nodes": [{"name": "first-contribution"}]})
        raws = {"x": raw("x", prs=[first], closed=[merged(9, MAINTAINER, MAINTAINER, "2026-12-01T00:00:00Z")])}
        files = crunch.build(raws, {"edges": [], "errors": []}, {}, helpers.allow("x"), NOW, "g", flow=flow)
        out = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, out)
        for name, text in files.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(text)
        done = subprocess.run([NODE, str(HERE / "dom.js"), str(HERE.parent / "site"), str(out)],
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.stderr, "")
        return json.loads(done.stdout)

    def test_every_view_renders_from_what_the_collector_writes(self):
        page = self.render(FLOW)
        banner = page.get("banner", {"text": ""})["text"]
        self.assertNotIn("Could not load", banner)
        self.assertNotIn("different runs", banner)
        for view in ("view-overview", "view-flow", "view-queues", "view-health"):
            self.assertTrue(page[view]["text"], view)

    def test_a_first_pr_with_no_reply_is_listed_with_its_link(self):
        health = self.render(FLOW)["view-health"]
        self.assertIn("First pull requests with no maintainer reply (1)", health["text"])
        self.assertIn("https://github.com/meshtastic/x/pull/41", health["links"])

    def test_readiness_shows_the_shortfall_and_tells_unknown_from_none_declared(self):
        flow = self.render(FLOW)["view-flow"]["text"]
        self.assertIn("Production clients against firmware v2.8.3.abcdef1 (alpha)", flow)
        self.assertIn("v2.8.2 GitHub release v2.8.1 87 none declared", flow)
        self.assertIn("unknown unknown", flow)

    def test_a_run_without_readiness_says_so(self):
        self.assertIn("Production clients against the firmware line Could not be read", self.render()["view-flow"]["text"])


if __name__ == "__main__":
    unittest.main()
