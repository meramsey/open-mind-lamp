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
Firmware VERSION remains 0.3.0 until a separately approved version-finalization step;
these development builds must not be distributed as the official 0.3.0 image.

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
