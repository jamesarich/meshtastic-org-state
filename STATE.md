# Meshtastic org state

Generated 2026-12-16T05:55:30Z, generation 49730365076.1, 68 public repos. Rebuilt every 15 minutes; older than 2 hours is stale. A repo with no visible change is re-read within 6 hours (readAt). Detail: state/index.json.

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
- meshtastic <- design: 77fafb2b0277, 74 behind

## Flow

- firmware 2.8: develop is 56 commits ahead, 37 merged PRs not on the branch, 19 backported, 0 open PRs target it, 24 commits since v2.8.3.65961e2
- protobufs commits in firmware v2.8.3.65961e2 (alpha) that each client's production release lacks: Meshtastic-Android 12, Meshtastic-Apple 45, web 87, python 384
- protobuf numbers: 11 wanted by more than one open PR, 13 claims on a number the default branch has since used, 0 open PRs unread. Free numbers: state/protobufs.json
- wire changes with links in other repos: 23 open, 39 merged in 30 days. Alignment topics open: 29. Detail: state/changes.json

## Queues

- land-now candidates: 3 (firmware #12374 #12438 #12582)
- land-now unknown: 3 (firmware 2; protobufs 1)
- fork PRs awaiting CI approval: 96 (firmware 62; python 12; protobufs 5; meshtastic 5; device-ui 4; web 2; indicator_rp2040 1; Meshtastic-Android 1)
- fork PRs with no CI at head: 34 (rfcs 7; Meshtasticator 5; framework-portduino 4; esp32_https_server 2; network-management-client 2; home-assistant 2; GxEPD2 2; RAK13800-W5100S 1)

## Health

- open PRs from people that no person but the author has reviewed: 292 (0 more unknown)
- PRs quiet for more than 30 days: 198, waiting on: author 98, reviewer 95, merger 3, maintainer 2
- reports since each repo's last release that no maintainer has touched: 47 (0 more unknown)
- first PRs to a repo that no maintainer has answered: 95 (6 PRs unknown)
- open issues closed by a PR merged to the default branch: 0; by a PR merged to another branch: 1
- workflow runs in the 12 busiest repos: queued 2, running 0; default branch failing in 3 repos (30 unknown): esp32_https_server, firmware, python
- Detail and trends: state/health.json, state/trends.json

## Repos

repo: open PRs, open issues, outsider PRs open (median age in days), default-branch CI

- firmware: 232, 189, 119 (33d), failure
- python: 37, 123, 29 (70d), failure
- device-ui: 40, 45, 20 (57d), none
- protobufs: 43, 15, 31 (142d), success
- network-management-client: 5, 45, 4 (407d), none
- web: 6, 41, 2 (62d), success
- web-flasher: 6, 39, 0, success
- design: 4, 31, 1 (140d), none
- home-assistant: 3, 31, 3 (294d), success
- Meshtastic-Android: 4, 28, 1 (38d), success
- meshtastic: 19, 12, 6 (22d), success
- Meshtastic-Apple: 8, 14, 2 (81d), success
- Meshtastic-arduino: 6, 16, 3 (576d), success
- framework-portduino: 5, 12, 2 (197d), none
- nRF52_Bootloader: 6, 9, 1 (20d), success
- Meshtasticator: 11, 3, 1 (228d), success
- zephyr: 13, 0, 0, none
- standalone-ui: 3, 9, 0, none
- meshtastic-site-planner: 6, 5, 1 (285d), success
- node-red-contrib-meshtastic: 2, 9, 0, none
- c-sharp: 2, 8, 2 (298d), none
- esp32-unified-ota: 5, 5, 4 (72d), none
- rfcs: 8, 1, 6 (1012d), none
- 3d-assets: 5, 2, 0, none
- api: 4, 3, 1 (155d), success
- meshtastic-sdk: 6, 1, 0, success
- ATAK-Plugin: 0, 6, 0, none
- meshtasticd-wasm-node: 6, 0, 0, success
- TAKPacket-SDK: 1, 4, 0, success
- openwrt: 4, 1, 1 (89d), none
- rust: 2, 3, 0, success
- antenna-reports: 0, 4, 0, none
- examples: 4, 0, 0, none
- gh-runners: 4, 0, 2 (403d), none
- map: 4, 0, 0, none
- firmware-ota-wifi: 0, 3, 0, none
- indicator_rp2040: 3, 0, 3 (66d), success
- kzstd: 1, 2, 0, success
- meshtastic-backend: 0, 3, 0, none
- meshtastic-bot: 0, 3, 0, success
- meshtastic-mcp: 1, 2, 0, success
- mqtt-converter: 3, 0, 0, none
- web-flasher-events: 3, 0, 0, none
- Adafruit_nRF52_Arduino: 2, 0, 1 (58d), none
- GxEPD2: 2, 0, 2 (113d), none
- MQTTastic-Client-KMP: 1, 1, 0, success
- enclosures: 2, 0, 2 (513d), none
- esp32_https_server: 2, 0, 1 (572d), failure
- firmware-ota: 0, 2, 0, success
- gh-action-firmware: 1, 1, 0, success
- labeltastic: 0, 2, 0, success
- meshtastic-aether: 1, 1, 0, success
- pluginmeshtastic: 0, 2, 0, none
- Crypto: 1, 0, 1 (89d), none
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
- st7789: 1, 0, 1 (59d), none

## Since generation 49540846194.1

- open PRs: Meshtastic-Android -3, TAKPacket-SDK -1, device-ui +2, firmware -2, meshtastic +1, protobufs -1, python +1
