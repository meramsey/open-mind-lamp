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
- The bb074ea review's production probes reproduced seven defects. Current
  regressions cover actual completion counts at both study boundaries; full
  schema recovery after a new `Session::init()` and production export marker;
  accurately replayed health failure versus contradictory flags; repeated reject/
  recovery misses counted once; actual mode-9 palette-to-frame rendering; exact
  discrete p-value resolution in confirmatory power gating; and scheduled
  missing/aborted slots without fabricated starts.
- The RAM trace now records acquisition attempts, commits, configuration/reset
  boundaries, actual frame inputs/outputs and transmission results. A bounded
  authenticated read-only host collector writes explicit disconnect/gap records;
  an independent offline replay recomputes health, walk commits, palette state,
  smoothing, logical/commanded RGB, wire order, mask and frame failures. It does
  not claim optical output. No flash trace writes are used.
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
  from the bit statistic and is integrated into the locked paired color-study
  workflow. Pilot/synthetic results remain labeled and cannot claim a genuine
  physical acquisition or independently registered effect.
- The fixed color protocol records and independently replays every block choice,
  rejected/missed attempt, target hit, interruption and footer count. Exact
  p0=1/8 per-session math is separate from bit-level stats; locked color plans
  use paired session hit-fraction randomization and their own power simulation.
  Synthetic test bundle results remain explicitly non-genuine.
- The bounded 64-event RAM trace now contains acquisition attempts, settings/reset
  checkpoints, exact commits, mode/palette state, render inputs, commanded RGB/
  wire bytes and RMT success/failure. The authenticated host collector checkpoints
  state, resumes by sequence, logs disconnects/gaps and never creates RNG reads.
  Independent display replay fails closed on gaps and correctly marks failed RMT
  output unknown. The separate live Walk verifier and the all-mode display replay
  both have C++-serializer fixture coverage.
- The user reports Solo provisionally assembled and powered successfully; final
  screws are pending. Duo remains unbuilt. See the maintained
  [apparatus record](../hardware/enclosures/apparatus_manifest.json).

## Continuation branch verification (2026-12-08)

- `./tools/test.sh`: 5 native CTest targets passed (UBSan enabled) and 50 Python
  tests passed, including the supplied health-window counterexample reproduced
  against the real C++ `Health` class, schema-1/2 replay, the production `Session`
  writer/fault injection, study-ledger and synthetic bundle reruns.
- `./tools/test-web.sh`: 10 Chromium/Firefox desktop/mobile-layout workflows passed,
  including settings preservation, explicit reset, locked request loading and
  fixed-color budget submission. These mock device HTTP; they are not firmware
  HTTP integration or Android OS Wi-Fi qualification.
- `shellcheck -x -P "$PWD/tools" "$PWD"/tools/*.sh` and `git diff --check` passed.
- Isolated fresh build directories using CMake 4.5.1 and 3.31.10 each configured,
  built and passed all five native tests against the pinned cJSON checkout. The
  CMake 4.5.1 old-policy failure was separately reproduced before the scoped
  policy-version compatibility fix.
- ESP-IDF 6.1 commit `fff9895c82d744c7237be8847347bdd1b07c6643`, Python 3.12.3,
  and IDF tools installed under `/home/mike/.espressif` built firmware version
  `0.3.0-dev.1` (distinct from the board's still-running 0.2.1). The development
  image is not a release artifact and has not been flashed.
- The offline study-bundle test reruns only synthetic fixture data. No genuine
  experiment bundle has been independently reproduced by a second analyst; no
  scientific effect or external preregistration is claimed.
- Duo software now has explicit Measurement/Light versus Details/Display roles,
  encrypted ESP-NOW peer links, truncated HMAC-SHA256, versioned 64-byte
  boot/session/sequence messages, bounded receive queue, duplicate/reorder/gap
  classification, retry and stale status. The second board remains unassembled;
  host protocol state tests passed, but real pairing, RF loss/reconnect, current,
  optical status and two-board role/network tests remain pending.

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
11. Only after separate deployment authorization, preserve/export the current board
    settings/trials/backups, then install the same reviewed development build on
    both boards without clearing storage. Record each STA MAC and generate one
    private 128-bit pair key; provision reciprocal peer MAC/key and opposite roles
    through the trusted local admin connection. Verify measurement board still
    alone advances the session sample count; unplug/replug the details board and
    interrupt RF for >3 s to observe stale/reconnect state, duplicate rejection,
    sequence-gap reporting and eventual recovery. Do not treat remote counters as
    session data. Repeat with the intended AP/STA channel configuration, then
    verify the details board does not acquire or contribute sample words.
12. With both boards on the intended shared USB supply, record input current and
    temperature for each role, combined idle/active status traffic and max intended
    light brightness. Observe the low-brightness status indicator for fresh active,
    fresh idle, stale and unpaired states. Check final Duo enclosure fit/cables and
    separately perform user-observed RGB/optical calibration on the light board.

These checks require physical observation and, for deployment, fresh authorization
to overwrite the attached boards. Their results cannot be inferred from a successful
compile or USB chip ID. Do not run them as part of the current software task.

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
