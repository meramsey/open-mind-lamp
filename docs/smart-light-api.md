# Local smart-light API v1

Development firmware: **0.3.1-dev.1**. REST remains the primary interface. No broker,
account, cloud service or internet connection is used. Do not port-forward the lamp.
Use trusted LAN/Wi-Fi: HTTP and existing NVS storage are not end-to-end/encrypted-at-rest.

## Setup and authorization

In the authenticated dashboard open **Smart Home and quiet hours → Manage integrations
and schedule**. Enable the lighting API and save. Copy the newly generated credential
privately into the optional Home Assistant integration. Ordinary status contains only
`credential_set`, never the credential itself. Replacing it revokes the old credential
and cancels all temporary output. Disabling integration also cancels temporary output.

Send `Authorization: Bearer <64-lowercase-hex-credential>` in headers, never URLs.
The integration credential authorizes only the four exact `/api/light/v1/*` routes
below. It cannot read recordings, clear trials, calibrate, change Wi-Fi, restart the
walk, manage credentials or set the clock. The existing admin token also works on
these routes, subject to the same integration/persistence/bypass enable flags.

| Method/path | Purpose |
|---|---|
| GET `/api/light/v1/state` | Read effective output, underlying controls, availability and schedule state |
| POST `/api/light/v1/control` | Change underlying lighting without a walk restart; RAM by default |
| POST `/api/light/v1/alert` | Finite overlay; priority 0 is a manual override |
| POST `/api/light/v1/cancel` | Cancel transient overlays/transitions, not the schedule |
| GET `/api/integrations` | Admin-only view of the same safe state |
| POST `/api/integrations` | Admin-only persistent integration/schedule configuration |
| POST `/api/integrations/clock` | Admin-only local clock setting |

Requests are bounded to **2,048 bytes**, JSON objects, depth ≤8, unique keys. Unknown,
missing and out-of-range fields are rejected. Responses use `Cache-Control: no-store`.
The `/light/v1` namespace and `api_version:1` are independent of the existing
`X-OML-API-Schema:2` header used by legacy diagnostic/session routes.
HTTP 400 means invalid/stale input; 401 invalid credentials or route scope; 403 disabled
integration/disallowed permission; 409 request-ID conflict, protected recording or
calibration/board role; 429 bounded alert/retry storage full; 503 failed persistence.
Successful mutations return `{"ok":true,"duplicate":false}` (or duplicate true).
No API operation flashes firmware. There is no public firmware-update endpoint.

## Retry envelope

Read state immediately before a command. Every lighting mutation requires:

```json
{"request_id":"0123456789abcdef0123456789abcdef","boot_id":42,"valid_until_ms":31000}
```

`boot_id` must match the current state. Set `valid_until_ms` to its `monotonic_ms`
plus at most 30,000; it must still be in the future when received. IDs are 32 lowercase
hex characters; generate a new random ID for each new intent. Retrying the **identical
envelope and payload** within that window returns the first success without renewing
an alert, saving settings again or cancelling newer alerts. Changed payloads conflict.
After the deadline, do not renew the same retry: inspect live state before issuing a
new intent. A reboot invalidates previous boot-bound requests and clears all overlays.

There are 32 live retry records. Full storage returns 429 rather than evicting a live
record. Reads never consume retry entries, write flash or reset state. No command is
automatically replayed after a reconnect. This is bounded retry safety, not an eternal
request ledger. Cancellation uses its own new request ID.

## Underlying light controls

Supply the envelope plus **all** these fields (use state `control` as a starting point):

```json
{"on":true,"brightness":0.64,"hue":180,"saturation":0.9,
 "mode":1,"transition_s":0,"persist":false}
```

- `brightness`: 0–1 of the existing safe range; 1 maps to firmware 0.125, not full
  hardware PWM. The 32/255 per-channel ceiling and saved channel calibration remain.
- `hue`: 0 ≤ degrees <360; `saturation`: 0–1. Alternatively replace both with
  `"rgb":[255,0,0]`. RGB channels must be integers 0–255; hue/saturation are derived,
  and the RGB maximum scales brightness. No color means a physical/spectral guarantee.
- `mode`: existing IDs 0 Steady, 1 Free Color Walk, 2 Breathing, 3 Pixel diagnostic,
  4 Manual calibration, 5 RNG activity, 6 Experiment status, 7 White-to-Color,
  8 Rainbow, 9 Fixed-N Color Outcome. Mode selection is explicit, not a hidden preset.
  Choose mode 0 to hold a requested RGB/HSV color. In a running walk, the starting-hue
  setting does not reset its accumulated state; HA color actions explicitly select mode 0.
- `transition_s`: 0–30, a finite output interpolation in RAM. It follows the current
  underlying target and does **not** change RNG rate, accumulation or saved walk
  smoothing. New control commands replace the manual transition/override slot.
- `persist:false`: changes the live underlying lighting until changed again or reboot.
  It is not an expiring alert and writes no NVS. `persist:true` requires the separate
  admin-enabled `allow_persistent` flag and saves through the existing settings writer.

On/off affects LEDs only. Mode changes initialize that mode's palette as existing
manual mode changes do; they do not reset the continuous walk or RNG stream. Controls
are blocked during any recording or active guided calibration. A later intentional
dashboard settings save persists the then-current merged settings, including prior
volatile lighting changes. Read the live state before choosing to save permanently.

## Temporary notifications and manual overrides

Supply the retry envelope plus all these fields:

```json
{"on":true,"hue":240,"saturation":1,"brightness":0.16,
 "transition_s":0,"duration_s":5,"priority":1,
 "pattern":"solid","bypass_quiet":false}
```

RGB can replace hue/saturation as above. Duration is 0.1–86,400 seconds, measured on
the device's monotonic clock. Transition must not exceed duration. Patterns: `solid`,
`pulse` (two-second cosine cycle), `flash` (one second on/one second off, 0.5 Hz).
These are explicitly requested notification patterns—not RNG-driven lamp modes.

Priority 0 uses one replaceable manual-override slot. Priorities 1 and 2 share four
alert slots. Higher priority wins; the most recent start wins at the same priority
(equal timestamps keep the first slot). Preempted alerts remain active only until
their original expiration; their clocks never pause or restart. Full alert storage
returns 429, even for an urgent request. There is no unbounded/deferred alert queue.

Cancel sends the envelope to `/cancel`; omit `target_id` to cancel all, or include
the specific alert's 32-hex `target_id` to cancel only that request. All alerts/transitions are volatile;
reboot never resumes them. At expiry/cancellation the renderer uses the **current**
underlying output, not a saved old hue, and never restarts acquisition/walk/palette.

### Precedence and quiet hours

1. Health/readiness/transmission protections: request black output before anything
   else. Failed transmission remains unknown, not proof of a physically dark lamp.
2. The active, admin-authorized guided calibration/test sequence.
3. Explicit priority-2 urgent alerts.
4. Priority-1 ordinary alerts.
5. Priority-0 manual overrides/control transitions.
6. Quiet-hours suppression.
7. Normal ambient output.

Quiet hours filter overrides unless their request explicitly sets `bypass_quiet:true`
**and** the administrator has allowed that priority category. Defaults deny bypass.
Thus a normal notification does not unexpectedly wake a sleeping room just because
it has a high priority. The Duo Details/Display board keeps its status-only behavior
and rejects smart-light commands; configure Home Assistant with the measurement board.
Merely selecting diagnostic mode 3 or 4 does not confer calibration-workflow privilege
or bypass quiet hours. Only the existing admin-authorized guided test gets that priority.

## State schema

`api_version` is 1. `device_id` is the existing stable pseudonymous hardware identity;
`credential_scope` on the lighting state route identifies `lighting` or `administrator`;
the Home Assistant adapter accepts only the lighting scope.
`firmware`, `boot_id`, `monotonic_ms`, `uptime_s`, `available`, `rng_healthy`,
`sample_count`, `recording`, `visual_audit`, and `details_display` describe operation.
`on`, `brightness`, `hue`, `saturation`, `active_mode` describe the latest effective
rendered command; `underlying_mode` and `control` describe the continuing ambient
settings. `effective_output` retains commanded/driver/wire RGB, transmission validity,
frame age and ID. It is commanded output, not a physical optical measurement.
`volatile_lighting` is set after a RAM-only underlying control command and cleared
by a successful lighting-settings save or reboot. The dashboard and HA expose this
distinction. It is a persistence marker, not a bytewise comparison of NVS contents.

`overrides` is the bounded list of active slots, with request ID, priority, pattern,
remaining seconds and selected state. `output_layer` contains the active layer/request, start/end/transition times in
monotonic microseconds, pattern and interpolation inputs. `active_overrides` includes
preempted but not expired entries. `schedule_suppressed` describes the schedule gate,
even if a permitted alert is bypassing it. `clock_valid` reports a usable wall clock.
`integration` includes enabled/persistence flags, credential presence and schedule
configuration, never credential contents. Short alerts can begin/end between polls;
use the full diagnostic trace for frame-by-frame auditing rather than HA history.

## Schedule and private configuration

Admin POST `/api/integrations` requires this complete object:

```json
{"enabled":true,"allow_persistent":false,"rotate_credential":false,
 "schedule":{"enabled":true,"start_minute":1320,"end_minute":420,"days":127,
 "timezone":"UTC0","allow_alerts":false,"allow_urgent":false,"allow_manual":false}}
```

Times are minutes after midnight; start/end must differ. `days` is a nonzero seven-bit
mask, Sunday=1 through Saturday=64. Overnight intervals belong to their starting day.
Intervals are start-inclusive/end-exclusive. Supported zones: UTC, US Eastern/Central/
Mountain/Pacific with current US DST rules, UK and Central Europe with current EU
rules. The dashboard supplies the exact supported POSIX strings; arbitrary IANA paths
or custom rules are not accepted in this initial version. Repeated fall-back minutes
are evaluated in both occurrences; skipped spring-forward minutes are not fabricated.

There is no battery-backed clock or internet-time dependency. After reboot, enabled
quiet hours fail **dark** until an admin POSTs `{"utc_seconds":1796860800}` to
`/api/integrations/clock` (replace with actual current UTC), or presses **Set clock
from browser**. A clock in 2024–2099 is accepted. Clock accuracy/drift remains an
apparatus limitation; no NVS write is made for clock-setting. DST uses the configured
local-time rules. The schedule continues without HA once a clock has been supplied.

Configuration writes NVS only on explicit admin save; token creation/rotation returns
`new_credential` once, masked in the dashboard. Rotation is an intentional admin
operation, not an auto-retried automation command. Configure/clock changes are blocked
during recording/calibration. A power failure can lose unsaved runtime state; never
infer acknowledgment from a disconnected HTTP request.

## Recording and independent replay

Underlying samples, palette state and study timing continue during LED blackout or
alerts. Locked studies require integration and schedule disabled before starting;
configuration cannot be enabled while such a recording is active. Ordinary control
changes remain blocked during recordings. Exploratory recordings started with these
features enabled declare `visual_policy: output-layer-intervals-v1` and retain initial
and changed output-layer intervals, command IDs, monotonic timing, transition/pattern
parameters and transmission status. They are marked descriptive-only by analysis.
Record `t_us` is relative to the trial's `start_us`; descriptor start/end times are
absolute monotonic times. Descriptor `end_us` is a deadline, not an optical off-time:
the next successful frame establishes the actual command change, and the footer
ends the recorded interval. Failed transmissions remain explicitly unknown.

Audit records are bounded to 64 changes and reserved storage. Exhaustion/write failure
stops the recording explicitly with a storage-error/incomplete result; it never drops
interventions silently. The raw trial still does not claim to store every LED frame.
The read-only diagnostic trace's `raw-attempts-commits-and-output-layers-v2` contract
adds independently replayable underlying and effective frame commands. Gaps fail
closed. Older trace/record contracts remain supported by the updated analysis tools.

For installation and working automation examples, see [Home Assistant](home-assistant.md).
