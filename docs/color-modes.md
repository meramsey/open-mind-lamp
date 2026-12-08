# Versioned palette modes

The existing continuous `Random color walk` (mode 1) retains its prior meaning.
The following decorative modes are Open Mind Lamp design decisions, not exact
reproductions of the Psyleron handbook. They do not add a significance display or
turn LEDs/frames into independent trials. Normal brightness ceilings, gamma,
channel gains/order and user calibration still apply.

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

The RGB column is the pre-gamma logical sRGB conversion at full saturation/value,
not a measured optical output. Brightness, the existing 2.2 gamma mapping, channel
gains/order and display medium change the final command or perceived light. The
index wheel has eight equally likely conceptual positions, but the actual
named RGB/HSV colors are not equally separated by 45° hue. The source-level
palette in `firmware/main/lighting/color_modes.hpp` is the numerical authority.
Index selection uses the low three bits of a 32-bit unmodified SDK word; under
the stated uniform-word assumption, eight divides 2^32 exactly, so this mapping
has no modulo bias.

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

White-to-Color and Rainbow decisions share the production acquisition stream
with the ordinary walk and are decorative only. Their frames are correlated and
are not valid 1/8 binomial trials. Schema 2 is raw-bit replay only; it does not
record every jitter-dependent render/transmission, so exact animation replay is
not claimed. Optical matches remain measurements to perform.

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
hits are separate from the existing fair-bit outcomes; they cannot be pooled with
walk frames, LED pixels, or the bit-binomial statistic. A visual color command is
not a calibrated optical measurement.
