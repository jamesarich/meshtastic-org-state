# Meshtastic org state

Generated 2026-12-18T20:55:44Z, generation 50386490232.1, 68 public repos. Rebuilt every 15 minutes; older than 2 hours is stale. A repo with no visible change is re-read within 6 hours (readAt). Detail: state/index.json.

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

- firmware <- protobufs: v2.8.3 +61, 0 behind
- Meshtastic-Apple <- protobufs: v2.8.3 +15, 46 behind
- python <- protobufs: v2.8.3, 61 behind
- Meshtastic-Android <- protobufs: v2.8.3 +58, 3 behind
- web <- protobufs: v2.8.1, 136 behind
- firmware <- device-ui: 71ec6f544dfe, 5 behind
- firmware <- web: 2.6.7
- meshtastic <- design: 77fafb2b0277, 74 behind

## Flow

- firmware 2.8: develop is 58 commits ahead, 38 merged PRs not on the branch, 20 backported, 0 open PRs target it, 25 commits since v2.8.3.65961e2
- protobufs commits in firmware v2.8.3.65961e2 (alpha) that each client's production release lacks: Meshtastic-Android 12, Meshtastic-Apple 45, web 87, python 384
- protobuf numbers: 11 wanted by more than one open PR, 13 claims on a number the default branch has since used, 0 open PRs unread. Free numbers: state/protobufs.json
- wire changes with links in other repos: 24 open, 28 merged in 30 days. Alignment topics open: 31. Detail: state/changes.json

## Queues

- land-now candidates: 4 (firmware #12374 #12438 #12582; home-assistant #316)
- land-now unknown: 3 (firmware 2; protobufs 1)
- fork PRs awaiting CI approval: 109 (firmware 67; python 12; protobufs 6; meshtastic 6; device-ui 4; home-assistant 4; web 3; Meshtastic-Apple 2)
- fork PRs with no CI at head: 34 (rfcs 7; Meshtasticator 5; framework-portduino 4; indicator_rp2040 3; esp32_https_server 2; network-management-client 2; GxEPD2 2; firmware 2)

## Health

- open PRs from people that no person but the author has reviewed: 326 (0 more unknown)
- PRs quiet for more than 30 days: 194, waiting on: author 94, reviewer 95, merger 3, maintainer 2
- reports since each repo's last release that no maintainer has touched: 51 (0 more unknown)
- first PRs to a repo that no maintainer has answered: 104 (5 PRs unknown)
- open issues closed by a PR merged to the default branch: 0; by a PR merged to another branch: 1
- workflow runs in the 12 busiest repos: queued 69, running 0; default branch failing in 3 repos (29 unknown): Meshtastic-Apple, esp32_https_server, python
- Detail and trends: state/health.json, state/trends.json

## Repos

repo: open PRs, open issues, outsider PRs open (median age in days), default-branch CI

- firmware: 263, 197, 127 (35d), pending
- python: 37, 123, 29 (73d), failure
- device-ui: 41, 45, 20 (60d), none
- protobufs: 47, 15, 32 (139d), success
- network-management-client: 5, 45, 4 (409d), none
- web: 7, 41, 3 (20d), success
- web-flasher: 7, 39, 0, success
- Meshtastic-Android: 18, 24, 1 (41d), success
- design: 4, 33, 1 (143d), none
- home-assistant: 8, 29, 7 (1d), success
- meshtastic: 21, 15, 7 (18d), success
- Meshtastic-Apple: 9, 16, 3 (46d), failure
- Meshtastic-arduino: 6, 16, 3 (578d), success
- framework-portduino: 5, 12, 2 (199d), none
- nRF52_Bootloader: 6, 9, 1 (22d), success
- Meshtasticator: 11, 3, 1 (231d), success
- zephyr: 13, 0, 0, none
- standalone-ui: 3, 9, 0, none
- meshtastic-site-planner: 6, 5, 1 (287d), success
- node-red-contrib-meshtastic: 2, 9, 0, none
- c-sharp: 2, 8, 2 (300d), none
- esp32-unified-ota: 5, 5, 4 (74d), none
- rfcs: 8, 1, 6 (1014d), none
- api: 4, 3, 1 (158d), success
- ATAK-Plugin: 0, 6, 0, none
- meshtasticd-wasm-node: 6, 0, 0, success
- meshtastic-mcp: 3, 2, 1 (1d), success
- meshtastic-sdk: 4, 1, 0, success
- openwrt: 4, 1, 1 (91d), none
- rust: 2, 3, 0, success
- TAKPacket-SDK: 0, 4, 0, success
- antenna-reports: 0, 4, 0, none
- examples: 4, 0, 0, none
- gh-runners: 4, 0, 2 (405d), none
- map: 4, 0, 0, none
- firmware-ota-wifi: 0, 3, 0, none
- indicator_rp2040: 3, 0, 3 (69d), success
- meshtastic-backend: 0, 3, 0, none
- meshtastic-bot: 0, 3, 0, success
- web-flasher-events: 3, 0, 0, none
- Adafruit_nRF52_Arduino: 2, 0, 1 (61d), none
- GxEPD2: 2, 0, 2 (116d), none
- enclosures: 2, 0, 2 (516d), none
- esp32_https_server: 2, 0, 1 (575d), failure
- firmware-ota: 0, 2, 0, success
- gh-action-firmware: 1, 1, 0, success
- kzstd: 0, 2, 0, success
- labeltastic: 0, 2, 0, success
- Crypto: 1, 0, 1 (91d), none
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
- pluginmeshtastic: 1, 0, 1 (0d), none
- rpi-rgb-led-matrix: 1, 0, 0, none
- st7789: 1, 0, 1 (62d), none
- 3d-assets: 0, 0, 0, none
- mqtt-converter: 0, 0, 0, none

## Since generation 50343486069.1

- open PRs: Meshtastic-Android +10, firmware +4, meshtastic-mcp +1, pluginmeshtastic +1
