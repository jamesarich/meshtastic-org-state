#!/usr/bin/env python3
"""Read what each repo has released and what users are offered. Standard library only."""
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

FIRMWARE_LIST = "https://api.meshtastic.org/github/firmware/list"
PYPI = "https://pypi.org/pypi/meshtastic/json"
APPLE_LOOKUP = "https://itunes.apple.com/lookup?bundleId=gvh.MeshtasticClient"
PLAY_LISTING = "https://play.google.com/store/apps/details?id=com.geeksville.mesh&hl=en"
GITHUB_RELEASE_REPOS = ("firmware", "protobufs", "Meshtastic-Android", "Meshtastic-Apple", "web", "python")


class ReleaseFormatError(Exception):
    """A release source answered, but not in the shape the reader expects."""


def firmware_channels(payload):
    """Release ids per channel from the api firmware list. A channel it omits is empty."""
    releases = payload.get("releases") if isinstance(payload, dict) else None
    if not isinstance(releases, dict) or "stable" not in releases or "alpha" not in releases:
        raise ReleaseFormatError("firmware list has no releases.stable and releases.alpha")
    return {ch: [r["id"] for r in releases.get(ch, [])] for ch in ("stable", "beta", "alpha")}


def pypi_latest(payload):
    try:
        version = payload["info"]["version"]
        return {"version": version, "date": payload["releases"][version][0]["upload_time_iso_8601"]}
    except (KeyError, IndexError, TypeError) as err:
        raise ReleaseFormatError(f"pypi payload: {err!r}") from err


def apple_store(payload, bundle_id):
    for result in payload.get("results", []) if isinstance(payload, dict) else []:
        if result.get("bundleId") == bundle_id:
            return {"version": result["version"], "date": result["currentVersionReleaseDate"]}
    raise ReleaseFormatError(f"no {bundle_id} in the lookup result")


def play_store(html):
    """The version on the Play listing, or None: the page is not an API and may change."""
    match = re.search(r'\[\[\["(\d+\.\d+\.\d+)[^"]*"\]\]', html)
    return match.group(1) if match else None


def github_latest(nodes):
    """Newest published full release and newest prerelease; drafts never count."""
    out = {"full": None, "prerelease": None}
    for node in nodes:
        if node["isDraft"]:
            continue
        key = "prerelease" if node["isPrerelease"] else "full"
        if out[key] is None:
            out[key] = {"tag": node["tagName"], "date": node["publishedAt"]}
    return out


def _fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; org-state-collector)"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def collect(raw):
    out, errors = {"github": {}}, []

    def read(name, build):
        try:
            out[name] = build()
        except (ReleaseFormatError, urllib.error.URLError, json.JSONDecodeError, TimeoutError) as err:
            errors.append({"source": name, "error": str(err)[:200]})

    for repo in GITHUB_RELEASE_REPOS:
        meta = json.loads((raw / f"{repo}.json").read_text())["meta"]
        out["github"][repo] = github_latest(meta["releases"]["nodes"])
    read("firmwareChannels", lambda: firmware_channels(json.loads(_fetch(FIRMWARE_LIST))))
    read("pypi", lambda: pypi_latest(json.loads(_fetch(PYPI))))
    read("appStore", lambda: apple_store(json.loads(_fetch(APPLE_LOOKUP)), "gvh.MeshtasticClient"))

    def play():
        version = play_store(_fetch(PLAY_LISTING))
        return {"version": version, "status": "ok" if version else "unknown"}
    read("playStore", play)
    return {**out, "errors": errors}


def main():
    raw = pathlib.Path(os.environ.get("RAW_DIR", "raw"))
    result = collect(raw)
    (raw / "_releases.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
