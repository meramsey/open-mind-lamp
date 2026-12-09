# Validation status

## Release verification

Version **0.3.0** combines the stack-corrected firmware with the mobile-first
Simple/Advanced dashboard, official manuals and host diagnostic workflows. The
release is rebuilt from the merged, tagged source; it is not a renamed development
image. Existing physical Solo validation used **0.3.0-dev.6**, which remains on the
working lamp during release preparation. Neither board is operated by the release
workflow. See [stack budget](stack-budget.md) and the physical coverage below.

Local checks for the current source:

- `./tools/test.sh`: native UBSan and Python suites, including
  the UBSan-instrumented production session-recovery fixture.
- `./tools/test-web.sh`: Chromium, Firefox and WebKit desktop/mobile workflows,
  including view preference, reconnect drafts, active-trial locks and cache behavior.
- CMake 4.5.1 and 3.31.10 isolated configure/build/CTest runs.
- Enclosure mesh/manifest validation, source-package round trips and 5 packaging tests.
- ESP-IDF 6.1 firmware build, Python compilation, `node --check` and ShellCheck.
- Documentation/heading links, rendered PDF bounds/metadata/TOCs, visual review,
  reproducible manual builds and checked example CLI workflows.
- Two clean firmware builds with ESP-IDF reproducible-build mode; source, partition,
  image/ELF, package and downloaded-asset SHA-256 validation.

Exact release test counts and results are recorded in `validation-summary.md` and
`build-manifest.json` among the release assets. Enclosure meshes/packages are
revalidated without changing the existing geometry or package bytes. Every firmware
build rejects excessive optimized target stack use; native UBSan alone is not a
target stack budget or physical certification.

The final revision's GitHub push and pull-request checks cover firmware,
host/browser tests and enclosure package validation.

The firmware image is built from the committed source. Its source commit, SDK and
application digest belong in the accompanying build manifest. Local build artifacts
are not automatically published or deployed.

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
- Current/temperature measurements, final optical observations and independent
  confirmatory-study replication have not been recorded.

Solo dev.6 testing verified startup, existing Wi-Fi/calibration, exact retained
legacy-record export and modes 1/7/8 with advancing RNG/LED counters. A 68-second
mode check and 93-second quiet check had unchanged boot identity. Observed minimum
free stack was 6,600 main / 4,772 HTTP bytes. Early host USB reconnects had an
unresolved cause; no recurring stack panic was captured. These observations do not
replace optical, thermal, power or long-duration USB qualification. The new release
dashboard has automated phone-sized Chromium/WebKit coverage, not physical Android/
iPhone onboarding qualification.

## Physical acceptance sequence

For physical palette acceptance, additionally verify initial white, all eight colors,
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
