# Open Mind Lamp

**An open-source, hardware-randomness-powered color lamp inspired by the original Psyleron Mind Lamp.**

Open Mind Lamp recreates and expands the *experience* described in Psyleron's original Mind Lamp Owner's Handbook: a light whose colors respond to the changing output of a random event generator (REG). Instead of following a preset rainbow animation, the lamp uses random data to decide when and how its colors change.

It is designed both as an everyday ambient light and as an accessible platform for people who want to examine random events, learn how they become visible patterns, and run reproducible experiments.

**No account, cloud service, or Internet connection is needed to operate the lamp.** Control it from a phone, tablet, or computer through its local browser dashboard.

[Download v0.3.0](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0) · [Owner's Manual](docs/manuals/owners-manual.md) · [Experiment & Validation Handbook](docs/manuals/experiment-validation-handbook.md) · [Build your lamp](docs/getting-started.md)

![Open Mind Lamp Solo and Duo enclosure designs](hardware/enclosures/previews/hero.png)

## Why this project exists

The original **[Psyleron Mind Lamp](https://web.archive.org/web/20250528215234/http://www.psyleron.com/lamp.html#about#about)** turned the output of a physical random event generator into changes in light and color. Inspired by research at the **[Princeton Engineering Anomalies Research (PEAR) laboratory](https://pearlab.icrl.org/index.html)**, it offered a way to explore random processes and intention-related experiments outside a laboratory setting. Psyleron described both intentional use (trying to reach a chosen color) and background use (observing the lamp during ordinary activities).

Open Mind Lamp aims to make this kind of device easier to build, understand, customize, and study with modern, readily available components. The project has five goals:

1. **Recreate the original experience.** Implement the documented *White-to-Color* and *Rainbow* behaviors with transparent, versioned algorithms.
2. **Keep it accessible.** Offer a pleasant lamp and plain-language, mobile-first controls; leave detailed settings available in Advanced view.
3. **Make the design open and repairable.** Publish the firmware, analysis tools, printable enclosures, build instructions, and source files.
4. **Make observations reproducible.** Allow users to save raw random outputs, inspect the decisions behind color changes, and replay or analyze experiments offline.
5. **Support meaningful testing.** Provide baseline, control, intention, and fixed-length color-choice protocols with recorded settings and independently checkable results.

This is an independent open-source project inspired by Psyleron's published device. It is not a Psyleron product or an official reproduction of its undisclosed circuitry and firmware.

## What can you do with it?

**Just enjoy the light.** Plug it in, select a mode, adjust brightness, and let the colors change. The lamp continues operating when you close the browser.

**Explore the patterns.** Watch the current color, recent transitions, and how the device's random output affects them. Basic controls are available in Simple view; diagnostics and tuning are in Advanced view.

**Run experiments.** Choose a target color or a planned high/low outcome, record a fixed-length session, export the data, and analyze it with the included tools. The project supports matched control/intention studies and records interrupted attempts rather than hiding them.

## Lighting modes

| Mode | What you will see |
|---|---|
| **Rainbow** | The lamp moves among eight colors, usually one neighbor at a time, based on random deviations. Larger deviations can trigger a brief white flash followed by a new color. |
| **White-to-Color** | The lamp begins white. Qualifying random deviations reveal one of eight colors in up to four stages; weaker activity can bring it back toward white. |
| **Random Color Walk** | A continuous, gently wandering color driven by the changing balance of random bits. |
| **Steady Color / Ambient** | A chosen, constant color for everyday lighting. |
| **Breathing Light** | A gentle pulse in brightness. |
| **Other modes** | Pixel tests, RNG activity visualization, calibration and fixed-budget experimental color outcomes are available in Advanced view. |

The new palette algorithms follow the behaviors documented in the original handbook while using publicly specified parameters. See [Color Modes](docs/color-modes.md) and the [detailed feature comparison](docs/original-mind-lamp-feature-parity.md).

## Original Psyleron Mind Lamp vs. Open Mind Lamp

| | Original Psyleron Mind Lamp | Open Mind Lamp |
|---|---|---|
| Random-event source | Dedicated FET-based electron-tunneling REG described in the handbook | ESP32-S3 hardware RNG, analyzed as a stream of random events |
| Lighting hardware | Four LEDs | Waveshare ESP32-S3-Matrix with 64 individually addressable LEDs, used as a diffuse light source |
| Featured behavior | White-to-Color and Rainbow | Handbook-inspired White-to-Color and Rainbow, plus additional lighting and diagnostic modes |
| Controls | Power-cycle mode selection | Browser controls from a phone, tablet, or desktop |
| Enclosure | Original manufactured lamp | Open-source 3D-printable Solo and Duo designs |
| Experiment data | Visual color feedback and handbook scoring guidance | Raw-word exports, recorded settings, offline scoring, display replay and study tools |
| Customization | Original device behavior | Published algorithms, adjustable parameters and editable source |

The original handbook does not disclose every numerical threshold or timing rule, so Open Mind Lamp uses documented open implementations rather than claiming exact firmware equivalence. For a feature-by-feature comparison, see [Original Mind Lamp Feature Parity](docs/original-mind-lamp-feature-parity.md). The primary historical sources are linked below.

## Get started

### Use an already configured lamp

1. Connect your phone or computer to the lamp's **`OpenMindLamp-XXXXXX`** Wi-Fi network using its saved device-specific password, or use its known home-network address.
2. When directly connected to the lamp's Wi-Fi, open **http://192.168.4.1/**. If your phone says the network has no Internet, choose to remain connected.
3. Enter the lamp's private admin token if requested.
4. In **Simple** view, choose a lighting mode and adjust brightness or transition smoothness. Switch to **Advanced** for diagnostics, experiments and detailed configuration.

Your lamp does not need an Internet connection for normal operation. The dashboard is served directly by the device. For screenshots and setup guidance, see the [Owner's Manual](docs/manuals/owners-manual.md).

### Connect to Home Assistant (development firmware)

Follow the [five-step Home Assistant guide](docs/home-assistant.md) for the verified
integration ZIP, installation, connection key and first lighting test. No YAML is
needed for basic setup. This optional integration requires the smart-light v1 API
in development firmware 0.3.1-dev.1 or later; it is not included in stock v0.3.0.

### Build your own

The project currently targets the **Waveshare ESP32-S3-Matrix** board and includes printable enclosures for two arrangements:

- **Solo:** one board drives the light.
- **Duo:** a measurement/light board plus a separate details/display board; physical two-board setup and testing are documented separately.

Download the [v0.3.0 release](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0) for firmware, verified print packages, manuals and SHA-256 checksums. Follow [Getting Started](docs/getting-started.md), the [Deployment Guide](docs/deployment.md) and the [Enclosure Print Order](hardware/enclosures/PRINT_ORDER.md) for the exact hardware, wiring, printing and flashing steps.

**Build from source** on a Linux development workstation with the pinned ESP-IDF environment:

```bash
./tools/setup.sh
./tools/test.sh
./tools/build.sh
```

These commands prepare, test and build the firmware; they do not flash a connected board. Follow the [deployment guide](docs/deployment.md) for a new installation or data-preserving upgrade. The `tools/flash.sh` helper is for a full installation, not an application-only upgrade.

## Experiment with the underlying randomness

The ESP32-S3 produces 32-bit hardware RNG outputs. Open Mind Lamp counts the ones and zeros in those outputs and uses their deviations to control certain lighting modes. In other words, the **hardware RNG** provides the random data, and the overall lamp serves as an **REG-based visualization and experimental system**.

A few ways to explore it:

- **Baseline:** record unattended outputs and check bit balance, runs, timing and stability.
- **Color behavior:** compare observed White-to-Color/Rainbow transitions with the published algorithm's expected distributions.
- **Target-color study:** pick a target in advance and compare fixed-budget outcomes with a control condition; a uniformly selected target color has a theoretical probability of **1 in 8** per independent choice.
- **Reproducibility:** download a raw session and independently compute statistics and reconstruct logged transitions.

The built-in recording format preserves the random words, relevant settings, and acquisition/fault accounting. Each retained on-device trial supports up to **4,096 words/attempts**; export and verify it before explicitly clearing the retained trial.

For a quick analysis of an exported recording:

```bash
python3 analysis/src/analyze.py trial.ndjson
```

For detailed study plans, randomized paired trials, null simulations and interpretations, see the [Experiment & Validation Handbook](docs/manuals/experiment-validation-handbook.md), [Study Workflow](docs/study-workflow.md), [Statistics](docs/statistics.md) and [Validation Status](docs/validation.md).

## Manuals and documentation

| Guide | Who it's for |
|---|---|
| [Owner's Manual (Markdown)](docs/manuals/owners-manual.md) · [PDF](https://github.com/meramsey/open-mind-lamp/releases/download/v0.3.0/Open_Mind_Lamp_Owners_Manual_v0.3.0.pdf) | Everyday users: mobile setup, controls, modes and examples |
| [Experiment & Validation Handbook (Markdown)](docs/manuals/experiment-validation-handbook.md) · [PDF](https://github.com/meramsey/open-mind-lamp/releases/download/v0.3.0/Open_Mind_Lamp_Experiment_Validation_Handbook_v0.3.0.pdf) | Experimenters: baseline tests, recording, scoring and controlled protocols |
| [Original Mind Lamp Comparison](docs/original-mind-lamp-feature-parity.md) | Readers interested in exactly how the implementations compare |
| [Getting Started](docs/getting-started.md) · [Deployment](docs/deployment.md) | Builders installing or updating firmware |
| [Hardware](docs/hardware.md) · [Printable Enclosures](hardware/enclosures/README.md) | Hardware assembly and 3D printing |
| [API](docs/api.md) · [Architecture](docs/architecture.md) · [RNG Validation](docs/rng-validation.md) | Developers and technical contributors |
| [Troubleshooting](docs/troubleshooting.md) · [Changelog](CHANGELOG.md) | Support and release history |

## Original Mind Lamp history and source material

For readers who want to see the original device and understand what inspired this project:

- **[Psyleron Mind Lamp — archived original product page (Wayback Machine, May 28, 2025)](https://web.archive.org/web/20250528215234/http://www.psyleron.com/lamp.html#about#about).** The original description of the REG-powered lamp, color wheel, intentional/background activities, and example games. The historical page describes Psyleron's intended use and claims in its own words.
- **[Psyleron Mind Lamp Owner's Handbook, Version 0.9 (PDF)](https://ktbtech.com/psyleron/wp-content/uploads/2015/08/mind-lamp-handbook.pdf).** Original operating instructions, White-to-Color and Rainbow modes, color scoring, and activity examples. See our [handbook-to-firmware comparison](docs/original-mind-lamp-feature-parity.md).
- **[Psyleron's December 2008 newsletter](https://psyleron.com/newsletter/public/psyleron-newsletter-2008-12.html).** A contemporary description of why the original standalone device was developed for people without statistical training or a personal computer.
- **[PEAR laboratory history](https://pearlab.icrl.org/index.html) and [publication archive](https://pearlab.icrl.org/publications.html).** Background and original research material behind Psyleron's work.

These historical sources explain the project's inspiration. Open Mind Lamp's actual hardware, software, algorithms, and recorded results are documented in this repository.

## Project status and contributing

**Current release: [v0.3.0](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0).** Solo has undergone initial physical firmware, Wi-Fi, recording-retention and visual-mode testing. Two-board Duo operation and additional long-duration, electrical, thermal and statistical characterization are documented in [Validation Status](docs/validation.md).

Contributions are welcome: hardware testing, accessible interface improvements, documentation, additional experimental tools, issue reports and reproducible datasets all help. See [Contributing](CONTRIBUTING.md) and [Security](SECURITY.md).

Open Mind Lamp is released under the [MIT license](LICENSE). See [Third-Party Notices](THIRD_PARTY_NOTICES.md) for component and manufacturer references.
