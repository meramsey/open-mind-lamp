# Open Mind Lamp Owner's Manual v0.3.1-dev.2

> Development dashboard supplement for the planned v0.3.1 update. Screenshots in
> this checkout reflect the proposed interface, not the immutable v0.3.0 assets.
> Firmware algorithms, calibration and recording formats are unchanged.

**A local, open-source light for exploration, observation and carefully planned experiments.**

![Original project rendering of the Solo and Duo fit-prototype enclosures.](../../hardware/enclosures/previews/hero.png)

Open Mind Lamp contributors · Development software edition 0.3.1-dev.2<br>
Enclosure design: 1.0-fit-prototype · Software license: MIT

This development manual explains the candidate dashboard and firmware. Illustrations are original project artwork; dashboard examples use synthetic demonstration data. Building or publishing software does not automatically update a lamp already in use.

<!-- TOC -->
## Contents

- [1. Meet your lamp](#1-meet-your-lamp)
- [2. First connection](#2-first-connection)
- [3. Your phone home screen](#3-your-phone-home-screen)
- [4. Choose a lighting mode](#4-choose-a-lighting-mode)
- [5. Visual settings and the three clocks](#5-visual-settings-and-the-three-clocks)
- [6. White-to-Color and Rainbow](#6-white-to-color-and-rainbow)
- [7. Calibration and engineering controls](#7-calibration-and-engineering-controls)
- [8. Recording and fixed-N color studies](#8-recording-and-fixed-n-color-studies)
- [9. Practical activities](#9-practical-activities)
- [10. Original Mind Lamp versus Open Mind Lamp](#10-original-mind-lamp-versus-open-mind-lamp)
- [11. Backup and upgrades](#11-backup-and-upgrades)
- [12. Troubleshooting and FAQ](#12-troubleshooting-and-faq)
- [13. Glossary and references](#13-glossary-and-references)
<!-- /TOC -->

## 1. Meet your lamp

Open Mind Lamp turns a Waveshare ESP32-S3-Matrix into a smoothly changing light. It uses 32-bit outputs from the ESP32-S3 SDK hardware random-number generator, with Wi-Fi active and power saving disabled. Sampling changes internal color state; a separate renderer sends commands to the 64 LEDs. A diffuser makes the matrix appear more like one light source.

The lamp runs without a browser or internet connection. The browser is a local remote control, not the source of its random decisions. There are no cloud accounts, subscriptions or tracking services.

The optional recorder preserves raw words, timing and integrity information for independent analysis. A striking sequence of colors is an observation, not by itself evidence of an influence on randomness. The [Experiment and Validation Handbook](experiment-validation-handbook.md) explains how to plan and audit a test.

![A Solo connects locally to a phone; optional Duo status travels directly between boards, not through the phone.](assets/system-overview.svg)

### Solo and Duo

**Solo** is one measurement/light board, USB supply, diffuser and enclosure. It can perform all ordinary lighting and recording functions by itself.

**Duo** adds a second ESP32-S3-Matrix as a Details/Display board. The measurement board acquires the experimental samples. The second board displays active, idle, stale or unpaired status; numerical telemetry is available in its browser dashboard. Duo is not two independent experimental streams and does not double the sample count.

The supplied Solo/Duo models are editable fit prototypes. Check the printed fit and cable routing before final assembly. Software telemetry has automated coverage; two-board RF, shared-power and final enclosure acceptance remain separate physical checks.

### What you need

- The supported **Waveshare ESP32-S3-Matrix**, not an arbitrary ESP32 board with a different LED pin.
- A reliable data-capable USB-C cable and regulated 5 V source with adequate current headroom.
- A ventilated diffuser/enclosure and access to USB, BOOT and RESET.
- An Android phone, iPhone, tablet or desktop browser on the lamp's local network.
- Your lamp's private AP password and admin token, provided during initial provisioning.

Initial DIY firmware installation requires the supported development host/toolchain. Once provisioned and supplied with its credentials, ordinary lighting, recording and downloads can be operated from a phone. Locked-study preparation and independent analysis use the host Python tools.

## 2. First connection

### Power and placement

1. Inspect the board and enclosure for trapped wires, pressure on components and blocked vents.
2. Connect USB power with the lamp on a stable surface. Start with low brightness and an uncovered or adequately ventilated board.
3. Keep liquids and conductive objects away. Do not wrap the board in fabric, foam or resin.
4. If there is excessive warmth, odor, repeated disconnecting or brownout behavior, disconnect power and investigate the supply/cable before continuing.

The software brightness limit reduces LED drive; it is not a thermal cutoff or a measurement of total USB current. White light draws more current than a single colored channel. See [hardware compatibility](../hardware.md) and the enclosure [print order](../../hardware/enclosures/PRINT_ORDER.md).

### Join the lamp's access point

1. Open the phone's Wi-Fi settings and choose **OpenMindLamp-XXXXXX**. The suffix is device-specific.
2. Enter its private AP password. It is different from the admin token.
3. Android or iOS may warn that this network has **no internet**. Choose to remain connected. If your phone keeps abandoning it, temporarily disable automatic switching to cellular or another Wi-Fi network using the phone's own settings.
4. Open your normal browser and enter **http://192.168.4.1/**. Use HTTP, not HTTPS. A captive-network mini-browser may have limited download support; use Chrome or Safari instead.
5. Enter the **admin token** under “Connect to your lamp,” then tap **Connect**.

The admin token is a 64-character private value. Never put it in a bookmark URL, public screenshot, issue report or command history. The dashboard keeps it in that tab's session storage; Disconnect removes it. The token is not stored in the theme/interface preference or an offline cache.

The browser also retains minimal local used-study-slot markers to discourage accidental request reuse. It does not automatically cache raw recordings or sensitive API responses. The host study ledger remains authoritative.

### Home-network access

In **Settings → Connect the lamp to home Wi-Fi**, enter a 2.4 GHz WPA2-Personal-compatible network and save. Mixed WPA2/WPA3 networks may work; WPA3-only and enterprise authentication are not supported by this profile. The lamp keeps its own AP active.

The dashboard/USB log shows its assigned LAN address and unique hostname, such as `openmindlamp-XXXXXX.local`. Bookmark the address for your own lamp. mDNS availability varies by router and phone; use the numeric LAN address if the hostname does not resolve.

On a Linux host, Docker or another local network may already route `192.168.4.1` elsewhere. Check the route before sending credentials:

```sh
ip route get 192.168.4.1
```

Use the verified LAN address instead, or ensure Wi-Fi is actually connected to the lamp AP. Do not assume that any page at a familiar private IP is your lamp.

### Recovering existing credentials

Ask the builder for the original private connection information. With authorized physical access, the USB onboarding log prints the existing AP password and token at boot. An Android USB-OTG serial terminal may be usable with compatible hardware; Safari on an iPhone does not provide a general USB serial onboarding workflow. A previously saved private token avoids needing USB for normal operation.

Opening a serial port or using a monitor can affect reset/control lines on some hosts. Do not inspect serial onboarding during a recording. Never erase NVS or factory-reset merely to recover an existing password.

## 3. Your phone home screen

The dashboard opens in **Simple** mode unless that browser origin already has an Advanced preference. The preference and light/dark theme are stored locally. They change the interface only—not device settings, random sampling, calibration or experiments.

Use the compact navigation at the bottom:

| Destination | What it contains |
|---|---|
| **Home** | Current commanded color, connection and freshness status |
| **Lighting Modes** | Mode, brightness, vividness, starting color and smoothness |
| **Experiments** | Recording status; Advanced exposes recording/study controls |
| **Settings** | Network setup and home-screen shortcut help |

<figure class="mobile-figure"><img src="assets/mobile-home.png" class="mobile-shot" width="320" alt="Phone Home screen with synthetic demonstration status, not a physical observation."><figcaption>Mobile Home. Synthetic interface illustration; no measured device results.</figcaption></figure>

The controls are designed for touch and keyboard use. The navigation moves out of the way while entering text on a narrow screen. Portrait and landscape layouts should not require horizontal scrolling. The interface respects reduced-motion preferences; the lamp's physical animation remains a device setting.

### Simple and Advanced

**Simple** exposes five ordinary lighting modes and visual settings. Apply sends only fields you edited in the current view. Simple is limited to enabled, mode, brightness, vividness, starting hue and smoothing. It does not silently rewrite sample rate, accumulation, sensitivity, palette thresholds, gains or wiring order. An untouched value is not rewritten just because a slider displays rounded steps.

Tap **Help** for explanations beside the lighting controls. The Apply bar stays at
the top of Lighting while scrolling and shows the number of unsaved changes.
It is disabled when there is nothing to save. Restart is under **Start the walk
over**, separate from Apply, and requires saved or discarded edits.

Simple brightness displays **0–100% of the existing safe range**: 100% maps to the
unchanged firmware value 0.125; 64% maps to 0.08. Advanced retains the raw PWM
percentage. **Fade smoothness** uses seconds (0–30), mapped to the same smoothing
parameter in milliseconds (×1,000). It changes the visible fade, never sampling.

**Advanced** exposes all ten modes, numerical protocol settings, hardware diagnostics, calibration, study controls and Duo. If an advanced mode is already active, Simple shows its current selection rather than silently replacing it. Switching views does not send an API mutation.

Unsaved lighting edits remain in the form through view changes and temporary network interruptions. Hidden advanced edits are not applied by a Simple save. Use **Reload lamp settings** to discard a draft and read the current live values, which may include temporary automation changes. **Temporary on lamp** means a RAM-only lighting command has occurred since the last settings save. A page reload/closed tab is not an unsaved-draft archive.

### Optional Smart Home and quiet hours

Use **Settings → Connect to Home Assistant** for the five-step checklist: enable
local control, create/copy the dedicated key, download/install the integration,
add the lamp in HA, then test the Light card and a temporary notification. The
[beginner installation guide](../home-assistant.md) includes the real version-matched
ZIP and exact folder layout; basic setup needs no YAML. Clipboard restrictions on
local HTTP have a manual Show/select/Copy fallback. Installation requires access to
HA's configuration directory, not a desktop for everyday lamp control.

The guided panel is a dev.2 source update. The separately authorized and deployed
8268d77/dev.1 image retains its original Smart Home panel; it was not replaced by
this UI update. Its equivalent Enable, Create/replace, Test and Cancel controls work
with the same API-v1 integration package.

<figure class="mobile-figure"><img src="assets/mobile-smart-home.png" class="mobile-shot" width="320" alt="Optional local integration setup and quiet-hours controls, synthetic demonstration."><figcaption>Local integration setup. No credential is included in this illustration.</figcaption></figure>

Open **Smart Home and quiet hours → Manage integrations and schedule**. Enable the
lighting-only API only if needed. Saving creates a dedicated private credential;
copy it into the optional Home Assistant integration, not an admin-token field.
Replacing the credential revokes its predecessor and cancels temporary output.
Ordinary status never reveals it. [Installation and automation examples](../home-assistant.md)
cover motion, doors, leaks and bedtime.

Quiet hours can darken the LEDs while random acquisition continues. Choose local
start/end times and one of the supported timezones; every day is the default.
After reboot, press **Set clock from browser**. Without a trusted clock, an enabled
schedule stays dark. No internet time server or Home Assistant connection is required
once the clock is set. Advanced day masks and alert-bypass permissions are expandable.

The five-second blue test is a temporary alert, not a new lamp mode. Cancellation
and expiry reveal the current underlying light without restarting its walk. Normal
Home Assistant changes use RAM and disappear on reboot; permanent changes require
a separately enabled permission and an explicit save. Keep quiet-hours bypass off
unless a specific automation needs it. Guided calibration/test output and device
protections take precedence. This is not a safety-certified alarm system.

Locked studies require automation and schedules disabled. Exploratory recordings
made with them enabled retain visual-intervention records and remain descriptive.
See the [versioned API](../smart-light-api.md) for bounded duration/queue limits,
priority, replay, permissions and the difference between transitions and RNG sampling.

### Home-screen shortcut, not an offline cache

- Android Chrome: browser menu → **Add to Home screen**.
- iPhone Safari: **Share → Add to Home Screen**.

The project supplies a small manifest and original icons. A local HTTP lamp does not provide the secure context required for a full service-worker PWA. There is no offline service worker or cached device-data store. The shortcut still needs the lamp reachable, and a new standalone tab may request the token again. A firmware upgrade requires reloading the dashboard; version changes lock mutations in an already-open older page.

## 4. Choose a lighting mode

| ID | Dashboard name | Intended behavior |
|---:|---|---|
| 0 | **Steady Color** | Holds the selected starting hue; does not wander |
| 1 | **Free Color Walk** | Continuous random walk around the hue circle; “Random Walk” in engineering diagnostics |
| 2 | **Breathing Light** | Timed brightness breathing over the continuing color walk |
| 3 | Individual pixel diagnostic | Sends the color command to one chosen LED index |
| 4 | Manual color calibration | Fixed color for manual observation; not the guided save workflow |
| 5 | Raw RNG activity | A pixel-pattern display of recent activity; not a statistical test |
| 6 | Experiment status | Fixed status coloring according to whether a trial is active |
| 7 | **White-to-Color** | Threshold-qualified windows reveal one of eight colors in four stages |
| 8 | **Rainbow** | Thresholded neighboring steps, white flashes and independent direct leaps |
| 9 | Fixed-N Color Outcome | A separate, fixed-budget color experiment endpoint |

The Simple selector emphasizes modes 0, 1, 2, 7 and 8. All original modes remain available in Advanced. No mode draws browser-generated random values to control the lamp.

### A first lighting walkthrough

1. Choose **Free Color Walk**.
2. Keep existing confirmed wiring/calibration. Start low for an uncovered-board check. The default is 64% in Simple, equivalent to 8% PWM in Advanced.
3. Set vividness near 90% and fade smoothness to **1.5 seconds** (1500 ms in Advanced) for a moderately soft fade.
4. Tap **Apply Settings**. Observe the lamp rather than treating the on-screen swatch as a light measurement.
5. Close the browser briefly; ordinary operation continues on the device.

<figure class="mobile-figure"><img src="assets/mobile-lighting.png" class="mobile-shot" width="320" alt="Simple Lighting screen. Values shown are an illustrative software fixture."><figcaption>Simple lighting controls. Help reveals parameter explanations; Apply is separate from Restart.</figcaption></figure>

### Apply Settings versus Restart Walk

**Apply Settings** persists selected values while preserving the continuous walk's accumulated state. A starting-color change does not reset an already-running walk; it does affect Steady Color directly. Sampling/accumulation changes commit the current pending window under its old sensitivity before the new schedule starts. Palette-parameter or mode changes create a new palette sequence.

**Restart Walk** is explicit. It returns the walk to the configured starting hue and records a reset boundary. It is not a new recorded trial, an erase, a calibration reset or a reboot. Starting a recorded trial has its own deliberate initialization rules. Controls are locked during an active trial or guided calibration.

## 5. Visual settings and the three clocks

| Setting | Default / range | What it means |
|---|---|---|
| Light on | On | Controls LED output; it is not an RNG stop switch |
| Brightness | 8%; 0–12.5% PWM | Physical command scale with a final 32/255 channel cap |
| Color vividness | 90%; 0–100% | Less saturation mixes toward white; palette stages also determine saturation |
| Starting color | 180°; 0–359° | Red 0°, green 120°, blue 240°; used by Steady Color and explicit walk initialization |
| Transition smoothness | 1500 ms; 0–30000 ms | Exponential fade time scale, not an exact “arrive after” timer |
| Sensitivity | 0.2° per net bit; 0–5 | Angular walk movement per accumulated excess of ones over zeros |
| Sample rate | 20 words/s; 1–100 | Rate of SDK random-word acquisition |
| Accumulation | 1000 ms; 10–60000 | Time between continuous-walk target commits |
| Animation | 30 frames/s; 5–60 | LED rendering refresh rate, independent of acquisition |

Changing **smoothness** changes how the visible output approaches a target. Changing **sample rate** changes when random decisions are available. They are not interchangeable. The display can still be fading toward an earlier target when another random decision occurs.

Simple shows a **color-family preview**: each commanded RGB channel is multiplied by 255 divided by the largest channel (an all-zero command stays black). This makes a low-PWM color visible on a phone; it is not a brightness measurement. Advanced retains the actual unscaled 8-bit command swatch and numerical RGB values. Gamma, channel gains, the diffuser, viewing angle and room light all affect physical appearance. Brightness percentages are drive settings, not calibrated luminous flux.

## 6. White-to-Color and Rainbow

### The palette

| Index | Name | HSV hue |
|---:|---|---:|
| 0 | Red | 0° |
| 1 | Orange | 28° |
| 2 | Yellow | 55° |
| 3 | Green | 120° |
| 4 | Cyan | 180° |
| 5 | Blue | 240° |
| 6 | Purple | 275° |
| 7 | Magenta | 315° |

Palette-index steps are counted as 45° for the indexed displacement statistic. These positions are not equally spaced HSV hue angles. A label's fair independent-selection probability is 1/8 under the ideal word model; correlated frames or Rainbow dwell times are not independent eight-way draws.

![Eight palette labels, neighboring directions and the separate direct-leap rule.](assets/palette-wheel.svg)

### White-to-Color

Mode 7 starts with a white saturation target. A complete qualifying window opens a color opportunity; the **next independent accepted word** chooses the label and is excluded from deviation windows. Further windows advance or retreat through four stages. Logical saturation targets are 0.25, 0.5, 0.75 and 1. A full activation counts once per excursion even if the state revisits stage four. Returning to stage zero closes the excursion.

![White followed by four increasing logical saturation stages; red is illustrative.](assets/activation-stages.svg)

White is a logical target, not a promise of an instantaneous optical change. With long smoothing, the command approaches white gradually and may receive another target before finishing the fade.

### Rainbow

Mode 8 chooses an initial color with an independent word. Completed windows below threshold hold position. A high net-bit window moves counterclockwise; a low window moves clockwise. A larger absolute deviation has priority: enter white for a specified accepted-word count, then use a new independent word to choose the destination. Leaps and adjacent displacement are counted separately. Long pauses in one color are normal; this is not a timer cycling through a rainbow.

### Advanced palette parameters

| Parameter | Default | Meaning |
|---|---:|---|
| Words per window | 16 | Disjoint healthy accepted-word windows |
| First/neighbor threshold | 48 net bits | First White-to-Color stage or adjacent Rainbow step |
| Additional threshold per stage | 16 net bits | White-to-Color thresholds are 48, 64, 80, 96 |
| Leap threshold | 96 net bits | Larger Rainbow deviation; must exceed the neighbor threshold |
| White hold | 16 accepted words | Followed by a separate destination-selection word |
| Palette target | Red, index 0 | Diagnostic scoring label; does not bias the generator |

Thresholds are even integers and must fit the window's possible net range of ±32 × window words. The fourth stage must fit too. Invalid combinations are rejected rather than silently corrected. Changing these protocol parameters during research changes the apparatus; do it before the plan is locked, not in response to attractive outcomes.

## 7. Calibration and engineering controls

Use Advanced for numerical sampling settings, pixel diagnostics, gains and RGB/GRB wiring. Keep a known good calibration unless the physical hardware or wiring changes.

### Guided wiring calibration

1. Make sure no experiment is active. Open Advanced → Guided RGB/GRB calibration.
2. Start the low-brightness test. It uses 2% PWM and unity test gains.
3. Report the **physical** red, green and blue observations. The browser swatch cannot identify swapped wiring.
4. Confirm red, green, blue, white, yellow, cyan and magenta under the proposed order.
5. Save only after all required observations match. Cancel or the 60-second inactivity timeout restores normal output without saving the proposed order.

Manual RGB ordering changes clear the confirmation flag. Red/green/blue gains range from 0.25 to 2 and default to 1; reduce an overly strong channel before increasing the others. Gains are visual balance adjustments, not a calibrated spectrum. The final per-channel ceiling remains active.

The diagnostic pixel index is 0–63 and selects one LED in mode 3. It helps inspect continuity/orientation; it does not redefine the board's physical geometry.

### Read the diagnostics

“Successful hardware samples” counts returned SDK words. “Net bits” means ones minus zeros. “Rejected readiness reads” and missed slots must remain visible in analysis. A health latch halts acquisition on a gross failure rather than inventing replacements. Frame IDs and successful transmission indicate commands sent to the LED driver, not measured light.

The Advanced panel shows the target hue, smoothed hue, final command, freshness, acquisition/window/render clocks and palette history. Its diagnostics and `/api/status.stack` expose main/HTTP stack minima in bytes for engineering inspection. A stale swatch means communication is stale; the standalone lamp may still be running.

<figure class="mobile-figure"><img src="assets/mobile-advanced.png" class="mobile-shot" width="320" alt="Advanced diagnostics in a synthetic interface example."><figcaption>Advanced diagnostics. Values are synthetic examples, not physical observations.</figcaption></figure>

## 8. Recording and fixed-N color studies

Ordinary lighting writes no continuous raw trial to flash. Recording is explicit and stores one retained trial at a time. Export and verify that record before clearing it. The dashboard protects an existing saved trial from accidental replacement.

### An exploratory recording

1. Open Experiments → Advanced. Decide the condition, direction, procedure and fixed count **before** starting.
2. Use a count from 32 to 4096 words. At the default 20 words/s, 1200 accepted words take about a minute under fault-free acquisition.
3. Enter a meaningful protocol label. “Intention,” “control” and “baseline” are study labels, not generator settings.
4. Start once. The device records independently if the browser closes.
5. Download the raw trial when stopped. Keep the original NDJSON file unchanged.
6. Analyze a copy on a host. Verify the export before using **Clear saved trial**, which is destructive and separately confirmed.

On a phone, check the browser's Downloads/Files location. If Safari opens a preview,
use Share → Save to Files and keep the original `.ndjson` content. A network error
does not delete the retained trial; retry the download after reconnecting, not Clear.

```sh
python3 analysis/src/analyze.py trial.ndjson
python3 analysis/src/analyze.py trial.ndjson \
  --csv samples.csv --raw samples.bin
```

Up to 31 buffered words may be lost on power failure. Interrupted files are retained, not silently resumed. Schema-1 recordings remain readable/exportable with their original metadata; missing legacy timestamps are not fabricated.

### Fixed-N Color Outcome, mode 9

This is separate from watching White-to-Color full activations. Choose a fixed number of blocks **M**, words per block, target index and sidedness before starting. Total attempts must be 32–4096. The first scheduled attempt of each block is the scored color choice. A rejected first attempt is logged as missed; it is never replaced by a later convenient word. Other words are recorded but drive decorative behavior rather than the scored endpoint.

![A block's first attempt is scored; the others are decorative and retained.](assets/fixed-color-block.svg)

For a locked paired study, use the [Experiment and Validation Handbook](experiment-validation-handbook.md) and host allocation/ledger tools. The mobile dashboard can load the generated JSON request and export its record, but it does not replace the host verifier or provide participant blinding.

## 9. Practical activities

These are ways to become familiar with the lamp. They are not predefined evidence of an effect, and they must not be mixed retrospectively into a confirmatory dataset.

![Activity planning cards: an individual interval, neighboring targets for a pair, and one shared group log.](assets/activity-cards.svg)

### Individual: observe the walk

Use Free Color Walk at comfortable brightness. Observe for a fixed two-minute interval without changing settings. Note whether the displayed target and the physical fade differ. Repeat with a different smoothing value in a separate, labeled interval. The comparison is about rendering, not a change in how random words are sampled.

### Individual or group: a color opportunity

Use White-to-Color with the default protocol. Choose a target label before a fixed interval. Use the stage diagram to distinguish initial selection, partial activation, full activation and retreat. Record all opportunities and returns, not just target hits. If several people observe, agree on a counting rule and appoint one recorder before beginning.

### Two people: neighboring directions

Use Rainbow. Agree which adjacent direction each person will watch and fix the observation duration. Count clockwise and counterclockwise steps separately from direct leaps. Do not count each video frame as a new outcome. A visible return to the same label may be a leap or a smoothed path; use diagnostic history to distinguish them.

### Group: shared reflection without scoring

Assign colors meanings for conversation or a quiet group activity. Make the meanings playful or reflective, not factual predictions or medical guidance. Keep decisions about safety, health or money independent of random lamp colors. If you later want to test a claim, write a new prospective protocol rather than choosing successful anecdotes from the activity.

## 10. Original Mind Lamp versus Open Mind Lamp

The Psyleron *Mind Lamp Owner's Handbook* v0.9 provides the organizational and behavioral reference for the two palette modes and several activities. Its illustrations and prose are not reproduced here. The [engineering parity matrix](../original-mind-lamp-feature-parity.md) remains the authoritative page-referenced comparison.

| Topic | Original handbook | Open Mind Lamp |
|---|---|---|
| Source | Described FET electron-tunneling REG | ESP32-S3 SDK hardware RNG under its RF-readiness contract; different hardware/source |
| Light | Four internal LEDs | 64 LEDs with a common command and diffuser; optical enhancement, not equivalence |
| Controls | Power-cycle selection and startup flashes | Local browser selection, persistent mode; no mode-identification flash |
| White-to-Color | Eight colors, four stages, return toward white | Behavioral match using published, adjustable window/threshold rules |
| Rainbow | Neighbor movement, occasional white/direct leaps | Behavioral match using explicit disjoint windows and independent destination draws |
| Parameters | Exact windows, rates, thresholds and hue coordinates undisclosed | Open defaults and exact algorithm/version; these are approximations, not recovered original firmware |
| Persistence | Unplug/replug alternates original modes | Selected mode survives power cycles; avoids accidental mode changes |
| Scoring | Target counts and approximate binomial discussion; blank probability cells in one Rainbow table | Exact color tails, paired protocols, independent replay and seeded null simulation |
| Evidence | Narrative and practical activities | Raw words, timing/faults, provenance, immutable exports and host attempt ledger |
| Duo | Not the implemented two-board system | Optional authenticated status telemetry, not an extra source of experimental observations |

The original `.05` diagram label does not reveal a full sequential stopping rule. Its exact firmware thresholds cannot be reconstructed from that label. Open Mind Lamp's four thresholds, HSV values, smoothing, word counts and null models are openly specified enhancements/approximations. “Inspired by” does not mean an identical source, optical response, timing distribution or statistical protocol.

## 11. Backup and upgrades

Before any operator-authorized firmware change, finish or stop an active session deliberately, export and verify retained data, identify the physical board, and retain a private full-flash backup. A backup may contain Wi-Fi credentials and admin secrets. It does not include eFuses.

The release has two distinct installation paths:

- **Application-only upgrade:** for an existing matching partition layout and compatible bootloader; writes the application at `0x10000` only.
- **Full installation:** for a deliberately provisioned board; writes the supplied bootloader, partition table and application. It is not a preservation shortcut for an unknown layout.

Use [firmware deployment instructions](../deployment.md), the release flash-address manifest and checksums. Do not use a full install or storage initialization merely because a dashboard connection fails. Restoring a full backup replaces settings and trials with their backup-time values and needs a separate recovery decision.

After an upgrade, reload the browser to receive matching assets. Verify firmware version, saved calibration, completed-record status, raw export and stable operation before new trials. Older applications may not understand newer saved settings; an application-only downgrade is not automatically safe.

## 12. Troubleshooting and FAQ

**The phone says “No Internet.”** This is normal on the lamp's private AP. Stay connected and open the explicit HTTP URL in a full browser.

**The page is unreachable.** Check power, the chosen Wi-Fi network and the numeric address. A LAN IP can change after DHCP renewal. mDNS or a host Docker route may select the wrong interface. Do not reset credentials before checking these.

**My token is rejected.** Check that it belongs to this lamp and is the admin token, not the AP password. Disconnect the browser before switching between different lamps at the same AP address.

**The connection drops while editing.** Your in-memory form edits are retained and controls lock while disconnected. The dashboard reconnects read-only. A timed-out save is not automatically resubmitted; check saved settings before deciding to retry.

**Why is Apply disabled?** The dashboard is not connected/loaded, an action is in flight, a trial/calibration is active, or the firmware changed underneath an open page. Reconnect or reload as appropriate; do not bypass an experiment lock.

**Why did the lamp hold one color?** Below-threshold palette windows can hold a color. Long smoothing can also obscure a recent logical change. Check healthy counters and freshness before assuming a fault.

**Why did my starting-color edit not restart the walk?** Apply preserves it. Use Restart Walk for an intentional reset; do not do so during a study.

**Why does the screen color differ?** The screen shows a command. Different displays, diffuser, light output, viewing conditions and wiring affect physical appearance. Use guided physical calibration for RGB/GRB order.

**The lamp resets or USB reconnects.** Retain logs privately and check supply/cable/host serial behavior. The dev.6 stack correction was tested, but early host USB reconnects had an unresolved cause. Opening serial can affect reset lines. Do not run an unattended experiment until your apparatus is stable.

**Can a statistical test prove intention changed the lamp?** No single striking result establishes causation. A fixed plan, complete attempt accounting, controls, uncertainty and independent replication are required; characterize the apparatus separately.

**Can I use both boards as two samples?** Not in the supplied Duo protocol. Only the measurement board acquires experimental data; the display repeats status.

**Can I clear a record after downloading it?** Only after verifying that the saved copy is complete and usable. Clearing removes the on-device retained trial; it is not part of ordinary connection recovery.

## 13. Glossary and references

| Term | Plain-language meaning |
|---|---|
| AP / STA | Lamp's own Wi-Fi access point / connection to a home router |
| Admin token | Private local dashboard authorization, separate from Wi-Fi password |
| RNG / SDK word | Random-number generator / a returned 32-bit software output |
| Net bits | Ones minus zeros in a group of words |
| Window | A fixed group used for one algorithm decision; not a browser frame |
| Stage / excursion | Logical White-to-Color activation level / one selection-to-return episode |
| Leap | White hold followed by an independent Rainbow destination, separate from an adjacent step |
| PWM / gain | LED drive scale / channel multiplier, not optical calibration units |
| NDJSON | One JSON record per line; the original export format |
| Provenance | Recorded source, firmware, configuration and apparatus context |
| Fixed N | Sample/attempt budget specified before observing outcomes |
| Pilot / confirmatory | Exploratory feasibility work / prospectively registered inference under stricter requirements |

- [Open Mind Lamp hardware evidence](../hardware.md), [API](../api.md), [validation status](../validation.md) and [stack budget](../stack-budget.md).
- [Original handbook comparison and reference provenance](../original-mind-lamp-feature-parity.md): Psyleron Owner's Handbook v0.9, 2009, printed pp. 3, 20–28 and 34–37.
- [Espressif ESP32-S3 RNG documentation](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html).
- [Experiment and Validation Handbook](experiment-validation-handbook.md) for source limitations, reproducible protocols, statistical references and templates.
