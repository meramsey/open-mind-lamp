# Local HTTP API

The API reports schema `2` in the `X-OML-API-Schema` response header and as
`api_schema` in `/api/status`. Since this version, a successful ordinary
`POST /api/settings` preserves the current walk; it never means “restart.” Use
the explicit idempotent `POST /api/walk/restart` with a fresh 32-hex
`request_id` when a walk reset is intended. Retries of a recent request within
the same boot return success without resetting again. Trial start is a separate
recorded reset boundary. Older clients that relied on settings-save side effects
must call the restart route explicitly; the route is additive and trial/calibration
locks still reject resets.

```sh
curl -H "Authorization: Bearer $OML_TOKEN" -H 'Content-Type: application/json' \
  -d '{"request_id":"0123456789abcdef0123456789abcdef"}' \
  http://192.168.4.1/api/walk/restart
```

Base: `http://192.168.4.1` or the LAN IP / device's unique mDNS hostname.
The browser serves the API from the same origin; no CORS headers are configured.
Static assets are public;
**every `/api/*` endpoint requires** `Authorization: Bearer <64-hex-admin-token>`.
The token is obtained through USB onboarding, not a hardcoded shared secret.

Request bodies must be JSON objects, at most 2048 bytes, nesting at most 8,
with unique top-level keys. State changes use POST. Unknown/out-of-range lamp
settings are rejected atomically. Booleans must be JSON booleans; integer settings
must be integral. Responses are JSON except NDJSON export. All responses use
`Cache-Control: no-store`.

| Method | Route | Behavior |
|---|---|---|
| GET | `/api/status` | Firmware, uptime, hue/target, heap health, RNG word/ones totals, health latch, missed slots, LED status, network and session |
| GET | `/api/rng/trace?after=N` | Read-only RAM trace after sequence N (default 0); no capture control or data writes |
| GET | `/api/settings` | Saved/active settings below |
| POST | `/api/settings` | Apply and persist a partial settings patch; preserves the walk; denied during trial |
| POST | `/api/session/start` | Start fixed-N recording; prior saved trial must be exported/cleared |
| POST | `/api/session/stop` | `{}`; stop early, label `user_stopped`; idempotent if inactive |
| POST | `/api/session/clear` | `{}`; explicitly delete retained trial, only while inactive |
| GET | `/api/export` | Inactive saved trial as `application/x-ndjson` attachment |
| POST | `/api/wifi` | `{"ssid":"name","password":"password"}`; 1–32 SSID bytes, 8–63 password bytes, WPA2-compatible; denied during trial |
| POST | `/api/wifi/recover` | `{}`; forget home Wi-Fi; AP/data retained; denied during trial |
| GET | `/api/duo` | role, peer, remote boot/session/epoch/sequence, counters, link freshness and error state; never returns the link key |
| POST | `/api/duo/config` | `{"role":"measurement_light"|"details_display","peer_mac":"12 hex digits","link_key":"32 hex digits"}`; reciprocal peer MACs and the same 128-bit key are required; uses v2 wire protocol; denied during trial/calibration |
| POST | `/api/duo/unpair` | `{}`; remove the local peer/key config only; the second board must be unpaired separately |
| POST | `/api/calibration/start` | `{}`; temporary 2%-PWM wiring test; denied during trial or an active calibration |
| POST | `/api/calibration/observe` | `{"run_id":1,"step":0,"observed":"red"}`; record the current presented observation during RGB/GRB identification or seven-color verification |
| POST | `/api/calibration/save` | `{"run_id":1,"step":10}`; persist proposed order only after seven verification matches and final presented frame |
| POST | `/api/calibration/cancel` | current `run_id`/`step`; discard override, retain saved order |

Since v0.3.0, `/api/status.stack` includes `main_size_bytes`,
`main_free_min_bytes`, `http_size_bytes`, and `http_free_min_bytes`. Free minima
are ESP-IDF task high-water measurements in bytes since boot, not a proof of the
worst-case stack for unexercised paths. See [stack budget](stack-budget.md).

HTTP status: 200 success, 400 invalid JSON/body limits, 401 token missing/invalid,
404 unknown GET route, 409 invalid/unavailable operation or parameters, 500 internal
allocation/file errors. Failed POST operations return `{"error":"..."}`. The UI
surfaces these messages. Network credentials are never returned by the API.

## Lamp settings

| Field | Range | Default |
|---|---|---|
| `brightness` | 0–0.125 physical PWM scale | 0.08 |
| `saturation` | 0–1 | 0.9 |
| `sensitivity` | 0–5 degrees/net bit | 0.2 |
| `smoothing_ms` | 0–30000 | 1500 |
| `starting_hue` | 0 ≤ h < 360 | 180 |
| `sample_hz` | integer 1–100 words/s | 20 |
| `accumulation_ms` | integer 10–60000 | 1000 |
| `frame_hz` | integer 5–60 | 30 |
| `mode` | integer 0 ambient, 1 walk, 2 breathing, 3 pixel, 4 calibration, 5 activity, 6 experiment, 7 white-to-color, 8 rainbow, 9 fixed-N color outcome | 1 |
| `pixel` | integer chain index 0–63 | 0 |
| `enabled` | boolean | true |
| `rgb_order` | false=GRB, true=RGB | false |
| `gain_red`, `gain_green`, `gain_blue` | each 0.25–2; post-gamma/PWM channel multiplier | 1 |
| `channel_order_confirmed` | read-only; set only by successful workflow Save, cleared on manual order change | false |

Settings/experiment starts/Wi-Fi edits are denied during active calibration.
The operator enters physical observations; only the two documented orders (RGB/GRB) are candidates.
An inconclusive sequence, Cancel, failure, reboot or 60 seconds of inactivity
leaves saved settings unchanged. Save failure keeps the run ready for retry
until timeout. The workflow bypasses normal mode, LED enable and gains, with a
fixed safe 2%-PWM test; it still obeys health/readiness gating.

## Rendered color snapshot (`GET /api/status`)

`hue` and `target_hue` retain the smoothed walk and walk target meanings.
`color` is an atomic snapshot of the last **successfully transmitted** frame:

- `valid`: false before first success or after a failed transmission; actual output
  is then unknown. Previous successful fields may remain for diagnostics.
- `frame_id`, `rendered_at_us`, `age_ms`: successful-refresh sequence/completion
  time and age, independent of browser poll rate.
- `logical_hue`, `logical_rgb` (three 0–255 integers), `saturation`, `brightness`,
  `mode`: mode-selected color before gamma and the effective frame PWM scale.
- `commanded_rgb`: semantic RGB, after gamma once, brightness, gains and cap.
- `driver_rgb`: library arguments for fixed GRB driver format.
- `wire_bytes`: ordered bytes on the wire; `channel_order` is `RGB` or `GRB`.
- `lit_pixels`, `lit_mask`: count and 16-hex-digit pixel mask; each set bit uses
  commanded RGB, remaining pixels are black. The mask is zero for an all-black frame.
- `calibration_run`, `calibration_step`: temporary test-frame identity or zero
  when not in a guided workflow.

`calibration` includes `active`, `phase`, `ready`, `presented`, `run_id`, `step`,
`index`, `expected`, `candidate_order`, `saved_order`, `saved_order_confirmed`,
`remaining_ms` and `brightness`. Phases are idle/identify/verify/ready/saved/
cancelled/timed_out/inconclusive/interrupted. Observation names are red, green,
blue, white, yellow, cyan, magenta or other. The initial three observations use
the saved ordering; verification starts again at red under the inferred candidate.
No data change occurs until Save. See [workflow and display limits](color-calibration.md).

The browser copies `commanded_rgb` into CSS and polls at 1500 ms with one request
in flight. Snapshot age grows between responses; animated colors can move between
samples. The API output is the command sent to the LEDs.

## Live RNG diagnostics (API schema 2)

`/api/status.palette` reports algorithm `window-deviation-palette-v2`, current and
target indices, stage, rendered/target saturation, last-window standardized
deviation, color-entry uptime and a bounded 16-transition history. `dynamics`
contains accepted-sample counters, selections/full activations/targets, returns,
steps/leaps, unwrapped displacement and first-event sample indices.

The settings patch accepts integer `palette_window_words` (1–1024),
`palette_stage_net` (even, at least 2), `palette_stage_increment` (even, nonnegative),
`palette_leap_net` (even, greater than stage threshold), `palette_white_words`
(1–1024) and `palette_target` (0–7). All stage/leap thresholds must fit in
`32*palette_window_words`; stage increment is at most eight times the window word
count. Defaults are 16, 48, 16, 96, 16 and 0 respectively. Changing one of these
fields resets only the palette sequence and records a settings boundary; normal
brightness/smoothing changes preserve it. Active trials reject settings changes.

`/api/status.rng` adds source/readiness, successful acquisition count, readiness
rejection count, latest unsigned word/hex, ones/zeros/net, whether applied, acquisition
timestamp/age, current window ID/sample count/net/pending degrees, last commit
before/after/net/movement, target/smoothed hue, health latch and the three rates.
Before the first successful acquisition, `latest_word` is null. A successful
acquisition includes the health-triggering word; `latest_applied:false` distinguishes
it from a healthy word passed to the walk. IDs/secrets/radio-internal RNG calls
are not lamp measurement samples.

`color.walk_hue` is the exact walk hue passed to the frame builder, before mode
overrides. `color.render_step` gives before/target/dt_ms/smoothing_ms/after for the
actual successful frame's `Walk::render()` call. It is retained with the frame,
not recomputed from the current clock. `network` adds `ap_started`, `wifi_mode`
and `power_save_none`; readiness checks driver readback at each acquisition boundary.

Trace responses contain source/boot identity, settings revision, a replay
checkpoint and oldest/latest sequence numbers. Events record reset/settings
boundaries, accepted/rejected acquisitions, commits and actual rendered frames,
including palette state, commanded bytes and transmission status. The 64-event RAM
ring is copied under the mutex and streamed outside it; collectors must detect
sequence gaps. Trace reads do not draw RNG words or write flash.

See [RNG validation](rng-validation.md) for the collector and replay procedure.

Example:

```bash
curl -H "Authorization: Bearer $OML_TOKEN" http://192.168.4.1/api/status
curl -H "Authorization: Bearer $OML_TOKEN" -H 'Content-Type: application/json' \
  -d '{"brightness":0.04,"mode":1}' http://192.168.4.1/api/settings
curl -H "Authorization: Bearer $OML_TOKEN" -H 'Content-Type: application/json' \
  -d '{"condition":"control","direction":"high","protocol":"protocol-1","samples":1200,"client_utc":"2026-10-15T12:00:00Z"}' \
  http://192.168.4.1/api/session/start
curl -H "Authorization: Bearer $OML_TOKEN" -H 'Content-Type: application/json' \
  -d '{"condition":"intention","direction":"high","protocol":"color-protocol-1","samples":256,"client_utc":"2026-12-08T12:00:00Z","color_outcome":{"schema":"fixed-eight-way-color-v1","blocks":8,"words_per_block":32,"target_index":7,"palette_version":"open-mind-lamp-palette-v1","mapping":"word-low-3-bits-v1","sidedness":"greater"}}' \
  http://192.168.4.1/api/session/start
```

The second request requires visual mode 9 already applied. Its fixed budget is
`blocks * words_per_block` acquisition attempts (32–4096). The first attempt of
each block's fixed budget supplies one palette index; rejected choice attempts
are retained as misses, not replaced. Choice events are separate from raw-word
samples and decorative activation uses only the other attempt slots. Predeclare
the target/index/win direction outside the lamp and use the offline schema-2 color
score; a protocol label alone does not lock or authenticate a study plan.

Use environment variables/private files for secrets rather than placing literal
tokens in shared scripts/logs. The API uses HTTP, so use only trusted local links.

## Export format

New recordings are schema 2 NDJSON: one `header`, ordered `sample`/`event` records,
a `footer`, and a terminal export `finalization` record only when the firmware
successfully wrote/synced the footer, closed the file and renamed the staged file
to its committed name. Legacy schema-1 retained files are exported unchanged and
are never silently upgraded.

```json
{"type":"sample","i":0,"t_us":1240,"word":2863311530,"late_us":0,"healthy":true}
```

`word` is the unmodified 32-bit SDK RNG word returned by the application. `t_us` is elapsed session-monotonic
microseconds; header `start_us` is an absolute device monotonic timestamp. They
have different origins and must not be ordered against each other. `late_us` is
lateness relative to the sample scheduler's planned slot. The first
sample follows the HTTP start request after scheduling resumes. The analyzer
replays the exact recorded initial health state and reconciles counters. A
rejected read is a durable event, does not create a sample, and permanently marks
that session's fixed-N integrity as failed even if later readings resume.
Download after stop; streaming a changing file is intentionally unsupported.
Committed records use close-then-rename finalization. `.part` files remain
available for diagnosis and export without the committed marker.
## Smart-light API v1 (development)

The scoped, optional local automation API is documented separately in
[smart-light-api.md](smart-light-api.md). Its credential cannot access this document's
administrative, recording or Wi-Fi operations. Existing routes remain compatible.
The new diagnostic output-layer trace contract and exploratory visual-audit extension
are explicit; old parsers must reject unfamiliar contracts rather than assume that
ambient RGB was the physical command during an alert or quiet-hours blackout.
