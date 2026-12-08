# Validation and release record

## Completed on the development host / initial deployment

- Official Waveshare schematic/demo inspected; matrix-specific constants
  established before driver selection. Artifact hashes in third-party notices.
- USB `303a:1001`, `/dev/ttyACM0`, read/write permission verified.
- Read-only esptool probe: ESP32-S3 silicon v0.2, 4 MB flash, 2 MB embedded PSRAM,
  40 MHz crystal, native USB Serial/JTAG.
- Complete 4194304-byte existing-firmware backup saved privately in `backups/`,
  with SHA-256; excluded from Git and release bundles.
- Pinned ESP-IDF 6.1 installed through supported installer and firmware built.
  No PSRAM required. 0.1.0 was approximately 881 KB; 0.2.0 remains within the same
  application partition with approximately 71% free.
- Native C++ invariants passed with UndefinedBehaviorSanitizer: hue wrapping,
  frame-independent smoothing/targets, raw bit accounting, brightness cap,
  deterministic repeatability and health-alarm behavior over 100000 words.
- The original eight-test Python analysis suite passed at the 0.2.1 checkpoint;
  the continuation has a separate expanded suite, recorded below.
- The initial Chromium and Firefox integration workflows passed at 390 px and 1280 px:
  login, dashboard, theme, settings, experiment start/locking/stop, download,
  clear and logout; no external requests or JS errors. Device API was mocked.
- Shell scripts checked by ShellCheck. Local build and candidate packaging are
  automated; SPDX inventory, upstream notices and artifact checksums are included.
- Subsequent authorized 0.1.0 flash succeeded, write hashes were verified and boot
  logs showed the application/AP/DHCP startup. The user reports a working dashboard
  and a screen/LED color mismatch. Model is user-confirmed; PCB revision is
  unmarked/unknown, not a confirmed numbered revision.
- 0.2.0 host regressions additionally cover the production final RGB frame and
  serializer, seven primary/secondary/white vectors, gamma/PWM/gains, RGB/GRB
  driver bytes, sparse masks, transitions, failed transmission state, user-observed
  workflow tokens/timeouts, legacy calibration migration and NVS save failures.
  Host NVS/RMT doubles are used, not physical optical measurements.
- Chromium/Firefox regressions feed actual C++-serialized frame fixtures into the
  dashboard, check raw CSS RGB including breathing/off/failure states, confirm
  the observation/save interaction and test delayed polling/mutation races.
- The user subsequently flashed 0.2.0 and confirmed physical RGB/GRB calibration
  successfully. That saved configuration is authoritative and is not recalibrated
  or replaced by the entropy-verification work. PCB revision remains unknown.
- 0.2.1 adds a native known-sequence test of the production hardware wrapper/walk/
  smoothing/RMT/API chain, independent raw-window/frame replay and dashboard RNG
  diagnostics coverage. It has not been flashed by this task; an actual bounded
  hardware trace still requires authorized deployment and the procedure in
  [rng-validation.md](rng-validation.md).
- PR #1 continuation reproduced three review defects with the supplied synthetic
  evidence at the pinned b0cdf56 sources. The corrected analyzer now treats
  schema-1 balance-window alignment as unknown, permits a separate labeled
  exploratory comparison without changing confirmatory eligibility, and validates
  complete settings/header values. Schema 2 records health initial/reset state,
  build identity, session acquisition faults and close-then-rename finalization.
- Native tests now exercise settings-versus-restart walk behavior, durable
  completion state failures, and the production `Session` writer with a synthetic
  rejected-read → status poll → recovered read → complete file round-trip. The
  independent parser verifies the serialized output. Synthetic data are explicitly
  marked and cannot be represented as genuine production observations.
- Schema-2 completion is staged as `.part`; footer write/sync, close and rename are
  all required before the export API marks it committed. The session partition is
  preflighted; incomplete files remain available and block new sessions.
- The CMake 4.5.1 regression was reproduced against the pinned cJSON commit and
  fixed with a scoped CMake 4.x policy-minimum override. Isolated CMake 4.5.1
  configure/build and all four native tests then passed.
- The host `analysis/src/study.py` tool validates plans, creates a balanced,
  seed-committed paired-block allocation, writes an append-only hash-chained
  attempt ledger, produces one-time browser request JSON, verifies saved schema-2
  exports, and computes paired direction-adjusted randomization results. The
  dashboard can load a CLI-validated assignment request; it does not authenticate
  registration. A complete synthetic bundle is tested separately from experiment
  data.
- The C++ health alignment harness compiled with UBSan uses the real firmware
  `Health` implementation. For the supplied synthetic pre/trial/post sequence it
  confirms the recorded session is healthy; the corrected schema-1 reader reports
  unknown balance-window phase rather than a false contradiction or inferred pass.
- Versioned White-to-Color/Rainbow state and fixed-block color events have host
  state/replay and browser request-path coverage. Fixed color scoring is separate
  from the bit statistic; it remains nonconfirmatory without the locked color-study
  workflow/registration.
- The fixed color protocol records and independently replays every block choice,
  rejected/missed attempt, target hit, interruption and footer count. Exact
  binomial math is separate from bit-level stats. It is not integrated into the
  paired-block study CLI, so this is not confirmatory study-level color analysis.
- The user reports Solo provisionally assembled and powered successfully; final
  screws are pending. Duo remains unbuilt. See the maintained
  [apparatus record](../hardware/enclosures/apparatus_manifest.json).

## Continuation branch verification (2026-12-08)

- `./tools/test.sh`: 4 native CTest targets passed (UBSan enabled) and 38 Python
  tests passed, including the supplied health-window counterexample reproduced
  against the real C++ `Health` class, schema-1/2 replay, the production `Session`
  writer/fault injection, study-ledger and synthetic bundle reruns.
- `./tools/test-web.sh`: 8 Chromium/Firefox desktop/mobile-layout workflows passed,
  including settings preservation, explicit reset, locked request loading and
  fixed-color budget submission. These mock device HTTP; they are not firmware
  HTTP integration or Android OS Wi-Fi qualification.
- `shellcheck -x -P "$PWD/tools" "$PWD"/tools/*.sh` and `git diff --check` passed.
- Isolated fresh build directories using CMake 4.5.1 and 3.31.10 each configured,
  built and passed all four native tests against the pinned cJSON checkout. The
  CMake 4.5.1 old-policy failure was separately reproduced before the scoped
  policy-version compatibility fix.
- ESP-IDF 6.1 commit `fff9895c82d744c7237be8847347bdd1b07c6643`, Python 3.12.3,
  and IDF tools installed under `/home/mike/.espressif` built the firmware. The
  development image is not a release artifact and has not been flashed.
- The offline study-bundle test reruns only synthetic fixture data. No genuine
  experiment bundle has been independently reproduced by a second analyst; no
  scientific effect or external preregistration is claimed.
- Duo telemetry is not implemented. The second board remains unassembled; host
  protocol/pairing/loss-reconnect tests and all real Duo tests remain outstanding.

## Current read-only lamp observation (firmware 0.2.1)

The user reported screenshots 74 seconds apart: uptime 4702→4776 s, accepted RNG
words 94025→95497 (+1472, about 19.89/s), target hue 86.4°→12.4°, rendered hue
110.7°→12.1°, commanded RGB `[1,32,0]`→`[32,1,0]`, successful transmissions and
zero rejected reads/health alarms in both snapshots. This supports an advancing
walk and a reachable red command in that interval. It does not reconstruct the
earlier history, measure emitted light or establish physical entropy or an
intention effect. PR changes have not been flashed.

Host tests do not establish that the physical hardware has passed acceptance.
For color checkpoint `96d9df0`, both GitHub workflows completed successfully:
[firmware cross-build](https://github.com/meramsey/open-mind-lamp/actions/runs/38902666236)
and [host/browser tests](https://github.com/meramsey/open-mind-lamp/actions/runs/38902666684).
These validate code/build behavior, not the physical color observations.

## Required physical acceptance before a hardware-qualified release

1. Photograph model/revision/chip markings. Confirm physical board is the documented
   Waveshare ESP32-S3-Matrix; record revision or explicitly record unmarked.
2. Run `./tools/flash.sh`, review detected identity, retain backup and explicitly
   confirm overwriting the target. Initial 0.1.0 deployment is complete; deployment
   of subsequent updates needs fresh explicit authorization.
3. Monitor boot. Check AP credentials unique and repeatable across reboot, entropy
   readiness, RMT initialization, storage state and stable heap. Initialize storage
   explicitly only if previous partition contents prevent first mount.
4. Physical calibration was reported successful by the user on 0.2.0; retain it.
   For a different physical board or an explicitly requested recalibration, run
   the guided 2%-PWM primary identification and seven-color verification pass
   described in [color-calibration.md](color-calibration.md); explicitly save only
   after observing red/green/blue/white/yellow/cyan/magenta physically matching.
   Verify all 64 chain indices/orientation; record any difference from official demo.
5. Measure input current/voltage and board temperature at default and intended
   maximum operating brightness, including white, with radio active and final
   diffuser/enclosure. Choose final operating limit based on those observations.
6. Join AP using physical Android Chrome and Firefox without Internet; verify
   onboarding, controls, export and standalone behavior after closing the browser.
   Check desktop browsers on intended OSs; host tests cover Linux engines only.
7. Configure home Wi-Fi, observe LAN IP/mDNS, remove router power, and verify AP
   recovery. Test five-second BOOT runtime recovery without reflashing.
8. Record a fixed-N trial, compare export's raw counts with the analyzer, reboot
   and export retained data. Confirm settings restore and no trial autostarts.
9. Interrupt power during a sacrificial trial. Confirm missing/partial footer is
   reported, prior data is preserved and new trials require explicit clear. Test
   full 4096-word retention, repeated session cleanup and storage failure behavior.
10. Observe 24-hour standalone stability/heap and sampling jitter under API load.
    Capture hardware RNG samples for independent diagnostics. Document RF/power/
    environmental conditions; passing tests is not proof of unpredictability.

These checks require physical observation and permission to overwrite the attached
board. Their results cannot be inferred from a successful compile or USB chip ID.

## Reproducing host verification

```bash
./tools/setup.sh --skip-system  # after system packages are present
./tools/test.sh
./tools/test-web.sh
./tools/build.sh
./tools/release.sh
```

Release bundles are explicitly labeled hardware-validation candidates until the
physical record is completed. No remote repository, tag or published release is
created automatically.
