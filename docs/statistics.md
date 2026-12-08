# Random walk and statistics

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
Observed acquisition faults or incomplete finalization remain descriptive-only.
The writer declares raw-bit-only replay: nominal timestamps do not reconstruct
jitter-dependent commits, LED transmissions or optical output.

For mode 9, schema 2 additionally records one low-three-bit eight-way choice at
the first scheduled attempt of each fixed block. The analyzer verifies event
sequence, choice-to-raw-word mapping, hits/misses and block budget. When every
scheduled choice is recorded and the session has no acquisition/health/storage
fault, it reports exact binomial scoring under `p0=1/8`, a hit-fraction Wilson
interval, risk difference and predeclared sided tail. The exact score is
computationally recomputable, not proof that the RNG was uniform or physically
authentic. A missed/rejected choice or interrupted block stays in the record and
prevents a clean fixed-N score. In a locked color study, the CLI separately
compares session hit fractions within the preassigned matched pairs using the
same exact sign-flip/randomization method and user-locked policies as the bit
study. It never pools eight-way counts with bit counts or treats color pixels as
independent trials.

```
python3 analysis/src/analyze.py trial.ndjson
python3 analysis/src/analyze.py trial.ndjson --csv words.csv --raw words.bin
python3 analysis/src/analyze.py control.ndjson intention.ndjson --compare
```

CSV includes word/timing/health; raw binary is four-byte little-endian words.
Analyze bits LSB-first when order matters. These formats support independent
tools such as PractRand or dieharder, but a single short session has limited
test power. Passing any test suite never proves unpredictability or physical entropy.

`--compare` uses a separate `exploratory_comparison_eligible` flag: complete,
completed schema-1 or schema-2 control/intention records with the supported source
label, no observed health contradiction, and (for schema 2) committed finalization
and no acquisition fault. It reports exclusions and refuses incompatible
declared protocol, direction, settings, source or algorithm. Source/protocol labels
are not authenticated. Compatible inputs get a version-labeled pooled-bit
two-proportion normal approximation, still exploratory; it does not correct
multiplicity, pairing or session clustering and is never confirmatory evidence.
