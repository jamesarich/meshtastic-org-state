# meshtastic-org-state

Proof of concept, not an official Meshtastic page. A scheduled collector that
reads the public repos of the Meshtastic GitHub org and publishes a state
snapshot for people and for agents.

Every 15 minutes a workflow dumps the API, reads pins and releases, builds the
snapshot, and publishes it to the `data` branch only if the gate passes. A
failed run leaves the last good generation in place. A repo with no visible
change since the last run is carried forward and re-read at least every six
hours.

| File on `data` | Holds |
| --- | --- |
| `STATE.md` | One-page digest: releases, pins, queue counts, a line per repo |
| `llms.txt` | What each file is and the field names |
| `state/index.json` | Per repo: working rules, default-branch CI, releases, counts, outside-contributor wait |
| `state/queues.json` | Land-now candidates, fork PRs awaiting CI approval, fork PRs with no CI |
| `state/protobufs.json` | Next free number per message and enum, numbers open PRs claim, numbers two PRs both want |
| `state/changes.json` | Protobufs PRs with the PRs that reference them, alignment topics, the firmware release line, what each client's production release holds of that line's protobufs |
| `state/history.json` | One row of totals per generation for 48 hours, then one a day |
| `state/health.json` | PRs no person has reviewed, quiet PRs by whose move it is, untriaged reports, first PRs no maintainer has answered, close candidates, CI pressure, outsider wait |
| `state/trends.json` | One row a day of the health totals and per-repo outsider wait |
| `state/repos/<repo>.json` | Open PRs and issues, PRs merged in 30 days with the first release holding each, where merges landed, PRs closed in 30 days |
| `index.html` | The page: Overview, Flow, Queues and Health |

Text written by contributors (titles, labels, paths, logins) appears only in
fields named `untrusted`. A value of `unknown` means the collector could not
see it, not that it is false.

```sh
export GITHUB_TOKEN=$(gh auth token)
python3 collector/dump.py [repo ...]   # raw/<repo>.json
python3 collector/pins.py              # raw/_pins.json
python3 collector/releases.py          # raw/_releases.json
python3 collector/flow.py              # raw/_flow.json
python3 collector/crunch.py            # out/
python3 collector/gate.py              # exit 1 blocks the publish
python3 -m unittest discover -s tests
```

`collector/allowlist.json` lists the public repos swept. The collector refuses
any repo the API reports as private, and the gate blocks any repo or file not
on the list.

## For agents

`skills/meshtastic-org-state/` is an agent skill for reading these files: a
reader script that checks the snapshot's age and schema, the rules for using
what it returns, and a field reference. Each run publishes it beside the
data, as files under `skill/meshtastic-org-state/` and as one archive:

```bash
curl -sLO https://jamesarich.github.io/meshtastic-org-state/skill/meshtastic-org-state.skill
unzip meshtastic-org-state.skill -d ~/.claude/skills/
```
