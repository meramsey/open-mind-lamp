# v0.3.1 mobile usability review

Base: `35cf408ab782729738a55adf595f5dbf8155d456`, including the owner's GitHub README
revision. README is deliberately unchanged. This is development work, not a release.

## Already implemented in v0.3.0

Simple/Advanced and theme preferences are local; view switching sends no mutations.
Simple applies only edited lighting fields. All advanced recording, calibration,
palette, sampling and Duo controls remain present. Polling preserves drafts and
locks mutations on disconnection, trial/calibration activity or firmware/identity
change. Mutations have in-flight guards. Assets/API use no-store; the manifest and
icons support home-screen shortcuts without a service worker. AP/no-internet,
home-network and private-token onboarding are already documented.

## Observed problems and changes

| Before | Improvement |
|---|---|
| Apply below the viewport after brightness edits at every reviewed size | Sticky Lighting action bar, draft count and no-change disabled state |
| 844px landscape used cramped two-column layout | Single column below 1000px; desktop navigation above content |
| Tall color card and raw frame-age details in Simple | Compact color/status card and plain freshness text; technical values retained in Advanced |
| Brightness 0–12.5% confused ordinary adjustment with hardware drive | Simple 0–100% of the same safe range; no change to saved parameter or cap |
| Fade required typing milliseconds | Seconds slider with exact milliseconds counterpart; no sampling changes |
| Restart available with unapplied starting-color edits | Separate expandable Restart action locked until edits are applied/reloaded |
| Small checkbox target, unmarked navigation and scroll-sensitive sliders | Larger label hit region, active section underline and cancelled-touch draft restoration |

No artificial rainbow animation, new preset, device API or scientific-engine change
was introduced. Existing AP/shortcut/security behavior is retained, not reimplemented.
The initial mobile-only review retained VERSION 0.3.0. The subsequent authorized
smart-home/schedule development now uses 0.3.1-dev.1; neither is an official release.

## Reproduce the UI review

After building native fixtures and installing the existing Playwright environment:

```sh
PLAYWRIGHT_BROWSERS_PATH="$PWD/.tools/browsers" \
  .tools/web-venv/bin/python tools/capture-mobile-review.py \
  --output /tmp/opencode/mobile-review
```

The tool uses synthetic localhost fixtures only. It captures onboarding, Home,
Lighting, drafts and advanced long forms at 320×740, 390×844, 844×390, 768×1024 and
1280×900 in Chromium, Firefox and WebKit, with overflow/page-error checks and Apply
geometry. Real Android/iOS browser chrome, safe areas and keyboards still require
physical-phone acceptance; engine emulation is not that testing. No lamp is accessed.

## Smart Home extension

The optional **Smart Home and quiet hours** card follows the other settings. Its
collapsed panel keeps normal lighting uncluttered. It reads configuration only when
opened, preserves configuration drafts, masks one-time integration credentials,
and offers a low-brightness test plus per-alert/all-alert cancellation. Logout and
authentication failure forget the displayed credential; a late response cannot
repopulate it after logout. The review capture tool now includes this sixth screen.

Use the [Owner's Manual](manuals/owners-manual.md#optional-smart-home-and-quiet-hours)
for phone setup and the [Home Assistant guide](home-assistant.md) for installation.
Quiet-hours permissions and persistence are explicit owner choices, not automatic
side effects of connecting Home Assistant or opening the panel.

## Guided Home Assistant onboarding (dev.2 source)

**Connect to Home Assistant** is linked from Settings and Smart Home. Its five-step
checklist separates verified local API support from the user's confirmations that
files were installed and HA controls work. Enable/key creation preserve the live
schedule, not unsubmitted form drafts. Key creation is masked, guarded against
duplicate clicks and stale authentication, with clipboard and manual-copy paths.

The download is a checked-in ZIP built from commit8268d77's integration sources;
its manifest hashes every member. The guide explains the required configuration
folder access, numeric LAN address, unsupported automatic discovery/HACS install,
and the distinction between a local notification test and a verified HA connection.
This source UI is not included in the independently authorized8268d77/dev.1 firmware
already deployed to the Solo. No newer image was flashed.
