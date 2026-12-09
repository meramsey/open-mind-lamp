# Getting started with Open Mind Lamp v0.3.0

For ordinary phone operation, start with the illustrated
[Owner's Manual](manuals/owners-manual.md). For a new installation or an upgrade,
follow [deployment](deployment.md); application-only upgrades and full installations
are deliberately separate.

## Hardware and host

- Waveshare **ESP32-S3-Matrix**, a data-capable USB-C cable and regulated 5 V power
  with adequate headroom. Confirm the board markings and use low brightness first.
- A ventilated diffuser/enclosure. Keep USB, BOOT, RESET and vents accessible.
- For DIY builds: Ubuntu/Pop!_OS 24.04-class Linux, Git and enough disk space for
  ESP-IDF, test browsers and artifacts. Python 3.12 is the tested host version.
- For daily use: Android/iPhone or a desktop browser, with the lamp's private
  AP password and admin token supplied during initial provisioning.

Read the [hardware profile](hardware.md) before applying any pin configuration.

## Build from source

```sh
./tools/setup.sh
./tools/test.sh
./tools/test-web.sh
./tools/build.sh
```

Setup pins ESP-IDF 6.1 and uses Espressif's managed Python/tool environment, normally
under `~/.espressif`. `./tools/setup.sh --skip-system` skips apt when dependencies
already exist. `OML_IDF_PATH` can select an existing checkout at the pinned commit;
`IDF_TOOLS_PATH` selects the installed tool directory. Do not duplicate a working
toolchain just because a launcher supplies a different HOME.

Build/test commands do not flash the lamp. Target builds include the optimized
[stack-budget gate](stack-budget.md). Source builds and official release packages
report the version from `VERSION` through the application descriptor, API and UI.

## Install or upgrade

Download verified assets from the [v0.3.0 release](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0).
Verify `SHA256SUMS`, identify the exact board and stable USB port, ensure no active
recording/calibration, and retain a private full-flash backup before writing.

Existing matching installations use only application offset `0x10000`; the
bootloader/table/NVS/PHY/session regions remain untouched by that operation. New
installations also write the supplied bootloader and table. The [deployment guide](deployment.md)
contains complete commands, layout/security checks and readback comparisons.

The source `tools/flash.sh` is a separately confirmed **full-install** helper.
Do not use it as a substitute for application-only preservation. Do not initialize
storage, erase a retained trial or reset credentials merely to solve connectivity.

## Connect from a phone

1. Join **OpenMindLamp-XXXXXX** with its device-specific AP password.
2. Stay connected when the phone warns “No Internet.”
3. Open **http://192.168.4.1/** in Chrome/Safari, then enter the separate admin token.
4. Use Simple for ordinary lighting; open Advanced for engineering and experiments.

A builder can provide the initial private credentials. Authorized USB onboarding
prints existing credentials on boot; do not collect serial logs during an active
trial or share full logs publicly. Opening serial can affect reset/control lines.

For home Wi-Fi, open Settings and enter a 2.4 GHz WPA2-Personal-compatible network.
The lamp keeps its AP available. Use its reported LAN address or unique mDNS
hostname; if `.local` is unavailable, use the numeric address. On Linux, verify
that a Docker bridge is not taking the AP route before sending credentials:

```sh
ip route get 192.168.4.1
```

Simple/Advanced and theme preferences are browser-local. The admin token is
tab-session-only, not a cloud account or URL parameter. A home-screen shortcut is
supported; local HTTP is not a full offline service-worker PWA. After upgrading,
reload the dashboard for matching assets.

## First checks and data care

Check saved RGB/GRB order, gains, brightness and successful LED/RNG counters before
changing a working calibration. Ordinary lighting keeps running when the browser
closes. Apply Settings preserves the continuous walk; Restart Walk is explicit.
All settings changes remain locked during an active trial or guided calibration.

There is one retained on-device trial, capped at 4,096 words/attempts. Download and
independently verify its raw export before an explicitly approved clear. Schema-1
records remain supported without invented timestamps; schema-2 adds provenance,
fault accounting and durable finalization. The [Experiment and Validation Handbook](manuals/experiment-validation-handbook.md)
covers longer read-only diagnostics, planning, paired studies and failure ledgers.

Full backups include private credentials and recorded data, but not eFuses.
Restoring one overwrites current flash with its backup-time state and is a separate
recovery decision. Keep originals unchanged and outside public release directories.
