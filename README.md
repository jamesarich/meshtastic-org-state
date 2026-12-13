# meshtastic-org-state

Proof of concept, not an official Meshtastic page. A scheduled collector that
reads the public repos of the Meshtastic GitHub org and publishes a state
snapshot for people and for agents.

Every six hours a workflow dumps the API, reads pins and releases, builds the
snapshot, and publishes it to the `data` branch only if the gate passes. A
failed run leaves the last good generation in place.

| File on `data` | Holds |
| --- | --- |
| `STATE.md` | One-page digest: releases, pins, queue counts, a line per repo |
| `llms.txt` | What each file is and the field names |
| `state/index.json` | Per repo: working rules, default-branch CI, releases, counts, outside-contributor wait |
| `state/queues.json` | Land-now candidates, fork PRs awaiting CI approval, fork PRs with no CI |
| `state/repos/<repo>.json` | Open PRs and issues, PRs merged and closed in 30 days |
| `index.html` | The page: Overview and Queues |

Text written by contributors (titles, labels, paths, logins) appears only in
fields named `untrusted`. A value of `unknown` means the collector could not
see it, not that it is false.

```sh
export GITHUB_TOKEN=$(gh auth token)
python3 collector/dump.py [repo ...]   # raw/<repo>.json
python3 collector/pins.py              # raw/_pins.json
python3 collector/releases.py          # raw/_releases.json
python3 collector/crunch.py            # out/
python3 collector/gate.py              # exit 1 blocks the publish
python3 -m unittest discover -s tests
```

`collector/allowlist.json` lists the public repos swept. The collector refuses
any repo the API reports as private, and the gate blocks any repo or file not
on the list.
