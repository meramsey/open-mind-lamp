# Open Mind Lamp Experiment and Validation Handbook v0.3.1-dev.2

**Reproducible qualification, SDK-output characterization, algorithm verification and pilot study procedures.**

![The acquisition, health, algorithm, LED-command and independent-audit layers.](assets/data-pipeline.svg)

Open Mind Lamp contributors · Development software edition 0.3.1-dev.2<br>
Read with the [Owner's Manual](owners-manual.md). All example protocols below are prospective procedures or explicitly synthetic software rehearsals—not invented experimental results.

<!-- TOC -->
## Contents

- [1. Separate four different questions](#1-separate-four-different-questions)
- [2. Workspace, versions and integrity](#2-workspace-versions-and-integrity)
- [3. Hardware qualification before unattended work](#3-hardware-qualification-before-unattended-work)
- [4. RNG characterization: what is being sampled](#4-rng-characterization-what-is-being-sampled)
- [5. External randomness tools and entropy claims](#5-external-randomness-tools-and-entropy-claims)
- [6. Protocol A — unattended SDK-output baseline](#6-protocol-a-unattended-sdk-output-baseline)
- [7. Algorithm verification and null models](#7-algorithm-verification-and-null-models)
- [8. Protocol B — palette null-distribution validation](#8-protocol-b-palette-null-distribution-validation)
- [9. Intention/control design principles](#9-intentioncontrol-design-principles)
- [10. Protocol C — randomized paired red-target pilot](#10-protocol-c-randomized-paired-red-target-pilot)
- [11. Power, uncertainty and multiplicity](#11-power-uncertainty-and-multiplicity)
- [12. Reusable record and result templates](#12-reusable-record-and-result-templates)
- [13. References and scope of the tools](#13-references-and-scope-of-the-tools)
<!-- /TOC -->

## 1. Separate four different questions

In this development candidate, smart-home alerts and quiet hours operate after the
ambient renderer. Locked studies require both disabled. Exploratory recordings made
with either enabled include bounded `visual_output` intervals and remain descriptive;
do not treat them as unchanged locked-study trials. The full diagnostic trace adds
underlying/effective frames for independent output-layer replay. See
[smart-light audit semantics](../smart-light-api.md#recording-and-independent-replay).

| Question | Evidence needed | What does not answer it |
|---|---|---|
| Does the apparatus operate safely and retain data? | Power/temperature, reset/communication logs, exact export/backup comparisons | A passing random-number test |
| What properties do the sampled SDK outputs exhibit? | Complete raw words, timing/fault accounting, preselected statistical diagnostics | A smooth-looking color animation |
| Does the implementation follow its algorithm? | Versioned deterministic replay and independent reference calculations | A pleasing distribution of observed colors |
| Is there a reproducible intention/control difference? | Prospective design, randomized paired allocation, complete attempts, effect/uncertainty and replication | One unusual sequence, a small p-value chosen after inspection, or a source label |

Keep these questions and datasets separate. Diagnostics are labeled `experimental_record:false`; they are not silently promoted to locked experimental sessions. The SDK output is not an exposed analog measurement of the underlying noise source. The [engineering parity matrix](../original-mind-lamp-feature-parity.md) documents where the original Psyleron behavior is known and where open parameters were chosen.

### What was actually verified before this release

The dev.6 predecessor was exercised on a Solo: startup, existing Wi-Fi/calibration preservation, byte-identical legacy recording export, RNG/LED progress and bounded mode/dashboard operation. Observed main/HTTP stack minima were 6,600/4,772 bytes. Early USB reconnects had an unresolved cause; later bounded observations were stable. These are engineering observations, not intention-study outcomes or comprehensive thermal/RF qualification.

The official 0.3.0 image is rebuilt from the release source and includes the new mobile dashboard. Automated results and current physical limits belong in [validation status](../validation.md) and the release build manifest. Neither official release preparation nor manual examples authorize operating someone else's lamp.

## 2. Workspace, versions and integrity

Examples use Bash and Python 3.12 on a development host. Use the tagged release sources, not an arbitrary later working tree. Establish a new private directory for each run; keep original files immutable and write derived results elsewhere.

```sh
umask 077
mkdir -p study-work/run-001
set -o noclobber
python3 analysis/src/analyze.py --help
python3 analysis/src/study.py --help
python3 tools/collect_trace.py --help
python3 analysis/src/characterize_trace.py --help
```

Record the source commit/tag, firmware version, application SHA-256, SDK version, analysis-tool hashes, hardware identity/markings, calibration, complete settings and apparatus configuration. A clean source archive is part of each locked bundle. Do not record credentials in the apparatus or ledger.

Hash each acquired original and keep a second copy before deleting an on-device record:

```sh
sha256sum study-work/run-001/trial.ndjson \
  > study-work/run-001/trial.ndjson.sha256
sha256sum -c study-work/run-001/trial.ndjson.sha256
```

Hashes prove equality relative to a trusted copy. They do not independently prove acquisition origin, time, participant behavior or external preregistration. Keep a trusted external copy of the initial plan/allocation commitment if tampering is part of the threat model.

### Preserve failures, not just successful files

Retain connection errors, gap records, absent sessions, parser failures, calibration changes and deviations. Never fill missing words, relabel a failed run as a fresh success, repeat a slot until it is favorable, or delete an inconvenient record. An incomplete export may still be valuable diagnostic evidence even when it is ineligible for inference.

The collector creates files exclusively, uses owner-only permissions and flushes/fsyncs records. A process crash may leave no `collector_end`; that is an incomplete run, not a successful empty tail. Shell redirection normally overwrites files, which is why the examples enable `noclobber` and use new output names.

## 3. Hardware qualification before unattended work

### A. Power, enclosure and temperature

Use a stable regulated 5 V source and a known data cable. Record the source rating and measurements at the board under colored and white output with radio traffic active. Use a USB power meter/current probe and a suitably placed temperature sensor; these are additional instruments, not built-in lamp measurements.

Keep the brightness, gains, diffuser, enclosure geometry, room temperature and probe placement fixed for a qualification series. Record actual observations rather than generic safe limits. The firmware has a brightness ceiling but no temperature sensor or thermal shutdown. Stop for overheating, odor, brownouts, repeated USB disconnects or unstable operation.

Test ventilation and mechanical fit separately: board pressure, screw clearance, shade joint, cable bend radius and access to BOOT/RESET. Do not perform an interruption test on the only copy of a valued recording.

### B. Startup, Wi-Fi and storage

1. Verify the intended board and firmware, no active trial/calibration, and a private full-flash backup.
2. Export the retained trial twice and compare size/SHA-256. Verify settings and confirmed channel order.
3. With explicit permission for a reboot, restart normally and repeat the export comparison. No trial should silently resume.
4. On a separately authorized sacrificial test trial, test interrupted power and recovery; retain the incomplete file and failure ledger. Do not generalize this to arbitrary flash corruption.
5. Check AP access and home-network access independently. Simulate a router outage only in an approved test environment; do not clear Wi-Fi credentials merely to test reconnection.
6. Observe boot identity, uptime, heap, RNG progress, LED command frames and stack minima with a browser open and closed. Document host USB events separately from application panics.

Local HTTP, mDNS, Docker routes, phone cellular fallback and serial control lines are distinct failure sources. Investigate before attributing every disconnection to firmware. The main task uses 9,216 bytes; HTTP uses 8,192. Stack minima are in bytes and cover only paths exercised so far; [target budget](../stack-budget.md) explains the compiler gate and allowances.

### C. Commands versus physical output

Use guided RGB/GRB confirmation to establish wiring, then inspect commanded RGB, driver/wire bytes, frame ID and transmission success. A correct RMT return code does not prove a pixel emitted the intended spectrum. For optical timing or color, add a calibrated photodiode/camera/colorimeter, document its sampling/response/calibration, and synchronize clocks using an observed event—not an assumed zero-latency browser timestamp.

At low brightness, compare red/green/blue/white and intermediate colors. Keep input words separate from rendered frames: increasing frame rate must not create additional experimental observations. Record both logical decision time and optical transition criterion when measuring a fade.

## 4. RNG characterization: what is being sampled

The production source is `esp32s3-hwrng-rf-no-sleep`. Under the Espressif contract, RF activity is needed for the intended entropy behavior; the application checks AP/STA mode and disabled power saving before accepting acquisition. Each stored word is an unmodified 32-bit SDK result, not a direct probe of electron tunneling, ADC voltage or raw physical entropy [R1].

The built-in latching health monitor looks for a run of 64 identical bits and an imbalance outside 384–640 ones in a 1024-bit window. It is a gross-failure monitor with explicitly versioned state. It is not an implementation or certification of the SP 800-90B health-test requirements. Test state persists during ordinary operation and is represented in schema-2 recording provenance.

### Read-only host capture beyond the recording limit

Firmware trials retain at most 4,096 words/attempts and one saved trial. The read-only diagnostic collector can observe a longer live SDK-output stream without clearing that trial. Its RAM ring holds only **64 events**, including frames and commits as well as samples.

At defaults, 20 samples/s plus about 30 frames/s and commit events leave roughly a second of ring history. At 100 samples/s and 60 frames/s, the margin is much smaller. A nominal 0.1-second poll does not guarantee delivery: transport, disk fsync and host scheduling can overrun the ring. Every gap must remain visible.

The collector supports **1–3600 seconds per file**, intervals **0.05–0.5 seconds**, and bounded retries. It does not automatically roll files forever. Separate captures have separate checkpoints and possible unobserved intervals between them; do not concatenate them into a falsely continuous bitstream. The characterizer caps input at 512 MiB and loads it for independent replay. Prefer five-minute blocks on memory-limited hosts; long, high-rate trace files can require several gigabytes of RAM.

### Descriptive quantities

For N words, there are B = 32N bits. Let O be the number of one-bits:

<div class="equation">One fraction = O / B<br>Net bits = 2O − B<br>IID fair-bit reference z = (O − B/2) / √(B/4)</div>

The supplied `characterize_trace.py` reports exact counts, LSB-first bit run lengths, lag-one correlations of bits, words and word-popcounts, and nonoverlapping block counts. A constant sequence has undefined correlation, reported as null rather than a fabricated zero. Timing summaries use device timestamps, not assumed sample-rate spacing.

Inspect fixed time/word blocks prospectively for drift, run clustering, sample-rate changes, supply/network changes and error bursts. Lag-one correlation alone does not detect every dependence; choose further lags, spectra or change-point methods before inspecting the data and adjust for the resulting family of tests. Do not select the most unusual interval and treat it as a preplanned endpoint.

The characterizer first runs the independent collector replay. It refuses contiguous raw export/statistics for gaps, boot boundaries, setting/reset changes, rejected acquisitions, reported missed slots or health failures. Its failure report retains accounting; keep the original input for diagnosis. Recovered transport retries without event loss are separately counted. Exported little-endian words and ASCII LSB-first bits are derived copies, never replacements for the original trace.

## 5. External randomness tools and entropy claims

### NIST SP 800-22

SP 800-22 describes a battery of statistical tests for binary sequences, with test-specific input-length and parameter requirements [R2]. Some tests require around a million bits per sequence and multiple independent sequences; the on-device 4,096-word cap provides only 131,072 bits. A five-minute default-rate host trace supplies approximately 192,000 bits if acquisition is complete, not enough for every test.

For an external suite:

1. Specify the suite version, test set, sequence lengths, significance level and conversion format before capture.
2. Verify the original trace and derive bits without padding, repeating or deleting data. Our ASCII bit file is chronological, LSB-first within each SDK word; the binary file stores uint32 values little-endian. Verify the external tool's convention rather than assuming it.
3. Use only tests whose minimum length and parameter requirements are met. Do not turn an “insufficient data” result into a pass.
4. Report individual p-values, the number of eligible sequences, pass proportions and any suite-level uniformity assessment. A single low p-value is expected occasionally across many tests; a single high p-value is not proof of randomness.
5. Retain rejected/faulted runs and the input-selection rule. Preselect a fresh replication dataset for any suspicious result.

NIST's suite is external, not bundled or silently executed by Open Mind Lamp. Follow the maintained distribution's documented interface for the exact version you install; no unverified external executable flags are assumed here. Archive its command line/configuration and version alongside the derived-input checksum. NIST notes limits on using a statistical suite as a cryptographic assessment; check the current publication status and guidance at the cited page.

### SP 800-90B concepts

SP 800-90B addresses entropy sources, noise-source modeling, conditioning, restart behavior, health tests and min-entropy estimation [R3]. Its IID and non-IID estimators do not transform an undocumented conditioned SDK stream into a validated measurement of the underlying noise source. Open Mind Lamp does not expose the raw source samples or restart dataset required to claim physical-source certification.

Use these concepts to improve an apparatus description and identify missing evidence: operating conditions, environmental dependence, health-test calibration, conditioning and failure behavior. Do not claim “90B compliant,” a physical min-entropy rate, cryptographic suitability or a raw tunneling measurement based on these lamp exports alone.

PractRand and TestU01 are useful external statistical tools for additional perspectives [R4, R5]. Their adapters, input conventions, data-volume requirements and test families must be documented. The project does not supply a cryptographic certification pipeline or hide external test failures.

## 6. Protocol A — unattended SDK-output baseline

**Purpose:** characterize acquisition/timing stability and descriptive bit behavior without modifying a retained recording. **Type:** diagnostic apparatus study, not an intention trial. **Primary duration:** five minutes. **Supported by:** existing read-only HTTP trace plus the host characterizer.

### Predeclare and prepare

Use a qualified Solo, no active experiment/calibration, Free Color Walk, fixed saved settings and a stable supply. Record the actual settings/calibration and environment. Choose a fixed duration, block size and failure rules before acquisition. Do not change brightness, mode, router or sampling settings during the run.

Use your verified local URL; the following prompts do not reveal the admin token:

```sh
umask 077
mkdir -p study-work/baseline-001
read -r -p 'Verified lamp URL: ' LAMP_URL
python3 tools/collect_trace.py --url "$LAMP_URL" \
  --seconds 300 --interval 0.1 --retries 3 \
  --output study-work/baseline-001/trace.ndjson
python3 analysis/src/replay_display_trace.py \
  study-work/baseline-001/trace.ndjson \
  --output study-work/baseline-001/replay.json
python3 analysis/src/characterize_trace.py \
  study-work/baseline-001/trace.ndjson \
  --output study-work/baseline-001/characterization.json \
  --block-words 256 \
  --raw study-work/baseline-001/words.u32le \
  --bits study-work/baseline-001/bits-lsb.txt
sha256sum study-work/baseline-001/* \
  > study-work/baseline-001-inputs.sha256
```

After the private token prompt, capture proceeds unattended. Run the replay and characterizer even when capture returns a nonzero gap result; do not use an unqualified `set -e` wrapper that discards failure analysis. The replay may refuse exact reconstruction, and the characterizer may return exit status 2 with an accounting report and no raw exports. That is a retained failure, not a reason to delete the run.

### Review and replicate

Verify the input SHA, sample count, elapsed timestamps, block counts, gaps/retries, rejected reads, missed slots and health status. Record the expected nominal count separately from the observed count; initial checkpoint timing and jitter mean nominal duration × sample rate is not a substitute for counting actual samples.

For a longer single observation, `--seconds 3600` is supported if the host has sufficient memory/disk and no gaps. A fixed series of separately numbered captures can study day-to-day stability, but their boundaries remain separate. Do not merge across resets or remove faulted blocks to produce a prettier histogram. Long-duration, lossless physical-source acquisition beyond this diagnostic interface is not implemented in firmware.

Use additional instrumentation for temperature, power and optical response. This protocol does not measure those quantities or establish an intention effect.

## 7. Algorithm verification and null models

The palette algorithm is `window-deviation-palette-v2`. At defaults, windows contain 16 healthy accepted words; the first threshold is 48 net bits, stage increments 16, leap threshold 96 and white hold 16 accepted words. Color-selection words are independent of deviation windows and explicitly consumed by the state machine.

![Palette-index direction, threshold hold and the separate leap destination.](assets/palette-wheel.svg)

### Measurements that belong in a palette audit

- White-to-Color: selections by label, stage advances/retreats, maximum stage, complete activations counted once per excursion, returns to white and censored unfinished waits.
- Rainbow: clockwise/counterclockwise steps, unwrapped adjacent displacement, white holds, leaps, destination labels and dwell intervals.
- Both: full eight-label distribution, accepted-word budget, configuration/version, reset/boot/checkpoint state and acquisition faults.
- Rendering: target versus commanded hue/saturation, actual frame timestamps, transmitted RGB and failures. Optical transition/dwell measurements require a sensor/camera with a declared threshold.

Do not use frames as independent color outcomes. Rainbow positions and dwell times are correlated; leaps are not adjacent steps. White-to-Color selections and complete activations are different denominators. Unfinished waits are right-censored, not zero-duration successes.

### Replay before testing distributions

`replay_display_trace.py` checks every declared checkpoint, sequence range, gap, boot segment and final cursor. It independently recomputes raw-word-to-state-to-frame behavior. A missing event fails exact replay rather than being interpolated.

`analyze.py` reconstructs palette scores from complete schema-2 session exports. The `palette_score` section contains state and transition accounting. Mode-7 selection and activation statistics are kept separate, with an explicit uniform-independent-label assumption.

The standalone Monte Carlo CLI starts at a fresh palette and a **fresh health run/window**, retaining simulated health failures rather than resampling them. An arbitrary live trace begins at its real checkpoint and may have a different continuous health phase. Therefore the CLI's distributions are a software null reference—not automatically an exact conditional p-value for every live segment. Exact matching to arbitrary live initial health state is not exposed by this CLI; record this limitation rather than inventing a reset or missing state.

## 8. Protocol B — palette null-distribution validation

**Purpose:** verify implementation and characterize the published null model for modes 7 and 8. **Type:** software validation first, optional separately labeled hardware observations. **No intention condition.**

### Stage 1: a completely offline, ready-to-run reference

```sh
umask 077
mkdir -p study-work/palette-null
python3 -m unittest discover -s analysis/tests \
  -p test_palette_dynamics.py -v
python3 analysis/src/palette_dynamics.py --mode 7 \
  --words 4096 --repetitions 256 --seed 2026120907 \
  > study-work/palette-null/mode-7.synthetic.json
python3 analysis/src/palette_dynamics.py --mode 8 \
  --words 4096 --repetitions 256 --seed 2026120908 \
  > study-work/palette-null/mode-8.synthetic.json
sha256sum study-work/palette-null/*.json \
  > study-work/palette-null/outputs.sha256
```

The tests compare the real C++ state machine with the independent Python implementation and cover all labels, boundaries, stages, retreat, wraps, leaps and rendering independence. The simulations use a documented SplitMix64 stream only on the host; they never inject a deterministic generator into the physical acquisition path.

The output contains the seed, parameters, per-repetition outcomes, distributions, health failures and accepted-sample time basis. Repeating the same command with the same version and seed must produce identical JSON. Choose repetitions prospectively: 256 provides only a coarse tail estimate. The CLI bounds work to ten million word-repetitions and does not estimate extremely small tail probabilities reliably.

### Stage 2: optional hardware comparison

After qualification and explicit operation permission, select mode 7 or 8 with fixed parameters **before** capture. Keep the original retained trial intact if using read-only traces:

```sh
python3 tools/collect_trace.py --url "$LAMP_URL" \
  --seconds 120 --interval 0.1 \
  --output study-work/palette-null/mode-7-live.ndjson
python3 analysis/src/replay_display_trace.py \
  study-work/palette-null/mode-7-live.ndjson \
  --output study-work/palette-null/mode-7-replay.json
```

Use a new filename after selecting mode 8. Do not change mode within either capture. The exact replay uses the observed checkpoint; report gaps as failures. This checks causal implementation, not a fresh-start statistical distribution.

For a preplanned distribution study, acquire a fixed series of separately started baseline sessions in each mode, up to 4,096 words each. Starting a trial initializes its palette/walk state; its header still carries the real continuous health state. Export and verify each trial before an explicitly approved clear. Automated destructive rotation/clearing of retained trials is not implemented by the host collector. Keep all runs, faults and censored waits, including runs with no activations.

Analyze each unchanged export:

```sh
python3 analysis/src/analyze.py mode-7-session-001.ndjson \
  > study-work/palette-null/session-001-analysis.json
```

Compare the predeclared statistics with the model's corresponding distributions only after checking matching parameters, budgets and initial-state assumptions. If using a Monte Carlo tail estimate with a matched exchangeable model, report `(1 + outcomes at least as extreme)/(R + 1)`, R and Monte Carlo uncertainty; do not use a zero count to claim p = 0. For unmodeled initial-state/physical differences, present a descriptive comparison, not a calibrated inferential p-value.

### Sampling and rendering comparisons

Preselect a small factorial design, for example two sample rates and two rendering rates, with equal accepted-word budgets and randomized order. Record every configuration change between runs. Per-word algorithm transitions should replay identically under the same words/parameters; wall-clock durations change with sample rate and timing faults. Rendering rate/smoothing can change optical appearance without changing sample-driven transitions. A camera measurement and the command trace answer different questions.

## 9. Intention/control design principles

State one primary hypothesis and endpoint before collection. Avoid changing a target, direction, sample budget, exclusion rule or sidedness after viewing the lamp. A predeclared “more red in intention than control” question differs from “more red than 1/8 in this one session.”

Use matched pairs to control slowly varying conditions: one intention and one control session per block, randomized order, consistent apparatus, posture, duration and inter-session pause. For bit studies, preallocate balanced high/low directions; for color studies, the legacy bit-direction field is uniformly high for format compatibility and is not analyzed as the color target.

Randomization reduces order confounding but does not remove all carryover, participant expectancy, radio/movement, temperature or selection effects. The current dashboard reveals assigned conditions to the operator; it is not a double-blind platform. Use an external, documented masking procedure if your research question requires one. An opaque optical screen must be separated from the lamp and preserve ventilation.

![Plan and apparatus, randomized matched pairs, complete attempt ledger and paired analysis.](assets/paired-study.svg)

### Endpoint definitions

For bit study session i, define its direction-adjusted score:

<div class="equation">Sᵢ = dᵢ (onesᵢ / bitsᵢ − 0.5), with d = +1 for high and −1 for low.<br>For pair j: Dⱼ = S(intention,j) − S(control,j).</div>

For fixed-color session i with M scheduled choices and H target hits, the complete-case score is `H/M − 1/8`; pair differences compare intention with control. Faulted or incomplete schedules are not made complete by removing missed choices. This endpoint uses mode 9—not all White-to-Color activations or Rainbow frames.

The primary experimental unit is the matched session pair, not each bit, frame or participant utterance. Pooling all bits across conditions discards blocking and can create pseudoreplication. The supplied bundle verifier performs the planned paired analysis.

## 10. Protocol C — randomized paired red-target pilot

**Purpose:** a reproducible pilot of the workflow and a prospective red-hit difference. It is not a claim that intention changes randomness. **Design:** six matched pairs, one intention and one control session per pair; randomized order; fixed red target, index 0; mode 9; 32 choices × 8 attempts = 256 attempts per session.

At defaults this is roughly 12.8 seconds of fault-free scheduled acquisition per session, plus a minimum 30-second pause and export/verification time. Across twelve sessions there are 384 scheduled scored choices—not 3,072 independent color outcomes. Establish the assigned attention/control instruction before the short recording interval. Preserve every scheduled slot and failure.

### Prepare an actual apparatus record

```sh
umask 077
mkdir -p study-work/red-pilot
cp examples/manuals/red-target-apparatus.template.json \
  study-work/red-pilot/apparatus.json
```

Edit that copy using actual observations. Replace every `REPLACE:` field and the template `record_type`; record the actual firmware version and saved/calibrated settings, including mode 9. Do not pretend that default RGB/GRB or gain values have been physically confirmed. Keep unknown measurements explicitly unknown rather than inventing them. The preparation tool refuses unedited template metadata unless the explicit `--software-example` rehearsal flag is used.

```sh
python3 examples/manuals/prepare_red_pilot.py \
  --apparatus study-work/red-pilot/apparatus.json \
  --output study-work/red-pilot/plan.json
python3 analysis/src/study.py validate study-work/red-pilot/plan.json
python3 analysis/src/study.py power study-work/red-pilot/plan.json \
  > study-work/red-pilot/power-review.json
python3 analysis/src/study.py init-bundle study-work/red-pilot/plan.json \
  --apparatus study-work/red-pilot/apparatus.json \
  --directory study-work/red-pilot/bundle
```

The template declares a minimum effect of 0.05 hit-fraction difference and a target power of 0.8, with illustrative 2% missing and 2% fault rates. These are **planning inputs**, not measured rates or a promise that the six-pair pilot meets the power target. The tool computes model-based planning output. Review and revise the design before any acquisition if those assumptions are not justified. A pilot remains inferentially ineligible for a confirmatory claim even if its numerical p-value is small.

For a software-only rehearsal, use a separate directory and explicitly permit the unchanged template:

```sh
mkdir -p study-work/red-rehearsal
python3 examples/manuals/prepare_red_pilot.py \
  --apparatus examples/manuals/red-target-apparatus.template.json \
  --output study-work/red-rehearsal/plan.json --software-example
python3 analysis/src/study.py validate study-work/red-rehearsal/plan.json
```

This creates no observations and accesses no lamp. Do not relabel rehearsal artifacts as physical data.

### Run exactly the assigned slot

The actual bundle creates independent, committed allocation using a fresh seed. Protect future allocation details if concealment is part of the plan. For each scheduled slot, in order:

```sh
python3 analysis/src/study.py record study-work/red-pilot/bundle \
  --slot B0001-S1 --state started
python3 analysis/src/study.py api-request study-work/red-pilot/bundle \
  --slot B0001-S1
```

Load `bundle/requests/B0001-S1.json` through the dashboard's Advanced experiment controls. Confirm the actual device settings match the locked apparatus. Start once, follow the prewritten instruction for that assigned condition, and do not outcome-stop. After the fixed attempt budget ends, download the raw export and independently inspect its integrity.

```sh
python3 analysis/src/analyze.py exported-session.ndjson
python3 analysis/src/study.py record study-work/red-pilot/bundle \
  --slot B0001-S1 --state completed --export exported-session.ndjson
```

Only after the export and bundle copy are verified may an operator explicitly clear that retained trial for the next slot. Repeat the assigned workflow through B0006-S2. `api-request` is idempotent: re-running it returns the same saved request, not a newly allocated outcome opportunity.

If a slot fails, use its actual state and retain any export:

```sh
python3 analysis/src/study.py record study-work/red-pilot/bundle \
  --slot B0001-S2 --state failed --export failed-session.ndjson \
  --note 'Describe the observed failure without credentials'
```

Other ledger states include `aborted`, `missing`, `excluded` and `deviation`. Do not use this example failure command on a successful slot merely to demonstrate the syntax. A missing slot without an export is recorded with `--state missing` and a reason in `--note`.

### Verify with the archived analysis

```sh
python3 study-work/red-pilot/bundle/source/analysis/src/study.py verify-bundle \
  study-work/red-pilot/bundle \
  --output study-work/red-pilot/results.json
```

The report separates structural verification from inferential eligibility. Pilot status, missing/faulted/excluded slots, synthetic data, unverified provenance or incomplete records are not silently erased. Under the current all-complete policy, a failed slot prevents the intended complete-case confirmatory analysis; replacements are not supported.

## 11. Power, uncertainty and multiplicity

The locked-study implementation supports at most **12 matched pairs**, with all sign flips enumerated. For a one-sided exact test with m untied pairs, the smallest attainable p-value is no smaller than `1/2ᵐ`; two-sided resolution is coarser. Choose a design capable of reaching its predeclared alpha before collecting data.

The planner uses a seeded Monte Carlo model of the implemented paired analysis, including continuous production health state and declared missing/fault/exclusion rates. Confirmatory plans require external registration and the lower Wilson bound on simulated power to meet the chosen target [R8]. Simulated power is conditional on the assumed effect/failure model; it is not an observed success rate or an empirical guarantee.

Useful offline sensitivity analysis:

```sh
python3 analysis/src/study.py simulate study-work/red-pilot/plan.json \
  --replicates 100 \
  --seed 8888888888888888888888888888888888888888888888888888888888888888 \
  --missing-rate 0.02 --fault-rate 0.02 --exclusion-rate 0 \
  > study-work/red-pilot/sensitivity.synthetic.json
```

Study simulation and allocation seeds use 64 hexadecimal characters; the separate palette-null CLI takes an integer seed. Simulation outputs are labeled synthetic and must never enter the device-acquisition ledger as trials. The study simulator permits 100–100,000 repetitions but caps work at twenty million generated bits. This example uses 100 repetitions and 256 words per session to fit that cap; its power estimate is coarse. Do not silently shrink a planned real study to fit a computational limit: use a validated external planning calculation or document the unsupported larger design.

Report the paired mean difference and its units, not just a p-value. The project provides a paired-t 95% interval as a supplementary approximation, with published small-df critical values and a documented large-df expansion. With fewer than two complete blocks, it is not estimable. The exact sign-flip randomization test is the design-based primary calculation [R9]. Correlated time series or different sampling designs need corresponding analyses; do not retrofit the paired tool to unrelated observations.

The implemented locked plan has one primary endpoint and `none_single_primary_outcome` multiplicity policy. If you want several primary colors, directions, windows or subgroups, use a prospectively specified external familywise/FDR plan and appropriate tooling; this release does not implement arbitrary multiprimary study plans. Holm/Bonferroni and Benjamini–Hochberg procedures answer different error-control questions [R6]. Secondary palette plots are exploratory unless prospectively incorporated in a supported design.

A nonsignificant pilot does not prove no effect, and a significant pilot does not establish causation. Report confidence/uncertainty, all failures and the planning assumptions. Replicate with an independent allocation, frozen analysis and new data rather than repeatedly reanalyzing the same favorable subset [R7].

## 12. Reusable record and result templates

Copy these headings into a new plain-text/Markdown run record; leave unmeasured entries explicitly unmeasured.

| Field | Entry to record |
|---|---|
| Protocol ID/version and registration | Frozen identifier, timestamp evidence and external reference if applicable |
| Purpose / primary endpoint | Qualification, characterization, algorithm test or paired study; one predeclared outcome |
| Apparatus | Board/revision, firmware/source/hash, supply/cable, enclosure/diffuser, calibration/settings |
| Environment | Room/viewing conditions, instrument calibration, operator/participant coding |
| Allocation | Method, seed commitment, concealment and matched-pair order |
| Budget | Words/attempts/choices, pairs, pauses and stopping rule |
| Failures policy | Missing, rejected, faulty, aborted, excluded and deviations; replacement rule |
| Raw inventory | Original file names, sizes, hashes, backup location and custody |
| Analysis | Archived code/hash, tool versions, exact commands, assumptions and multiplicity |
| Results | Planned/attempted/completed counts, failures, effect, interval, p-value and MC error where used |
| Interpretation | Eligibility status, model limitations, discrepancies and independent replication plan |

### Minimum completion table

For every planned slot list: pair/slot ID, assigned condition/direction/target, started status, export hash, observed count, acquisition/health/finalization flags, completed/failed/aborted/missing state and deviation note. An empty slot remains a row. Use the actual ledger as authority; the table is a readable summary, not a replacement.

### Replication checklist

Freeze the protocol and code first; distinguish a close replication from a deliberate variation. Independently qualify hardware and optical/power conditions. Use new allocation and acquisition data. Preserve all attempts. Compare effects and intervals as well as tail probabilities, and report methodological differences. Do not pool pilot and confirmatory data after seeing the results unless the pooling rule was prospective.

## 13. References and scope of the tools

- **R1. Espressif, ESP-IDF 6.1 ESP32-S3 Random Number Generation.** RF/source conditions and SDK API semantics: [official documentation](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html).
- **R2. NIST SP 800-22 Rev. 1a (2010), A Statistical Test Suite for Random and Pseudorandom Number Generators for Cryptographic Applications.** Test requirements, interpretation and current status: [NIST publication page](https://csrc.nist.gov/pubs/sp/800/22/r1/upd1/final).
- **R3. NIST SP 800-90B (2018), Recommendation for the Entropy Sources Used for Random Bit Generation.** Noise-source, conditioning, restart and health-test concepts: [NIST publication page](https://csrc.nist.gov/pubs/sp/800/90/b/final).
- **R4. PractRand project.** External empirical tests and input documentation: [project site](https://pracrand.sourceforge.net/).
- **R5. L'Ecuyer and Simard (2007), TestU01: A C Library for Empirical Testing of Random Number Generators.** [DOI:10.1145/1268776.1268777](https://doi.org/10.1145/1268776.1268777).
- **R6. Benjamini and Hochberg (1995), Controlling the False Discovery Rate.** [DOI:10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x). Multiplicity requires a declared family; the current locked CLI supports a single primary endpoint.
- **R7. Wasserstein and Lazar (2016), The ASA's Statement on p-Values: Context, Process, and Purpose.** [DOI:10.1080/00031305.2016.1154108](https://doi.org/10.1080/00031305.2016.1154108).
- **R8. Wilson (1927), Probable Inference, the Law of Succession, and Statistical Inference.** [DOI:10.1080/01621459.1927.10502953](https://doi.org/10.1080/01621459.1927.10502953).
- **R9. Ernst (2004), Permutation Methods: A Basis for Exact Inference.** Statistical Science 19(4), 676–685. [DOI:10.1214/088342304000000396](https://doi.org/10.1214/088342304000000396).

Project references: [statistics](../statistics.md), [experiments](../experiments.md), [study workflow](../study-workflow.md), [RNG validation](../rng-validation.md), [API](../api.md), [hardware](../hardware.md), [stack budget](../stack-budget.md) and [original feature comparison](../original-mind-lamp-feature-parity.md). Source code and test fixtures, not illustrative screenshots, define executable behavior.

[R1]: https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html
[R2]: https://csrc.nist.gov/pubs/sp/800/22/r1/upd1/final
[R3]: https://csrc.nist.gov/pubs/sp/800/90/b/final
[R4]: https://pracrand.sourceforge.net/
[R5]: https://doi.org/10.1145/1268776.1268777
[R6]: https://doi.org/10.1111/j.2517-6161.1995.tb02031.x
[R7]: https://doi.org/10.1080/00031305.2016.1154108
[R8]: https://doi.org/10.1080/01621459.1927.10502953
[R9]: https://doi.org/10.1214/088342304000000396
