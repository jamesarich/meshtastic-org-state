# Meshtastic org state

Generated 2026-12-19T10:45:02Z, generation 50477774733.1, 68 public repos. Rebuilt every 15 minutes; older than 2 hours is stale. A repo with no visible change is re-read within 6 hours (readAt). Detail: state/index.json.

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
- firmware <- device-ui: 71ec6f544dfe, 12 behind
- firmware <- web: 2.6.7
- meshtastic <- design: 77fafb2b0277, 74 behind

## Flow

- firmware 2.8: develop is 60 commits ahead, 38 merged PRs not on the branch, 22 backported, 0 open PRs target it, 27 commits since v2.8.3.65961e2
- protobufs commits in firmware v2.8.3.65961e2 (alpha) that each client's production release lacks: Meshtastic-Android 12, Meshtastic-Apple 45, web 87, python 384
- protobuf numbers: 11 wanted by more than one open PR, 13 claims on a number the default branch has since used, 0 open PRs unread. Free numbers: state/protobufs.json
- wire changes with links in other repos: 24 open, 28 merged in 30 days. Alignment topics open: 32. Detail: state/changes.json

## Queues

- land-now candidates: 4 (firmware #12374 #12438 #12582; home-assistant #316)
- land-now unknown: 3 (firmware 2; protobufs 1)
- fork PRs awaiting CI approval: 110 (firmware 67; python 12; protobufs 6; meshtastic 6; device-ui 4; home-assistant 4; web 3; Meshtastic-Apple 2)
- fork PRs with no CI at head: 33 (rfcs 7; Meshtasticator 5; framework-portduino 4; indicator_rp2040 3; esp32_https_server 2; network-management-client 2; GxEPD2 2; RAK13800-W5100S 1)

## Health

- open PRs from people that no person but the author has reviewed: 322 (0 more unknown)
- PRs quiet for more than 30 days: 188, waiting on: author 90, reviewer 94, merger 3, maintainer 1. GitHub had no merge state for 1 open PRs, so conflicts among them are not counted as the author's move and none can be a land-now candidate
- reports since each repo's last release that no maintainer has touched: 51 (0 more unknown)
- first PRs to a repo that no maintainer has answered: 104 (6 PRs unknown)
- open issues closed by a PR merged to the default branch: 0; by a PR merged to another branch: 1
- workflow runs in the 12 busiest repos: queued 28, running 1; default branch failing in 4 repos (30 unknown): Meshtastic-Apple, esp32_https_server, firmware, python
- Detail and trends: state/health.json, state/trends.json

## Repos

repo: open PRs, open issues, outsider PRs open (median age in days), default-branch CI

- firmware: 264, 197, 128 (36d), failure
- python: 37, 123, 29 (74d), failure
- device-ui: 39, 45, 20 (60d), none
- protobufs: 47, 15, 32 (139d), success
- network-management-client: 5, 45, 4 (410d), none
- Meshtastic-Android: 25, 24, 1 (41d), pending
- web: 7, 41, 3 (20d), success
- web-flasher: 7, 39, 0, success
- design: 4, 34, 1 (143d), none
- home-assistant: 8, 29, 7 (2d), success
- meshtastic: 21, 15, 7 (18d), success
- Meshtastic-Apple: 10, 17, 3 (47d), failure
- Meshtastic-arduino: 6, 16, 3 (579d), success
- framework-portduino: 5, 12, 2 (200d), none
- nRF52_Bootloader: 7, 9, 1 (23d), success
- Meshtasticator: 11, 3, 1 (231d), success
- zephyr: 13, 0, 0, none
- standalone-ui: 3, 9, 0, none
- meshtastic-site-planner: 6, 5, 1 (288d), success
- node-red-contrib-meshtastic: 2, 9, 0, none
- c-sharp: 2, 8, 2 (301d), none
- esp32-unified-ota: 5, 5, 4 (75d), none
- rfcs: 8, 1, 6 (1015d), none
- api: 4, 3, 1 (158d), success
- ATAK-Plugin: 0, 6, 0, none
- meshtastic-mcp: 4, 2, 2 (1d), success
- meshtasticd-wasm-node: 6, 0, 0, success
- meshtastic-sdk: 4, 1, 0, success
- openwrt: 4, 1, 1 (92d), none
- rust: 2, 3, 0, success
- TAKPacket-SDK: 0, 4, 0, success
- antenna-reports: 0, 4, 0, none
- examples: 4, 0, 0, none
- gh-runners: 4, 0, 2 (406d), none
- map: 4, 0, 0, none
- firmware-ota-wifi: 0, 3, 0, none
- indicator_rp2040: 3, 0, 3 (70d), success
- meshtastic-backend: 0, 3, 0, none
- meshtastic-bot: 0, 3, 0, success
- web-flasher-events: 3, 0, 0, none
- Adafruit_nRF52_Arduino: 2, 0, 1 (61d), none
- GxEPD2: 2, 0, 2 (117d), none
- enclosures: 2, 0, 2 (516d), none
- esp32_https_server: 2, 0, 1 (576d), failure
- firmware-ota: 0, 2, 0, success
- gh-action-firmware: 1, 1, 0, success
- kzstd: 0, 2, 0, success
- labeltastic: 0, 2, 0, success
- 3d-assets: 1, 0, 0, none
- Crypto: 1, 0, 1 (92d), none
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
- pluginmeshtastic: 1, 0, 1 (1d), none
- rpi-rgb-led-matrix: 1, 0, 0, none
- st7789: 1, 0, 1 (62d), none
- mqtt-converter: 0, 0, 0, none

## Since generation 50446878138.1

- open PRs: 3d-assets +1, Meshtastic-Android +9, Meshtastic-Apple +1, device-ui -2, firmware +1, meshtastic-mcp +1
