# meshtastic-org-state

Proof of concept, not an official Meshtastic page. A scheduled collector that
reads the public repos of the Meshtastic GitHub org and will publish a state
snapshot for people and for agents.

Today it only dumps raw API data as a workflow artifact, to settle what a
workflow token can read and what a full sweep costs.

```sh
GITHUB_TOKEN=$(gh auth token) python3 collector/dump.py [repo ...]
```

`collector/allowlist.json` lists the public repos swept. The collector refuses
any repo the API reports as private.
