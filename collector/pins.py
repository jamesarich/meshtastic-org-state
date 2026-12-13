#!/usr/bin/env python3
"""Read every cross-repo pin from the raw dump. Standard library only."""
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

REST = "https://api.github.com"
ORG = "meshtastic"


class PinFormatError(Exception):
    """A pin source exists but no longer has the shape the reader expects."""


def toml_version(text, key):
    """The value of `key` in the [versions] table of a Gradle version catalog."""
    section = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            section = stripped.strip("[]")
            continue
        if section == "versions":
            match = re.match(r'%s\s*=\s*"([^"]+)"\s*(#.*)?$' % re.escape(key), stripped)
            if match:
                return match.group(1)
    raise PinFormatError(f"no {key} in [versions]")


def maven_protobufs(version):
    """Split a protobufs Maven version into its tag, commits past it, and commit."""
    match = re.fullmatch(r"(\d+\.\d+\.\d+)(?:\.(\d+)-g([0-9a-f]{7,40})-SNAPSHOT)?", version)
    if not match:
        raise PinFormatError(f"unrecognized protobufs version {version!r}")
    tag, ahead, commit = match.groups()
    return {"tag": f"v{tag}", "ahead": int(ahead) if ahead else 0, "commit": commit}


def platformio_archive_commit(text, repo):
    """The commit of a `https://github.com/<repo>/archive/<sha>.zip` dependency."""
    found = re.findall(r"https://github\.com/%s/archive/([0-9a-f]{40})\.zip" % re.escape(repo), text)
    if len(found) != 1:
        raise PinFormatError(f"expected one {repo} archive pin, found {len(found)}")
    return found[0]


def version_file(text):
    value = text.strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", value):
        raise PinFormatError(f"not a version: {value[:40]!r}")
    return value


def submodule_commit(meta, path):
    for node in meta["submodules"]["nodes"]:
        if node["path"] == path:
            return node["subprojectCommitOid"]
    raise PinFormatError(f"no submodule at {path}")


def describe(sha, tags, compare, limit=8):
    """Newest tag that `sha` contains, and how many commits `sha` is past it."""
    for tag in tags[:limit]:
        result = compare(tag, sha)
        if result["status"] in ("ahead", "identical"):
            return {"tag": tag, "ahead": result["ahead_by"]}
    return {"tag": None, "ahead": None}


def match_tree(oid, candidates):
    """The first named ref whose tree is byte-identical to a vendored copy."""
    for name, candidate in candidates:
        if candidate == oid:
            return name
    return None


def _get(url, token):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "User-Agent": "org-state-collector"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def _comparer(token, repo):
    def compare(base, head):
        data = _get(f"{REST}/repos/{ORG}/{repo}/compare/{base}...{head}", token)
        return {"status": data["status"], "ahead_by": data["ahead_by"], "behind_by": data["behind_by"]}
    return compare


def _subtree_oid(token, repo, ref, path):
    tree = _get(f"{REST}/repos/{ORG}/{repo}/git/trees/{ref}", token)
    for part in path.split("/"):
        entry = next((e for e in tree["tree"] if e["path"] == part and e["type"] == "tree"), None)
        if entry is None:
            raise PinFormatError(f"no directory {path} in {repo}@{ref}")
        oid = entry["sha"]
        tree = _get(f"{REST}/repos/{ORG}/{repo}/git/trees/{oid}", token)
    return oid


def collect(raw, token):
    def load(repo):
        return json.loads((raw / f"{repo}.json").read_text())

    proto = load("protobufs")
    proto_tags = [n["name"] for n in proto["meta"]["refs"]["nodes"]]
    proto_branch = proto["meta"]["defaultBranchRef"]["name"]
    proto_cmp = _comparer(token, "protobufs")
    edges, errors = [], []

    def edge(consumer, source, how, build):
        try:
            edges.append({"consumer": consumer, "source": source, "how": how, **build()})
        except (PinFormatError, KeyError, urllib.error.URLError) as err:
            errors.append({"consumer": consumer, "source": source, "error": str(err)[:200]})

    def proto_submodule(consumer):
        def build():
            sha = submodule_commit(load(consumer)["meta"], "protobufs")
            return {"commit": sha, **describe(sha, proto_tags, proto_cmp),
                    "behind": proto_cmp(sha, proto_branch)["ahead_by"]}
        return build

    for consumer in ("firmware", "Meshtastic-Apple", "python"):
        edge(consumer, "protobufs", "submodule", proto_submodule(consumer))

    def android():
        version = toml_version(load("Meshtastic-Android")["files"]["gradle/libs.versions.toml"],
                               "meshtastic-protobufs")
        parsed = maven_protobufs(version)
        ref = parsed["commit"] or parsed["tag"]
        return {"version": version, **parsed, "behind": proto_cmp(ref, proto_branch)["ahead_by"]}
    edge("Meshtastic-Android", "protobufs", "maven", android)

    def web():
        oid = load("web")["trees"]["packages/protobufs/meshtastic"]
        refs = [proto_branch] + proto_tags[:8]
        name = match_tree(oid, [(r, _subtree_oid(token, "protobufs", r, "meshtastic")) for r in refs])
        out = {"tree": oid, "tag": name}
        if name:
            out["behind"] = proto_cmp(name, proto_branch)["ahead_by"]
        return out
    edge("web", "protobufs", "vendored copy", web)

    def device_ui():
        sha = platformio_archive_commit(load("firmware")["files"]["platformio.ini"], "meshtastic/device-ui")
        branch = load("device-ui")["meta"]["defaultBranchRef"]["name"]
        return {"commit": sha, "behind": _comparer(token, "device-ui")(sha, branch)["ahead_by"]}
    edge("firmware", "device-ui", "archive commit", device_ui)

    def web_in_firmware():
        return {"version": version_file(load("firmware")["files"]["bin/web.version"])}
    edge("firmware", "web", "version file", web_in_firmware)

    def design():
        sha = submodule_commit(load("meshtastic")["meta"], "static/design")
        branch = load("design")["meta"]["defaultBranchRef"]["name"]
        return {"commit": sha, "behind": _comparer(token, "design")(sha, branch)["ahead_by"]}
    edge("meshtastic", "design", "submodule", design)
    return {"edges": edges, "errors": errors}


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("GITHUB_TOKEN is not set", file=sys.stderr)
        return 2
    raw = pathlib.Path(os.environ.get("RAW_DIR", "raw"))
    result = collect(raw, token)
    (raw / "_pins.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
