# Original Mind Lamp feature parity

## Reference and scope

Reference: *Psyleron Mind Lamp Owner's Handbook*, Version 0.9, copyright 2009.
Page numbers below are the printed page numbers. The reference was recovered from
the [handbook mirror](https://paperzz.com/doc/7945553/mind-lamp-handbook); the PDF
SHA-256 is `0359b5c96e737f92a5afed69ddc8b1052cd7c9bc090a289303ba6de3fbadf392`.
The reference PDF is retained outside the repository, not redistributed here.

Open Mind Lamp implements the described color interactions on an ESP32-S3, using
an explicitly versioned open algorithm. The handbook does not disclose firmware,
sampling rate, window lengths, precise stage/leap thresholds, smoothing, or reset
rules. The implementation is behavior-level parity, not proprietary-firmware
equivalence. Physical acceptance is tracked in [validation](validation.md).
Page 22's diagram labels a `.05` boundary but does not specify its sequential test,
tail convention or other stage boundaries. It is not enough to reconstruct the
original stopping rule. Page 27's probability cells were also checked visually:
they are blank, not text lost during extraction.

## Comparison

| Documented behavior | Handbook | Open Mind Lamp | Classification |
|---|---|---|---|
| Standalone, powered ambient lamp | pp.3,19–21 | Local operation continues without browser or Internet | Implemented; physical power/thermal acceptance required |
| White-to-Color and Rainbow modes | pp.3,21 | Modes 7 and 8; other existing modes retained | Implemented |
| Unplug/replug alternates modes | p.3 | Browser selects a persistent mode; power cycling preserves it | Intentional deviation: avoids accidental mode changes and interrupted recordings |
| White or RGB startup flashes identify mode | pp.3,22,26 | Dashboard names the mode; no startup identification flash | Intentional deviation: preserve brightness/calibration and avoid conflating a boot with a recorded transition |
| FET electron-tunneling REG | p.20 | ESP32-S3 hardware RNG with RF readiness gate, raw-word export and continuous health monitor | Different source/hardware |
| Four internal LEDs | p.20 | 64 integrated LEDs, common RGB command and diffuser | Hardware enhancement; optical comparison requires measurement |
| Initial white until deviation | p.22 | Mode 7 waits for a threshold-qualified window | Implemented |
| Eight outcomes: red/orange/yellow/green/cyan/blue/purple/magenta | p.22 | Published palette v1; independent selection word, low three bits | Implemented; original exact chromatic coordinates undisclosed |
| Four increasing activation stages | p.22 | Four stages with separate net-bit thresholds; saturation targets 0.25, 0.5, 0.75, 1 | Implemented open approximation |
| Regression toward white when deviation is not sustained | p.22 | Each unsuccessful window decreases one stage; stage zero closes the excursion | Implemented open approximation |
| New color opportunity after return to white | p.22 | New qualifying window and fresh selection word | Implemented; rendering follows independent smoothing |
| Target achievements and total outcomes | pp.23–25 | Separate selection and full-activation counters; one full activation counted per excursion | Implemented; original definition of achieved saturation is ambiguous |
| Binomial scoring at p=1/8 | pp.23–24 | Exact tails for independent color labels; selected-count and completed-count results are separate | Implemented; corrects handbook normal-tail approximation and variance label |
| Time from white to color; target arrival | p.25 | Offline score uses acquisition timestamps; unfinished waits remain censored | Implemented |
| Random Rainbow initial color | p.26 | Independent initial selection word | Implemented |
| Adjacent high/low movement | p.26 | High moves counterclockwise; low clockwise; threshold-qualified disjoint windows | Implemented open approximation |
| Large short deviations trigger white flash and direct leap | p.26 | Higher threshold, bounded white sample interval, then independent destination word | Implemented open approximation |
| 45° per adjacent palette step | p.27 | Signed unwrapped palette displacement; actual HSV spacing remains distinct | Implemented |
| Displacement/time probability table | p.27 | Table is blank in the reference; exact per-window probabilities and seeded full-state simulations replace it | Original values unavailable; open null model provided |
| Color can remain unchanged for a long time | pp.28,35 | Below-threshold windows hold position; no timed rainbow cycle | Implemented |
| “Use the Force” target/return counting | p.34 | Mode 7 target, selection, full-activation and return counters | Supported activity; no extra mode |
| “Tug of War” neighboring targets | p.35 | Mode 8 direction and step history | Supported activity; handbook's three-minute average is not an implemented parameter |
| “Crystal Ball” user-defined meanings | p.36 | Users can assign meanings to palette colors | Activity, not an algorithm or built-in prediction endpoint |
| Background group observation | p.37 | Standalone modes plus optional raw recording | Supported activity |
| Research narrative, testimonials, warranty/contact | pp.7–16,29,41–46 | Technical source/method documentation and project licensing/support | Reference context, not firmware functionality |

## Algorithm contract

`window-deviation-palette-v2` uses disjoint windows of accepted healthy raw words.
For a window of `w` words, `net = 2*ones - 32*w`; under independent fair bits,
`z = net/sqrt(32*w)`. The default window is 16 words, the first threshold 48 net
bits, subsequent stage increments 16, direct-leap threshold 96, and white-flash
hold 16 accepted words. All six protocol settings, including target color, are
saved in NVS and schema-2 session headers. Thresholds are even integers within the
window's possible range; the leap threshold must exceed the neighbor threshold.

White-to-Color qualifies stage one using a complete window, then selects its color
with the next accepted word. That word is excluded from deviation windows. Each
later window either advances one stage (if its threshold is reached), holds full
color (at the top threshold), or retreats one stage. Full activation counts once
per excursion, even if the state revisits stage four. Returning to stage zero
discards the old color; the next threshold-qualified window begins a new selection.

Rainbow uses an independent initial word. Each completed window holds, moves one
neighbor, or enters white. A leap takes priority over an adjacent step. White lasts
the configured number of accepted words; the following independent word selects
the new position. Leaps are counted separately from unwrapped adjacent displacement.

The visual renderer smooths hue on the shortest circular path and saturation
exponentially. Sampling drives every state transition; rendering neither draws
random words nor changes statistical state. “White” in the state machine means a
zero saturation target; the physical command approaches it at the configured
smoothing rate. A new logical activation can occur before a slow fade finishes.

## Recording and inference

Raw words and acquisition times remain unchanged. Schema-2 exports identify the
new algorithm and all parameters; offline analysis reconstructs its state,
transitions, scores and durations. Existing version-1 traces retain their original
replay rules. Faults and rejected/missed attempts remain in the existing integrity
record; no replacement word is fabricated.

Locked bit studies may use either palette display with the complete settings
locked in their apparatus plan. Palette summaries are secondary exploratory
outputs; the plan's predeclared bit endpoint remains unchanged. The distinct
Fixed-N Color Outcome protocol and its paired analysis remain mode 9. New palette
metrics are not silently substituted for either existing primary endpoint.

For correlated Rainbow trajectories, use the complete algorithm's seeded null
simulation, not a binomial model of frames. The null model includes initial draws,
white holds, leaps and adjacent steps. Actual delay/jitter comes from exported
timestamps; fixed-rate simulations describe accepted-sample time, not faulted
wall-clock time. See [statistics](statistics.md) for calculation conventions.
