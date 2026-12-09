# Versioned palette modes

The continuous `Random color walk` (mode 1) is unchanged. Modes 7 and 8 use the
published palette below for decorative activation; mode 9 is the separate scored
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

## White-to-Color v1 (mode 7)

```text
WHITE_START (saturation 0)
  -> next valid SDK word selects one of 8 indices
  -> level 1 (0.25 saturation) for 16 accepted words
  -> level 2 (0.50) for 16 accepted words
  -> level 3 (0.75) for 16 accepted words
  -> level 4 (1.00) for 16 accepted words
  -> WHITE_RETURN (saturation 0)
  -> next valid word starts a new choice
```

The display saturation is each listed activation level multiplied by the user's
configured saturation. Choice/activation advances on accepted acquisition words,
not animation frames or elapsed-time deadlines. A reset/boot returns to white and
starts a fresh choice; settings changes that do not change mode preserve the
current palette state. No flashes or random timing are required.

## Rainbow v1 (mode 8)

The first valid word selects a random initial index. Each following group of 16
accepted words sums the same `net_bits(word)` contributions (`2*popcount-32`):
positive moves one index clockwise, negative one index counterclockwise, and a
zero tie holds. Both directions wrap modulo eight. The target moves directly to
the adjacent palette hue; the ordinary smoothing setting interpolates display
frames. Decisions use acquisition-word groups; animation remains on the separate
frame clock. There is no white-flash step.

White-to-Color and Rainbow decisions share acquisition words with the ordinary
walk. Their choices and frames are correlated; they are not mode-9 binomial trials.
Session exports do not store every rendered frame; the separate live display trace
records render timing and transmission events for offline replay.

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
