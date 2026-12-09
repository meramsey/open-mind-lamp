# Validation status

## Software candidate

Version `0.3.0-dev.6` is the stack-corrected development candidate. The preceding
0.3.0-dev.5 passed host tests but failed actual Solo startup with a main-task stack
overflow. Full readbacks verified preservation outside the application sectors.
See [stack budget](stack-budget.md) for the correction, target gates and measurement
limits. Hardware deployment/acceptance is tracked separately from software tests.
The board's PCB revision is unmarked.

Local checks for the current source:

- `./tools/test.sh`: 8 native UBSan CTest targets and 77 Python tests, including
  the UBSan-instrumented production session-recovery fixture.
- `./tools/test-web.sh`: 11 Chromium/Firefox desktop/mobile workflows.
- CMake 4.5.1 and 3.31.10 isolated configure/build/CTest runs.
- Enclosure mesh/manifest validation, source-package round trips and 5 packaging tests.
- ESP-IDF 6.1 firmware build, Python compilation, `node --check` and ShellCheck.

For the focused stack correction, native/Python and affected API/browser/firmware
checks are rerun. Unchanged enclosure/scientific feature acceptance is not repeated.
Every firmware build now rejects excessive optimized target stack use; native
UBSan alone is not sufficient for deployment readiness.

The final revision's GitHub push and pull-request checks cover firmware,
host/browser tests and enclosure package validation.

The firmware image is built from the committed source. Its source commit, SDK and
merged-binary digest belong in the accompanying build manifest. Build artifacts
are not releases and are not automatically deployed.

### Legacy recovery preservation

The schema-1 reader no longer requires schema-2-only footer timestamps. Recovery
retains the original completion reason, ID, sample count, planned count and one-bit
total. It validates bounded NDJSON lines, sample indices/words and footer totals;
incomplete/corrupt files remain available for raw export without rewriting them.
Only schema 2 receives a committed-finalization export marker. Legacy timestamps
and provenance are not synthesized. A private legacy recording also passed local
production-path recovery and byte-identical export validation; no private device
recording, flash backup or credentials are included in repository tests/artifacts.

This change adds no migration or NVS/session writes. The existing Wi-Fi startup
path can recommit equivalent credentials when the application boots; this is not
a new migration or a claim of byte-immutable NVS during normal device operation.

## Review integration regressions

The five supplied 89a5e9 findings were reproduced against a detached, unchanged
baseline. Production-path regressions cover:

| Finding | Correction and regression path |
|---|---|
| R1 | `/api/status` and `/api/duo` share one lock-owning dispatcher; a bounded host semaphore double checks active-trial responses and main-loop acquisition/render/record progress. |
| R2 | Duo v2 uses a boot-global sequence and per-session epoch; a host transport double covers lost boundary frames, queue overflow, delayed old frames, retries, boot changes and mid-session join. |
| R3 | Offline display replay reconciles checkpoint/snapshot ranges, event records, gaps, boot boundaries and terminal cursors; deletions and contradictory end records fail. |
| R4 | Standalone color audits distinguish score computability and declared status from verified-bundle/inferential eligibility; synthetic/pilot bundle analysis remains ineligible. |
| R5 | `api-request` retries reuse exact existing bytes/timestamp/hash; tests cover crash-before-ledger recovery, duplicate retry, changed request/allocation and missing issued file. |

## Physical status

- Solo was printed, provisionally assembled and powered by the user. Final screws,
  measured fit and cable clearance remain outstanding.
- Saved channel order/gains were confirmed after the 0.2.0 deployment and remain
  authoritative. Do not recalibrate unless the physical board is changed or the
  operator requests it.
- Duo's second board is unassembled. Software pairing and role handling have host
  coverage; physical RF, shared-power and display tests remain to be done.
- Current/temperature measurements, final optical observations and a genuine
  dataset reproduction have not been recorded.

The earlier 0.2.1 dashboard snapshots showed 1,472 accepted words over 74 seconds,
an advancing target/rendered hue and successful red commands in that interval.
Those snapshots did not reconstruct the earlier walk history.

## Physical acceptance sequence

For the palette candidate, additionally verify initial white, all eight colors,
four-stage activation/retreat, clockwise/counterclockwise wraparound and a direct
leap's capped white command. Use the recorded deviation and history to distinguish
logical transitions from the smoothed physical output. Confirm changes in frame
rate do not change sampled transitions. Verify target, thresholds and calibration
persist after reboot, and run/export/replay a session in each palette mode.
Measure current/temperature during white flashes at the intended brightness and
gain settings. Deterministic test streams are host-only; do not inject them into
production acquisition. Rare transitions may require extended physical observation.

Run this sequence only after the operator separately authorizes deployment and
physical access. Preserve existing settings, calibration, trials and backups.

1. Record the board/chip markings and PCB revision as marked or `unmarked`. Keep a
   verified private flash backup; do not overwrite the existing backup.
2. Deploy the version-matched firmware/UI, then verify AP startup, browser access,
   AP+STA operation, RF-ready status and recovery after the home router disconnects.
   Do not forget saved Wi-Fi just to force a recovery test.
3. Record a full 4096-word session and verify raw counts, health counters and the
   committed export. Reboot and export it again. Check that no session autostarts.
4. On a separate operator-created test session, exercise an acquisition fault and
   verify the fault remains in the export after recovery. Test interrupted power
   only with a dedicated sacrificial trial; keep all existing records untouched.
5. Verify physical RGB/GRB ordering with the guided 2%-PWM observations. Record
   current and board temperature at intended brightness, including white, with the
   radio active and final diffuser/enclosure installed. Keep all vents open.
6. Complete Solo screw, board-pressure, shade-joint and actual cable-clearance
   checks. Record the supply, cable and viewing conditions in the apparatus manifest.
7. Assemble Duo only after Solo checks. Configure reciprocal STA MAC addresses,
   the same private v2 link key, and opposite Measurement/Light and Details/Display
   roles. Check shared Wi-Fi channel coexistence, loss/stale indication, reconnect,
   duplicate/out-of-order rejection and shared USB-supply current/temperature.
   Confirm only the Measurement/Light board acquires session words.
8. Test desktop and Android browser access on the lamp AP, export a trial, and
   verify the offline audit before any operator-authorized clear.

Record measured fit, optical output, current, temperature and RF conditions in the
[apparatus manifest](../hardware/enclosures/apparatus_manifest.json).
