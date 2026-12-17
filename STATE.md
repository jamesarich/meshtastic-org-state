# Meshtastic org state

Generated 2026-12-17T16:46:40Z, generation 50105092769.1, 68 public repos. Rebuilt every 15 minutes; older than 2 hours is stale. A repo with no visible change is re-read within 6 hours (readAt). Detail: state/index.json.

## Releases

- Meshtastic-Android: full v2.8.5 (2026-11-27)
- Meshtastic-Apple: full v2.7.30 (2026-11-27)
- firmware: full v2.7.26.54e0d8d (2026-06-24), prerelease v2.8.3.65961e2 (2026-11-30)
- protobufs: full v2.8.3 (2026-11-17)
- python: full 2.7.11 (2026-07-17)
- web: full v2.8.2 (2026-12-04)
- firmware channels: stable v2.7.26.54e0d8d v2.7.15.567b8ea; beta none; alpha v2.8.3.65961e2 v2.8.2.d5f1619
- stores: pypi 2.7.11, appStore 2.7.30, playStore 2.8.5

## Pins

- firmware <- protobufs: v2.8.3 +43, 17 behind
- Meshtastic-Apple <- protobufs: v2.8.3 +15, 45 behind
- python <- protobufs: v2.8.3, 60 behind
- Meshtastic-Android <- protobufs: v2.8.3 +58, 2 behind
- web <- protobufs: v2.8.1, 135 behind
- firmware <- device-ui: 71ec6f544dfe, 3 behind
- firmware <- web: 2.6.7
- meshtastic <- design: 77fafb2b0277, 74 behind

## Flow

- firmware 2.8: develop is 56 commits ahead, 37 merged PRs not on the branch, 19 backported, 0 open PRs target it, 24 commits since v2.8.3.65961e2
- protobufs commits in firmware v2.8.3.65961e2 (alpha) that each client's production release lacks: Meshtastic-Android 12, Meshtastic-Apple 45, web 87, python 384
- protobuf numbers: 11 wanted by more than one open PR, 13 claims on a number the default branch has since used, 0 open PRs unread. Free numbers: state/protobufs.json
- wire changes with links in other repos: 23 open, 27 merged in 30 days. Alignment topics open: 30. Detail: state/changes.json

## Queues

- land-now candidates: 3 (firmware #12374 #12438; home-assistant #316)
- land-now unknown: 3 (firmware 2; protobufs 1)
- fork PRs awaiting CI approval: 103 (firmware 64; python 12; protobufs 5; meshtastic 5; home-assistant 5; device-ui 4; Meshtastic-Apple 2; web 2)
- fork PRs with no CI at head: 35 (rfcs 7; Meshtasticator 5; framework-portduino 4; firmware 3; indicator_rp2040 3; esp32_https_server 2; network-management-client 2; GxEPD2 2)

## Health

- open PRs from people that no person but the author has reviewed: 302 (0 more unknown)
- PRs quiet for more than 30 days: 192, waiting on: author 93, reviewer 94, merger 3, maintainer 2
- reports since each repo's last release that no maintainer has touched: 53 (0 more unknown)
- first PRs to a repo that no maintainer has answered: 101 (5 PRs unknown)
- open issues closed by a PR merged to the default branch: 0; by a PR merged to another branch: 1
- workflow runs in the 12 busiest repos: queued 2, running 4; default branch failing in 4 repos (29 unknown): Meshtastic-Android, esp32_https_server, firmware, python
- Detail and trends: state/health.json, state/trends.json

## Repos

repo: open PRs, open issues, outsider PRs open (median age in days), default-branch CI

- firmware: 241, 196, 123 (34d), failure
- python: 37, 123, 29 (72d), failure
- device-ui: 40, 45, 20 (59d), none
- protobufs: 45, 15, 31 (144d), success
- network-management-client: 5, 45, 4 (408d), none
- web: 6, 41, 2 (64d), success
- web-flasher: 7, 39, 0, success
- home-assistant: 6, 31, 6 (0d), success
- design: 4, 32, 1 (142d), none
- meshtastic: 20, 14, 6 (23d), success
- Meshtastic-Android: 6, 24, 1 (40d), failure
- Meshtastic-Apple: 10, 17, 3 (45d), success
- Meshtastic-arduino: 6, 16, 3 (577d), success
- framework-portduino: 5, 12, 2 (198d), none
- nRF52_Bootloader: 6, 9, 1 (21d), success
- Meshtasticator: 11, 3, 1 (229d), success
- zephyr: 13, 0, 0, none
- standalone-ui: 3, 9, 0, none
- meshtastic-site-planner: 6, 5, 1 (286d), success
- node-red-contrib-meshtastic: 2, 9, 0, none
- c-sharp: 2, 8, 2 (299d), none
- esp32-unified-ota: 5, 5, 4 (73d), none
- rfcs: 8, 1, 6 (1013d), none
- 3d-assets: 5, 2, 0, none
- api: 4, 3, 1 (157d), success
- ATAK-Plugin: 0, 6, 0, none
- meshtastic-sdk: 5, 1, 0, success
- meshtasticd-wasm-node: 6, 0, 0, success
- TAKPacket-SDK: 1, 4, 0, success
- openwrt: 4, 1, 1 (90d), none
- rust: 2, 3, 0, success
- antenna-reports: 0, 4, 0, none
- examples: 4, 0, 0, none
- gh-runners: 4, 0, 2 (404d), none
- map: 4, 0, 0, none
- firmware-ota-wifi: 0, 3, 0, none
- indicator_rp2040: 3, 0, 3 (68d), success
- kzstd: 1, 2, 0, success
- meshtastic-backend: 0, 3, 0, none
- meshtastic-bot: 0, 3, 0, success
- meshtastic-mcp: 1, 2, 0, success
- web-flasher-events: 3, 0, 0, none
- Adafruit_nRF52_Arduino: 2, 0, 1 (59d), none
- GxEPD2: 2, 0, 2 (115d), none
- MQTTastic-Client-KMP: 1, 1, 0, success
- enclosures: 2, 0, 2 (514d), none
- esp32_https_server: 2, 0, 1 (574d), failure
- firmware-ota: 0, 2, 0, success
- gh-action-firmware: 1, 1, 0, success
- labeltastic: 0, 2, 0, success
- meshtastic-aether: 1, 1, 0, success
- Crypto: 1, 0, 1 (90d), none
- RAK13800-W5100S: 1, 0, 0, none
- arduino-fsm: 1, 0, 0, none
- burntastic: 1, 0, 0, none
- ch341eeprom: 1, 0, 0, none
- flathub-submission: 1, 0, 0, none
- gradle-flatpak-sources: 0, 1, 0, success
- i2c-sensor: 0, 1, 0, none
- meshTestic: 1, 0, 0, none
- mqtt: 0, 1, 0, none
- nRF54_Bootloader: 0, 1, 0, success
- nrf52_factory_erase: 1, 0, 0, none
- platform-nordicnrf54: 0, 1, 0, success
- rpi-rgb-led-matrix: 1, 0, 0, none
- st7789: 1, 0, 1 (61d), none
- mqtt-converter: 0, 0, 0, none
- pluginmeshtastic: 0, 0, 0, none

## Since generation 50029422037.1

- open PRs: Meshtastic-Android -4, api -1, firmware +2, home-assistant -4, meshtastic-sdk -1, mqtt-converter -1, protobufs +1, web-flasher +1
