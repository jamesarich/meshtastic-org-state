# Meshtastic org state

Generated 2026-12-14T02:18:28Z, generation 49197464167.1, 68 public repos. Rebuilt every 15 minutes; older than 2 hours is stale. A repo with no visible change is re-read within 6 hours (readAt). Detail: state/index.json.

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
- Meshtastic-Android <- protobufs: v2.8.3, 60 behind
- web <- protobufs: v2.8.1, 135 behind
- firmware <- device-ui: 71ec6f544dfe, 3 behind
- firmware <- web: 2.6.7
- meshtastic <- design: 77fafb2b0277, 73 behind

## Flow

- firmware 2.8: develop is 49 commits ahead, 35 merged PRs not on the branch, 14 backported, 0 open PRs target it, 19 commits since v2.8.3.65961e2
- protobufs commits in firmware v2.8.3.65961e2 (alpha) that each client's production release lacks: Meshtastic-Android 12, Meshtastic-Apple 45, web 87, python 384
- protobuf numbers: 11 wanted by more than one open PR, 13 claims on a number the default branch has since used, 0 open PRs unread. Free numbers: state/protobufs.json
- wire changes with links in other repos: 22 open, 57 merged in 30 days. Alignment topics open: 27. Detail: state/changes.json

## Queues

- land-now candidates: 2 (firmware #12374 #12438)
- land-now unknown: 3 (protobufs 2; firmware 1)
- fork PRs awaiting CI approval: 90 (firmware 62; python 11; protobufs 4; meshtastic 3; device-ui 3; indicator_rp2040 1; Meshtastic-Android 1; Meshtastic-Apple 1)
- fork PRs with no CI at head: 43 (firmware 8; rfcs 7; Meshtasticator 5; framework-portduino 4; esp32_https_server 2; device-ui 2; network-management-client 2; home-assistant 2)

## Health

- open PRs from people that no person but the author has reviewed: 282 (0 more unknown)
- PRs quiet for more than 30 days: 187, waiting on: author 96, reviewer 88, merger 2, maintainer 1
- reports since each repo's last release that no maintainer has touched: 39 (0 more unknown)
- first PRs to a repo that no maintainer has answered: 93 (6 PRs unknown)
- open issues closed by a PR merged to the default branch: 0; by a PR merged to another branch: 1
- workflow runs in the 12 busiest repos: queued 13, running 0; default branch failing in 2 repos (30 unknown): esp32_https_server, python
- Detail and trends: state/health.json, state/trends.json

## Repos

repo: open PRs, open issues, outsider PRs open (median age in days), default-branch CI

- firmware: 229, 188, 114 (35d), pending
- python: 36, 120, 28 (68d), failure
- device-ui: 37, 45, 17 (87d), none
- protobufs: 42, 15, 30 (140d), success
- network-management-client: 5, 45, 4 (405d), none
- web: 9, 39, 2 (60d), success
- web-flasher: 7, 40, 0, success
- Meshtastic-Android: 7, 29, 2 (18d), success
- home-assistant: 3, 31, 3 (292d), success
- design: 4, 29, 1 (138d), none
- meshtastic: 16, 11, 4 (31d), success
- Meshtastic-Apple: 8, 14, 2 (78d), success
- Meshtastic-arduino: 6, 16, 3 (573d), success
- framework-portduino: 5, 12, 2 (195d), none
- nRF52_Bootloader: 6, 10, 1 (17d), success
- Meshtasticator: 11, 3, 1 (226d), success
- zephyr: 13, 0, 0, none
- standalone-ui: 3, 9, 0, none
- meshtastic-site-planner: 6, 5, 1 (283d), success
- node-red-contrib-meshtastic: 2, 9, 0, none
- c-sharp: 2, 8, 2 (295d), none
- esp32-unified-ota: 5, 5, 4 (70d), none
- rfcs: 8, 1, 6 (1010d), none
- api: 5, 3, 1 (153d), success
- meshtastic-mcp: 4, 2, 0, success
- meshtastic-sdk: 5, 1, 0, success
- meshtasticd-wasm-node: 6, 0, 0, success
- 3d-assets: 4, 1, 0, none
- ATAK-Plugin: 0, 5, 0, none
- TAKPacket-SDK: 1, 4, 0, success
- openwrt: 4, 1, 1 (87d), none
- rust: 2, 3, 0, success
- antenna-reports: 0, 4, 0, none
- examples: 4, 0, 0, none
- gh-runners: 4, 0, 2 (401d), none
- map: 4, 0, 0, none
- firmware-ota-wifi: 0, 3, 0, none
- indicator_rp2040: 3, 0, 3 (64d), success
- meshtastic-backend: 0, 3, 0, none
- meshtastic-bot: 0, 3, 0, success
- mqtt-converter: 3, 0, 0, none
- web-flasher-events: 3, 0, 0, none
- Adafruit_nRF52_Arduino: 2, 0, 1 (56d), none
- GxEPD2: 2, 0, 2 (111d), none
- enclosures: 2, 0, 2 (511d), none
- esp32_https_server: 2, 0, 1 (570d), failure
- firmware-ota: 0, 2, 0, success
- gh-action-firmware: 1, 1, 0, success
- kzstd: 0, 2, 0, success
- labeltastic: 0, 2, 0, success
- pluginmeshtastic: 0, 2, 0, none
- Crypto: 1, 0, 1 (87d), none
- MQTTastic-Client-KMP: 0, 1, 0, success
- RAK13800-W5100S: 1, 0, 0, none
- arduino-fsm: 1, 0, 0, none
- burntastic: 1, 0, 0, none
- ch341eeprom: 1, 0, 0, none
- flathub-submission: 1, 0, 0, none
- gradle-flatpak-sources: 0, 1, 0, success
- i2c-sensor: 0, 1, 0, none
- meshTestic: 1, 0, 0, none
- meshtastic-aether: 0, 1, 0, success
- mqtt: 0, 1, 0, none
- nRF54_Bootloader: 0, 1, 0, success
- nrf52_factory_erase: 1, 0, 0, none
- platform-nordicnrf54: 0, 1, 0, success
- rpi-rgb-led-matrix: 1, 0, 0, none
- st7789: 1, 0, 1 (57d), none

## Since generation 49195225251.1

- open PRs: Meshtastic-Android +2, Meshtastic-Apple +1, TAKPacket-SDK +1, meshtastic-mcp +3
