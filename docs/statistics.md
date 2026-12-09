# Random walk and statistics

## Deviation-driven palette scoring

Modes 7 and 8 use `window-deviation-palette-v2`. For `w` independent fair 32-bit
words, the exact probability of an absolute net threshold `T` is
`sum(C(32*w,k), abs(2*k-32*w)>=T) / 2^(32*w)`. The analyzer evaluates the integer
binomial recurrence before converting the result to a float. These are individual
window probabilities, not significance levels for an entire repeatedly monitored
trajectory.

White-to-Color reports selections, target selections, full activations (once per
excursion), target full activations, maximum stage, returns to white, and first
activation/target times. Selection words are disjoint from deviation words.
Conditional binomial p=1/8 tails apply to independent uniform labels when the
sampling/stopping and eligibility rules do not depend on the target label. The
analyzer reports them descriptively; optional stopping on a desired color changes
the sampling model. Zero observed arrivals have a null time, not a zero duration.

Rainbow reports signed adjacent displacement, step/leap counts, target arrival and
all transition times. One adjacent index is 45° on the abstract eight-way wheel;
HSV hue angles are not evenly spaced. Leaps do not contribute an invented angular
path. For each window, `P(leap)=tail(T_leap)`, each directional step has probability
`(tail(T_step)-tail(T_leap))/2`, and a hold has probability `1-tail(T_step)`.

Generate correlated-trajectory null distributions with:

```sh
python3 analysis/src/palette_dynamics.py --mode 8 --words 4096 --repetitions 1000 --seed 12345 > rainbow-null.json
```

Use `--settings settings.json` for a recorded configuration. Output records the
algorithm, SplitMix64-low32 generator, seed, budget, individual outcomes and
histograms. Simulations start with fresh health state, include the production
run/window health stopping rules and retain failed replicates. Time is measured
in accepted samples; first-event zero denotes censoring. Acquisition jitter/fault
delays require the actual exported timestamps, not division by a nominal rate.
Frames and consecutive Rainbow arrivals are correlated and are never independent
binomial trials. Locked bit studies retain their predeclared primary endpoint;
palette summaries appear separately in per-session accounting.

## Measurement and random walk

For each 32-bit unmodified SDK RNG word `w_i` returned by the application, define

```
k_i = popcount(w_i)
d_i = 2*k_i - 32
S_j = sum(d_i over accumulation interval j)
H_(j+1) = wrap_360(H_j + sensitivity * S_j)
```

Under independent fair bits, `E[d_i]=0`, `Var(d_i)=32`. For `m` words in an
interval the unwrapped hue increment has expectation zero and variance
`32*m*sensitivity²`. There is no modulo mapping of random integers to a bounded
range, and thus no modulo bias. Wrapping hue is a deterministic geometric
operation, not biased selection of random events.

Defaults (20 words/s, 1 s, 0.2°/net bit) give increment standard deviation
`sqrt(640)*0.2 ≈ 5.06°` per second-long interval. Changing sample rate or sensitivity
intentionally changes diffusion. Accumulation changes when moves occur. A frame
rate change does not acquire extra random words or multiply increments.

Target hue and rendered hue are separate. Applying ordinary settings preserves
the current target, rendered hue and pending history. If sensitivity, sample rate
or accumulation interval changes, the current pending window is first committed
under the old settings, then the new schedule starts. Brightness, saturation,
enable, mode and gains do not restart or discard the walk. Restart is an explicit
operation at the configured starting hue; a new trial also records an explicit
walk initialization. Boot ID, reset count/reason and elapsed time since the last
reset are reported separately from device uptime. A browser retry of the same
restart request is deduplicated within a bounded recent-request cache.

Each animation update follows the
shortest angular difference `delta ∈ [-180,180)` with

`hue += delta * (1 - exp(-dt / smoothing_time))`.

At zero smoothing the target is used directly. Animation is independent of
bit-count statistics; hue-only observations lose information through wrapping.
For an exact raw-sum replay,
`sum(d_i)=2*ones-32*words`; grouping nominal intervals by timestamps approximates
display targets. Actual accumulation/render deadlines have scheduling jitter and
are not recorded as frame events, so the export is not a pixel-perfect animation
replay. Scientific bit-count measurements are exactly reconstructible.

HSV chromatic components receive a single 2.2 gamma curve; brightness is then applied
as a physical PWM multiplier, followed by optional per-channel gains and one final
clamp/rounding step. Saturation/brightness/gains/visual modes never feed back
into RNG conditioning. At most 32/255 reaches any LED channel.

## Independent analysis

For `n=32*word_count` bits and `K` one-bits:

- expected `K = n/2`, standard deviation `sqrt(n/4)`;
- `z = (K-n/2)/sqrt(n/4)`;
- exact-distribution two-sided fair-binomial p-value:
  `min(1, 2*P[Bin(n,.5) <= min(K,n-K)])`;
- predeclared upper (`high`) or lower (`low`) one-sided tail;
- 95% Wilson interval for the one-bit fraction.

Binomial tails are evaluated with a log-PMF and recurrence summation in double
precision, not a Gaussian replacement. Extremely small tails can underflow to
zero; that means below floating-point resolution, not mathematical impossibility.
Tests compare the implementation with exact combinatorial sums for small n.
Intervals and p-values require their model assumptions; correlated bits reduce
effective sample size and can invalidate nominal significance.

The schema-1 analyzer validates the entire supported header/settings/sample/footer
shape, exact primitive types, value ranges, identifiers, enum values, relative
monotonic sample times, record order and count consistency. Header `start_us` is
absolute boot-monotonic time; sample `t_us` is elapsed time from session start.
They are not directly compared. Unsupported schemas, unknown fields and duplicate
JSON keys fail. Missing footers are interrupted, not completed. A malformed final
line is rejected unless `--recover-truncated` is explicitly used; salvaged data is
never eligible for fixed-N interpretation. Duplicate files/session IDs are rejected.
SHA-256 covers the exact original byte stream, including an incomplete tail.

Schema 1 lacks initial continuous-health run/window state, allocation references
and trustworthy source attestation. Therefore `health_consistent=null` and
`health_window_balance=unknown_legacy_window_alignment` mean unavailable/unknown,
not a pass. The analyzer flags only sample-health failures or a 64-identical-bit
run fully demonstrated within observed words as contradictions. Every schema-1
record is confirmatory-ineligible; useful descriptive analysis remains available.

Schema 2 replays the continuous health monitor from its recorded initial
run/window state, validates ordered acquisition fault/recovery events and
session-specific counters, and requires a firmware-committed export marker.
Observed acquisition faults and incomplete finalization remain descriptive.
Session exports contain raw words and scored choices; the separate bounded RAM
display trace captures jitter-dependent commits, frames and transmission results.

For mode 9, schema 2 records one low-three-bit choice at the first scheduled
attempt of each block. The analyzer checks event order, word mapping, hits/misses
and block budget. A complete schedule yields the p0=1/8 exact score, Wilson
interval, risk difference and predeclared tail under the independent-uniform
eight-way model. Score computability is separate from integrity and eligibility.
A missed/rejected choice or interrupted block prevents a complete fixed-N score.
Locked color studies compare paired session hit fractions with the exact sign-flip
test and user-locked policies. They never pool color and bit outcomes or treat
pixels as independent trials.

For a standalone audit, `exact_score_computable` describes whether recorded
choices support the calculation. `declared_study_status` reports the header value;
`study_bundle_verified` and `inferentially_eligible` remain false. See the
[study workflow](study-workflow.md) for bundle verification and eligibility rules.

```
python3 analysis/src/analyze.py trial.ndjson
python3 analysis/src/analyze.py trial.ndjson --csv words.csv --raw words.bin
python3 analysis/src/analyze.py control.ndjson intention.ndjson --compare
```

CSV includes word/timing/health; raw binary is four-byte little-endian words.
Analyze bits LSB-first when order matters. These formats can be tested with tools
such as PractRand or dieharder; short sessions provide limited test power.

`--compare` uses a separate `exploratory_comparison_eligible` flag: complete,
completed schema-1 or schema-2 control/intention records with the supported source
label, no observed health contradiction, and (for schema 2) committed finalization
and no acquisition fault. It reports exclusions and refuses incompatible
declared protocol, direction, settings, source or algorithm. Compatible inputs get
a versioned pooled-bit two-proportion normal approximation. It is descriptive and
does not adjust for multiplicity, pairing or session clustering; use the locked
paired-session workflow for that design.
