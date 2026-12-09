# Versioned palette modes

The continuous `Random color walk` (mode 1) is unchanged. Modes 7 and 8 use the
published palette below with deviation-driven transitions; mode 9 is the separate fixed-budget
eight-way protocol. All modes use the standard brightness, gamma, channel order
and saved calibration settings.

## Published palette v1

| Index | Name | HSV `(H°, S, V)` | Logical RGB at full saturation/value |
|---:|---|---|---|
| 0 | red | `(0, 1, 1)` | `#FF0000` |
| 1 | orange | `(28, 1, 1)` | `#FF7700` |
| 2 | yellow | `(55, 1, 1)` | `#FFEA00` |
| 3 | green | `(120, 1, 1)` | `#00FF00` |
| 4 | cyan | `(180, 1, 1)` | `#00FFFF` |
| 5 | blue | `(240, 1, 1)` | `#0000FF` |
| 6 | purple | `(275, 1, 1)` | `#9500FF` |
| 7 | magenta | `(315, 1, 1)` | `#FF00BF` |

The RGB column is the pre-gamma logical conversion at full saturation/value.
Brightness, gamma, channel gains/order and LED medium affect the final command.
Palette hues are not evenly spaced. The numerical table in
`firmware/main/lighting/color_modes.hpp` is authoritative. Index selection uses
the low three bits of a 32-bit SDK word; under uniform words, this mapping is
unbiased because eight divides 2^32 exactly.

## White-to-Color v2 (mode 7)

```text
WHITE_START (saturation 0)
  -> qualifying deviation window
  -> independent next word selects one of eight colors, stage 1 (0.25)
  -> qualifying windows advance to stages 2 (0.50), 3 (0.75), 4 (1.00)
  -> unsuccessful windows retreat one stage
  -> WHITE_RETURN at stage 0, then wait for another qualifying window
```

Stage saturation is multiplied by the user's saturation setting and smoothed on
the animation clock. The default thresholds are absolute net-bit deviations of
48, 64, 80 and 96 over disjoint 16-word windows. At stage four, another qualifying
window holds full color. Color selection words are separate from deviation words.
Counters distinguish selected colors from full activations and count a completed
excursion once, even when it revisits stage four.

## Rainbow v2 (mode 8)

The first accepted word selects the initial index. Each following 16-word window
sums `2*popcount(word)-32`. A positive deviation of at least 48 moves one position
counterclockwise; a negative deviation of at most -48 moves clockwise. Smaller
deviations hold. Both directions wrap modulo eight.

An absolute deviation of at least 96 takes precedence: the command flashes white
at the existing brightness/gain limits, holds for 16 accepted words, then uses an
independent word for a new palette position. The new color fades in. Ordinary hue
transitions take the shortest circular path. Signed angular displacement counts
adjacent steps at 45° per index; direct leaps are separate events.

The six `palette_*` settings configure windows, stage thresholds/increments, leap
threshold, white hold and target. Apply Settings preserves the continuous walk
and RNG health; changing the mode or these protocol parameters starts a fresh
palette sequence. Brightness, frame rate and smoothing adjustments preserve it.
Trials lock settings. Sampling, accumulation and rendering remain separate clocks.

Schema-2 exports identify `window-deviation-palette-v2` and include its settings.
Offline analysis derives transitions and scores from the raw words and actual
timestamps. The display trace additionally records frame and transmission events.
Version-1 archived traces remain replayable with their original word-count rules.
See the [handbook comparison](original-mind-lamp-feature-parity.md) for undisclosed
original parameters and intentional deviations, and [statistics](statistics.md)
for exact window probabilities and correlated-trajectory simulations.

## Fixed-N Color Outcome v1 (mode 9)

This is a separate scoring contract. Before starting, choose `M` blocks, a fixed
`B` scheduled acquisition-attempt budget per block, one target palette index,
sidedness, and protocol ID. The current on-device cap requires `M*B <= 4096`.
The first scheduled attempt in each block is the scored choice: `word & 7` maps
uniform 32-bit words to one of eight indices without modulo bias. That word is
not fed into either the ordinary walk accumulator or decorative palette state;
the remaining words may drive decorative display behavior. Choice/miss events
carry their block and acquisition-attempt index, and every block receives one
recorded or missed outcome. A rejected scored word is a miss, never replaced by
a later read. Saturation, visual notice, or threshold crossing does not control
whether a block counts. If a block is interrupted, the session logs its missing
choice and marks the budget incomplete.

For all scheduled blocks with valid choices, the offline analyzer reports exact
binomial scoring with `p0=1/8`, hit fraction, risk difference, Wilson uncertainty
and a direction-aware exact tail. This is confirmatory only under the independent
uniform-word assumptions and an externally registered, verified study plan.
Any acquisition fault, health contradiction, uncommitted storage finalization,
synthetic input or incomplete block leaves the score descriptive-only. Palette
hits are separate from bit-fraction outcomes and are never pooled with walk frames
or LED pixels.
