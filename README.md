# meshtastic-org-state

Proof of concept, not an official Meshtastic page. A scheduled collector that
reads the public repos of the Meshtastic GitHub org and will publish a state
snapshot for people and for agents.

Today it dumps raw API data and reads every cross-repo pin and release
channel from it, as a workflow artifact.

```sh
export GITHUB_TOKEN=$(gh auth token)
python3 collector/dump.py [repo ...]   # raw/<repo>.json
python3 collector/pins.py              # raw/_pins.json
python3 collector/releases.py          # raw/_releases.json
python3 -m unittest discover -s tests
```

`collector/allowlist.json` lists the public repos swept. The collector refuses
any repo the API reports as private.
