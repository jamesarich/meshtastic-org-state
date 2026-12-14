#!/usr/bin/env python3
"""Fetch the snapshot one data-branch commit published and restamp it as fresh, so eval answers can be exact.

Usage: freeze.py <dir>; then run the skill with ORG_STATE_BASE=file://<dir>. The commit is PINNED below, and
the expected answers in each case's graders are the ones that commit gives.
"""
import datetime as dt
import io
import json
import pathlib
import sys
import tarfile
import urllib.request

REPO = "jamesarich/meshtastic-org-state"
PINNED = "d6c9d27d96a2"


def freeze(target, commit=PINNED, now=None):
    with urllib.request.urlopen(f"https://github.com/{REPO}/archive/{commit}.tar.gz", timeout=60) as resp:
        archive = tarfile.open(fileobj=io.BytesIO(resp.read()), mode="r:gz")
    target = pathlib.Path(target)
    for member in archive.getmembers():
        parts = pathlib.PurePosixPath(member.name).parts[1:]
        if member.isfile() and parts and ".." not in parts:
            path = target.joinpath(*parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(archive.extractfile(member).read())
    restamp(target / "state" / "index.json", now or dt.datetime.now(dt.timezone.utc))
    return target


def restamp(index_path, now):
    """Only the index's age is checked by the reader; every other value stays as published."""
    index = json.loads(index_path.read_text())
    index["generatedAt"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    index_path.write_text(json.dumps(index))


if __name__ == "__main__":
    print(f"ORG_STATE_BASE=file://{freeze(sys.argv[1]).resolve()}")
