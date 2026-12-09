# Open Mind Lamp

**An offline, open-source hardware-randomness lamp and session recorder.**

Open Mind Lamp turns a Waveshare ESP32-S3-Matrix into a smooth, diffuse color source.
Its hue follows a random walk driven by the ESP32-S3 hardware RNG.
Control the lamp from a browser on its local Wi-Fi network. Lamp operation requires
no Internet connection.

The optional experiment recorder saves fixed-budget intention and matched-control
sessions for offline analysis.

## Open Mind Lamp v0.3.0

[Download v0.3.0](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0) for
firmware, verified Solo/Duo print packages, source, manuals and SHA-256 checksums.
The release uses pinned **ESP-IDF 6.1**, adds a mobile-first Simple/Advanced dashboard,
and preserves existing calibration, settings and legacy recordings. Solo testing
of its development predecessor covered startup, retention, Wi-Fi and live modes;
see [validation](docs/validation.md) for exact coverage and remaining physical checks.

### Official manuals

- **[Owner's Manual — PDF](https://github.com/meramsey/open-mind-lamp/releases/download/v0.3.0/Open_Mind_Lamp_Owners_Manual_v0.3.0.pdf)** · [Markdown](docs/manuals/owners-manual.md): phone setup, every mode/control, calibration, activities and upgrades.
- **[Experiment and Validation Handbook — PDF](https://github.com/meramsey/open-mind-lamp/releases/download/v0.3.0/Open_Mind_Lamp_Experiment_Validation_Handbook_v0.3.0.pdf)** · [Markdown](docs/manuals/experiment-validation-handbook.md): qualification, raw integrity, SDK-output characterization, replay/null models and paired pilot protocols.

## Print your lamp

![Solo and Duo enclosure preview](hardware/enclosures/previews/hero.png)

Enclosure design **1.0-fit-prototype** is separate from firmware. Start
with [Print Solo](hardware/enclosures/PRINT_ORDER.md#print-solo), [Print Duo](hardware/enclosures/PRINT_ORDER.md#print-duo),
the [print order](hardware/enclosures/PRINT_ORDER.md), [BOM](hardware/enclosures/BOM.md),
[assembly guide](hardware/enclosures/docs/README.md), [USB routing](hardware/enclosures/docs/README.md#usb-routing-and-service-access),
and [editable CAD / validation](hardware/enclosures/README.md). Use the documented
packager to create complete source and print archives, or download the three
unchanged `1.0-fit-prototype` packages from the release.

## Experiment and physical-check checklist

- For a locked bit or color study, prepare its plan/allocation with the host CLI
  and load the assigned request in the browser. Other sessions are exploratory.
  See the [study workflow](docs/study-workflow.md).
- Records are saved on the lamp until exported. Verify the export before any
  explicit clear. A failed integrity check means do not treat the trial as
  confirmatory; retain it and investigate.
- Recompute a single export with `python3 analysis/src/analyze.py trial.ndjson`;
  verify/recompute a locked bundle with its archived
  `source/analysis/src/study.py verify-bundle .` command.
- Collect and replay a read-only schema-2 display trace with
  `python3 tools/collect_trace.py --output /tmp/lamp-trace.ndjson` (enter the
  admin token privately at the prompt),
  then run `python3 analysis/src/replay_display_trace.py /tmp/lamp-trace.ndjson`.
  A sequence gap fails replay rather than filling missing frames.
- Physical networking/recovery, export recovery, optical calibration, enclosure
  fit, current/temperature and two-board Duo checks remain; see
  [validation](docs/validation.md).

## Features

- Handbook-style White-to-Color with four deviation stages, fading back to white,
  and fresh eight-way outcomes; Rainbow with thresholded neighboring steps and
  rare white-flash/direct leaps. Tune their open parameters in the browser.
- Palette transition history and offline scoring from recorded raw words, with
  exact window probabilities and seeded null simulation. See the
  [original feature comparison](docs/original-mind-lamp-feature-parity.md).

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
- Optional Duo uses one Measurement/Light board and one Details/Display board;
  status colors appear on the front matrix and numeric telemetry in the browser.
- Optional fixed-budget eight-way color outcome sessions log every scheduled
  hit/miss/interruption separately from bit-count outcomes. See [palette modes
  and color scoring](docs/color-modes.md).
- Final commanded-RGB snapshots shared by RMT and API, with target/smoothed hue
  labels and frame age.
- Guided RGB/GRB identification and seven-color user confirmation at 2% PWM;
  persistent ordering and optional per-channel gains. [Color guide](docs/color-calibration.md).
- Read-only live RNG/window/render diagnostics and a bounded RAM trace with an
  independent causality verifier. [Entropy-to-LED validation](docs/rng-validation.md).

## Quick start

For a provisioned lamp, join its Wi-Fi, open its verified local dashboard URL and
enter the private admin token. **Simple** is the default; **Advanced** retains all
numerical, diagnostic, calibration and study controls. View switching changes no
device settings. See the [phone walkthrough](docs/manuals/owners-manual.md#3-your-phone-home-screen).

For a source build on Ubuntu/Pop!_OS 24.04:

From the repository directory:

```bash
./tools/setup.sh
./tools/test.sh
./tools/build.sh
```

These commands build and test without flashing. Follow [deployment](docs/deployment.md)
for the separately authorized application-only upgrade or full-install procedure.
Identify the board and preserve/export its data before writing. The source
`tools/flash.sh` helper performs a full installation, not an application-only upgrade.

During authorized initial onboarding, privately retain the unique WPA2 password
and admin token from the USB messages. Connect to `OpenMindLamp-XXXXXX`,
open **http://192.168.4.1**, and enter the token. Android's “No Internet” message
is expected; choose to stay connected. The lamp continues when the browser closes.

[Full getting started guide](docs/getting-started.md) · [Hardware](docs/hardware.md) ·
[Architecture](docs/architecture.md) · [Experiments](docs/experiments.md) ·
[Study bundle workflow](docs/study-workflow.md) · [Palette modes](docs/color-modes.md) ·
[Statistics](docs/statistics.md) · [API](docs/api.md) · [Troubleshooting](docs/troubleshooting.md) ·
[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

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
cached, firmware builds and analysis can run offline. The lamp itself runs without
Internet.

Software license: [MIT](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md)
for component and manufacturer references.
