# Changelog

## 0.3.1 — unreleased dashboard improvements

- `0.3.1-dev.2` adds a five-step Connect to Home Assistant panel, dedicated-key
  clipboard/manual-copy guidance, LAN reachability help and a verified API-v1 ZIP.
  This UI build is not deployed under the separate 8268d77/dev.1 authorization.
- Authorized Solo application-only upgrade to 8268d77/dev.1 passed full-flash
  preservation/readback and bounded live checks; no record was created or deleted.

- Development candidate `0.3.1-dev.1`: optional scoped REST smart-light API and
  Home Assistant custom integration, disabled by default; no cloud or broker.
- Independent bounded RAM alerts/manual overrides, safe retry deadlines, finite
  output transitions, revocable credentials and explicit persistence permissions.
- Local quiet-hours prerequisite with weekday/overnight/DST rules and fail-dark
  behavior until a trusted local clock is supplied after reboot.
- Output-layer diagnostic replay and bounded visual-interval audit for exploratory
  recordings; locked studies require automation/schedules disabled. RNG acquisition
  and ambient palette/walk continue through output overrides.

- Keep Apply visible while scrolling Lighting, with draft counts and protection
  against restarting with unapplied settings.
- Compact the color/status card; keep phone landscape and tablets in a readable
  single column and highlight the current navigation section.
- Show Simple brightness relative to the unchanged safe limit and fade smoothness
  in seconds; retain exact firmware parameters and units in Advanced.
- Enlarge the light-switch label and restore slider drafts after touch cancellation.
- Keep mobile navigation hidden until a pointer gesture finishes, preventing the
  bar from covering Stop/Apply as a form loses focus.
- Update browser coverage, synthetic screenshots and the development Owner's Manual.


## 0.3.0 — official release

- Publish the ESP32-S3 firmware, tagged sources, checksums and unchanged editable
  Solo/Duo enclosure and variant STL packages.
- Add a mobile-first Simple/Advanced dashboard, local interface preference,
  explanatory controls, touch/keyboard layouts and home-screen shortcut assets.
  View switching never applies settings; Simple saves only lighting fields.
- Preserve the full diagnostic, calibration, recording, study and Duo interfaces;
  protect unsaved edits across reconnects and prevent duplicate in-flight saves.
- Include the illustrated Owner's Manual and Experiment and Validation Handbook
  as reproducible Markdown/PDF, with original diagrams and synthetic UI examples.
- Add offline SDK-output trace characterization and ready-to-rehearse protocols,
  retaining integrity/failure accounting and the distinction from physical-source
  certification or confirmatory research.
- Retain the validated palette algorithms, provenance/replay tools, legacy record
  compatibility and target-stack corrections described in the development history.

## 0.3.0-dev.6 — target stack-safe startup recovery

- Replace nested 4 KiB stack buffers with one owned, reusable recovery workspace;
  preserve raw export on allocation failure and bound persisted JSON recursion.
- Separate startup and rendering stack lifetimes, remove diagnostic-event copies,
  and move the single HTTP task's receive buffer off its stack.
- Check optimized Xtensa frames/call paths in every firmware build and size the
  main stack from the reviewed runtime budget plus headroom. Add runtime stack
  high-water diagnostics; preserve recording formats, settings and partitions.
- Add target-budget, workspace-failure and deep-JSON regressions. The failed
  0.3.0-dev.5 candidate must not be redeployed.

## 0.3.0-dev.5 — legacy recording recovery

- Recover completed schema-1 recordings without inventing schema-2 timestamps or
  finalization metadata; retain the original reason, identity and sample counters.
- Validate the bounded record stream and its footer totals before reporting a
  finalized recording. Keep partial, truncated and corrupt records exportable but
  uncommitted, and retain schema-2 timestamp/attempt/I/O requirements.
- Exercise the production reader across simulated reboots and independently
  analyze exported synthetic records. Recovery never rewrites stored records.
- Partition layout, NVS keys, calibration and Wi-Fi configuration are unchanged.
  Development candidate only; no hardware deployment or release publication.

## 0.3.0-dev.4 — handbook-style palette candidate

- Replace White-to-Color word-count progression with configurable deviation
  windows, four sustained stages, retreat to white and independent color choices.
- Add thresholded high/low Rainbow movement, white flashes and independent direct
  leaps; keep hue wraparound, brightness limits and saved RGB calibration.
- Record the versioned algorithm and parameters in schema-2 exports; independently
  replay palette scores, acquisition-time transitions and transmitted frames.
- Add exact window null probabilities, seeded full-state Monte Carlo distributions,
  live palette history, target selection and mode-specific controls.
- Preserve legacy palette replay and the separate fixed-N color endpoint. Document
  the Version 0.9 handbook comparison, open parameters and deployment acceptance.

## 0.3.0-dev.3 — route, Duo epoch and audit integration

- Route authenticated `/api/duo` and `/api/status` responses through one
  application-lock acquisition; cover active-trial status requests and main-loop
  progress in a bounded host test.
- Move Duo to a v2 72-byte frame with a boot-global sequence and per-session epoch.
  Later frames recover a lost session boundary; delayed old starts cannot roll back
  accepted state. Receive memory remains bounded.
- Reconcile display collector snapshots, checkpoints, events, gaps, boot segments
  and final cursor independently. Declared-but-missing events fail replay.
- Separate color score computability and header-declared study status from
  verified-bundle state and inferential eligibility.
- Make `api-request` retries reuse saved bytes, timestamp, hash and ledger state,
  including recovery after a request-file write before its issuance event.
- Tighten the README, browser copy and developer/maker docs for current features,
  setup, and the actual validation state.

## 0.3.0-dev.2 — review integration corrections

- Route authenticated Duo/status reads through one application-mutex acquisition;
  add a timed host route/lock test for `/api/duo`, `/api/status`, active trials and
  continued acquisition/render/record progress.
- Version Duo messages to v2 with a boot-global sequence and increasing
  per-session epoch. Missed session-boundary messages recover on later frames;
  older session starts cannot roll accepted state backward. Retain bounded retired
  boot IDs, explicit gap/stale status and no acquisition on the Details role.
- Make collector replay reconcile every snapshot range, checkpoint, event/gap,
  boot segment and terminal cursor. Fix standalone color-audit eligibility fields
  and make `api-request` retries reuse the exact saved bytes and original timestamp.
- Add production-path regressions for all five review findings.

## 0.2.1 — live entropy-to-LED verification

- Read-only live sample bit counts, pending/committed movement, target/rendered
  hues, render-step inputs and commanded RGB through the existing status poll.
- Fixed 128-event RAM sample/commit ring and authenticated streaming trace GET;
  bounded host collection/replay without changing settings or experiment data.
- Gate accepted hardware reads before/after acquisition on AP readiness, actual
  AP/APSTA mode and WIFI_PS_NONE; reject automatic PM/fixed-pattern RNG builds.
- Timestamp acquisition after the RNG read and scheduler decisions after taking
  the API mutex, avoiding stale pre-lock acquisition timestamps.
- Native known-sequence full-pipeline tests and independent Python replay detect
  target/render/RGB mismatches, gaps, resets, readiness rejection and mode overrides.
- Preserve the saved channel-order calibration from 0.2.0.

## 0.2.0 — color synchronization and user-observed calibration

- Replace the fixed-HSL browser swatch with the final transmitted RGB command,
  shared frame/mask state, frame timestamp/age and separate target/logical hues.
- Keep gamma exactly once; add optional bounded RGB gains and explicit driver/
  wire mapping with the existing saved RGB/GRB setting preserved on upgrade.
- Add primary-observation order inference and a seven-color verification pass,
  2% PWM, explicit save/cancel, stale-step protection and 60-second inactivity timeout.
- Persist ordering/gains atomically without touching Wi-Fi or saved trials;
  legacy settings migrate with unity gains and no invented confirmation.
- Add production frame/API/browser consistency, RMT mapping, animation, calibration
  and NVS persistence regression tests and updated physical-validation instructions.

## 0.1.0 — hardware-validation candidate

Initial original implementation: native ESP-IDF firmware, hardware RNG readiness
and health monitoring, independent random-walk/animation engine, conservative
matrix rendering, local AP/STA onboarding and recovery, authenticated browser UI,
persistent settings and bounded raw trial journal, offline statistical audit,
Linux tools, host tests, CI and candidate release packaging.

Physical runtime/network/storage acceptance is tracked in `docs/validation.md`.
The firmware uses the board's ESP32-S3 hardware RNG; it does not support external
TRNG transports, USB host mode or OTA.
