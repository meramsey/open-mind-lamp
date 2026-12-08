# Open Mind Lamp

**An offline, open-source hardware-randomness lamp and auditable experimental notebook.**

Open Mind Lamp turns a Waveshare ESP32-S3-Matrix into a smooth, diffuse color source.
Its hue follows an unbiased random walk driven by the ESP32-S3 hardware RNG.
A lightweight browser interface runs directly on the lamp: no account, app, cloud,
subscription, iOS device, or Internet connection is needed for operation.

The optional experiment recorder supports exploratory intention-based hypotheses
and matched control conditions. Psychokinetic influence is **not scientifically
established**. This project makes the measurements and assumptions inspectable;
it does not interpret unusual results as evidence of a particular cause.

## Status: 0.3.0-dev.1 software-validation candidate

Implemented and cross-compiled with pinned **ESP-IDF 6.1**. Host C++ invariants,
independent Python statistics/auditing, shell checks and real Chromium/Firefox
browser workflows are supplied. The 0.1.0 firmware has booted on the connected
board. The user subsequently deployed 0.2.0 and confirmed physical channel-order
calibration; that saved calibration remains authoritative. PCB revision remains
unknown. The currently running device remains on firmware 0.2.1; this distinct
0.3.0-dev.1 source build has not been flashed. Live-entropy and session-integrity
changes await separately authorized deployment and bounded hardware validation.
Thermal/power measurements and broader acceptance remain required before a
hardware-qualified release. See [validation](docs/validation.md).

## Print your lamp

![Solo and Duo enclosure preview](hardware/enclosures/previews/hero.png)

Enclosure design **1.0-fit-prototype** is separate from firmware 0.2.1. Start
with [Print Solo](hardware/enclosures/PRINT_ORDER.md#print-solo), [Print Duo](hardware/enclosures/PRINT_ORDER.md#print-duo),
the [print order](hardware/enclosures/PRINT_ORDER.md), [BOM](hardware/enclosures/BOM.md),
[assembly guide](hardware/enclosures/docs/README.md), [USB routing](hardware/enclosures/docs/README.md#usb-routing-and-service-access),
and [editable CAD / validation](hardware/enclosures/README.md). Downloadable complete
editable source/assets and Solo/Duo print packs are prepared by the documented
packager; no release download has been published.

## Experiment and physical-check checklist

- Ordinary, unallocated sessions remain exploratory; file labels are not source
  authentication. The host CLI can create paired-block bit or fixed-color study
  bundles, then the browser loads only the assigned request. External registration
  is still required; the software Duo transport is informational only and has
  not been validated between physical boards. See the
  [study workflow](docs/study-workflow.md).
- Records are saved on the lamp until exported. Verify the export before any
  explicit clear. A failed integrity check means do not treat the trial as
  confirmatory; retain it and investigate.
- Recompute a single export with `python3 analysis/src/analyze.py trial.ndjson`;
  verify/recompute a locked bundle with its archived
  `source/analysis/src/study.py verify-bundle .` command.
- For authorized schema-2 display replay, collect a read-only trace with
  `python3 tools/collect_trace.py --output /tmp/lamp-trace.ndjson` (enter the
  admin token privately at the prompt),
  then run `python3 analysis/src/replay_display_trace.py /tmp/lamp-trace.ndjson`.
  A sequence gap fails replay rather than filling missing frames.
- Physical AP/recovery, fault retention, full-length export, interruption,
  current/temperature and calibrated optical checks remain to be performed.
  Solo is provisionally assembled and powered; final screws are pending. Duo is
  unassembled; Duo board pairing/telemetry awaits two-board physical validation. Enclosure
  availability does not imply software or physical pairing.

## Features

- 64 LEDs as one ambient light; random walk, breathing, pixel, calibration,
  RNG activity, experiment status, and versioned White-to-Color/Rainbow palette modes.
- Separate sampling, accumulation and animation clocks; bounded brightness.
- Hardware entropy only with active Wi-Fi and power saving disabled; latching
  basic health alarms. Test-only deterministic generator is never user-selectable.
- Unique WPA2 AP credentials and independent admin token, provisioned over USB.
  Optional home Wi-Fi, unique mDNS hostname and always-available recovery AP.
- Persistent settings; fixed-length baseline/control/intention trials; raw 32-bit
  word exports with schema-versioned provenance, continuous-health state,
  acquisition-fault accounting and conservative file finalization.
- Offline audit, binomial tails, Wilson intervals, CSV/raw conversion and
  exploratory control comparisons using Python's standard library.
- Responsive dark/light UI, entirely embedded in firmware.
- Optional fixed-budget eight-way color outcome sessions log every scheduled
  hit/miss/interruption separately from bit-count outcomes. See [palette modes
  and color scoring](docs/color-modes.md).
- Final-command RGB snapshots shared by RMT and API, with target/smoothed hue
  labels, frame age and explicit optical limitations.
- Guided RGB/GRB identification and seven-color user confirmation at 2% PWM;
  persistent ordering and optional per-channel gains. [Color guide](docs/color-calibration.md).
- Read-only live RNG/window/render diagnostics and a bounded RAM trace with an
  independent causality verifier. [Entropy-to-LED validation](docs/rng-validation.md).

## Quick start (Xubuntu / Ubuntu 24.04)

From the repository directory:

```bash
./tools/setup.sh
./tools/test.sh
./tools/build.sh
./tools/flash.sh
./tools/monitor.sh
```

The flashing tool builds, tests, probes the chip, asks you to check the physical
model/revision, backs up the full flash, and requires explicit overwrite confirmation.
Upgrades preserve the unchanged NVS/session partitions; export a stopped trial
before deployment. Run the flash command only when you intend to authorize writing.

After flashing, reset with the USB monitor open. Copy the unique WPA2 password
and admin token from the `onboarding` messages. Connect to `OpenMindLamp-XXXXXX`,
open **http://192.168.4.1**, and enter the token. Android's “No Internet” message
is expected; choose to stay connected. The lamp continues when the browser closes.

[Full getting started guide](docs/getting-started.md) · [Hardware](docs/hardware.md) ·
[Architecture](docs/architecture.md) · [Experiments](docs/experiments.md) ·
[Study bundle workflow](docs/study-workflow.md) · [Palette modes](docs/color-modes.md) ·
[Statistics](docs/statistics.md) · [API](docs/api.md) · [Troubleshooting](docs/troubleshooting.md)

## Analyze a downloaded trial

```bash
python3 analysis/src/analyze.py trial.ndjson
python3 analysis/src/analyze.py trial.ndjson --csv samples.csv --raw samples.bin
python3 analysis/src/analyze.py control.ndjson intention.ndjson --compare
```

Each trial is capped at 4096 words (131072 bits), with one saved trial on-device.
Export and verify it before clearing. Interrupted trials are retained, never
silently resumed or overwritten. Normal standalone lamp activity does not write
samples to flash.

## Development and release

```bash
./tools/test-web.sh         # isolated venv + Chromium/Firefox downloads
./tools/release.sh          # local release bundle, checksums and license inventory
```

Build/test tools need Internet on first setup. Once installed and dependencies
cached, firmware builds and analysis can run offline. The lamp itself never
requires Internet. No host service or shell startup change is installed.

Original software: [MIT](LICENSE). ESP-IDF and its components retain their own
licenses, including Espressif's RF binary-library terms; see
[third-party notices](THIRD_PARTY_NOTICES.md). Waveshare hardware documentation
and demo source are referenced, not relicensed or copied into this repository.
