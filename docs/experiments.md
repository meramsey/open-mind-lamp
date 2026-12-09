# Experiments and reproducibility

## Experimental design

To record a handbook-style session, choose White-to-Color or Rainbow, set the
target and deviation parameters, then start a fixed word-budget trial. Export and
run `python3 analysis/src/analyze.py trial.ndjson`; `palette_score` includes the
versioned parameters, derived transition history, target/full-activation counts,
returns, displacement and actual acquisition-time durations. Rejected attempts and
faults remain in the session integrity record. Mode 9 remains the distinct fixed-N
eight-way protocol. For allocated bit trials, lock the palette settings in the
apparatus plan; palette metrics are secondary outputs, not a replacement endpoint.

The recorder saves raw SDK RNG words, session settings, health state, timing,
allocation references and acquisition faults. Confirmatory analysis depends on the
predeclared protocol, source assumptions and complete records. The handbook's
example of at least 25 hits in 100 independent one-of-eight trials has exact
fair-null probability 0.00047820478606083424 (about 1 in 2,091); its printed
0.000079 is incorrect, and its quantity labelled variance is a standard deviation.

- National Academies, [Reproducibility and Replicability in Science, ch. 6](https://www.nationalacademies.org/read/25303/chapter/6) and [ch. 7](https://www.nationalacademies.org/read/25303/chapter/7).
- Center for Open Science, [TOP Guidelines](https://www.cos.io/initiatives/top-guidelines).
- American Statistical Association, [statement on p-values](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf).
- Nosek et al., [The preregistration revolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC5856500/).
- Espressif, version-matched [ESP-IDF 6.1 ESP32-S3 RNG documentation](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html).
- NIST, [SP 800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final), for entropy-source assessment methodology.

## Session workflow

1. Before viewing results, write a protocol: hypothesis, device/firmware, condition
   allocation, fixed sample count, primary statistic/direction, number of sessions,
   timing, exclusions, multiplicity adjustment and stopping rule. Archive it externally.
2. Configure lamp settings before recording. Keep brightness, RF conditions,
   supply, enclosure, sample rate and environment matched between conditions.
3. Choose `baseline`, `control` or `intention`; predeclare more one-bits (`high`)
   or fewer (`low`). Enter a protocol/preregistration identifier (1–160 characters).
4. Set 32–4096 words. At default 20 words/s, 1200 words is approximately one minute,
    4096 words approximately 205 seconds. Each raw SDK word contains 32 bits;
    these are application-returned SDK outputs, not direct physical-noise readings.
5. Start. The browser may close; firmware stops on the planned word count.
   Settings are locked. Starting a trial explicitly resets the walk to its
   recorded starting hue; the continuous RNG health monitor is not reset.
6. Download the raw trial. Run the offline audit and save its SHA-256 alongside
   the unmodified file. Copy it to independent storage before clearing the lamp.
7. Collect all preregistered sessions including negative/null results. Do not
   discard “bad looking” runs. Record technical failures and early stops separately.

The ordinary form uses the operator-selected condition. For allocated sessions,
the host CLI creates the paired plan and request; the browser submits only that
request. Allocation is visible to the operator. The color-hit endpoint has its own
locked plan and paired analysis. The Details/Display board receives status only;
the measurement/light board remains the sole session source. Production source
selection is fixed to the ESP32-S3 hardware RNG.

Ordinary settings changes outside a trial preserve the live walk. A change to
sensitivity/sample rate/accumulation first commits pending words using the old
setting, then begins the new sampling schedule; other display adjustments do not
discard pending walk history. Explicit Restart walk resets only the walk, is
unavailable during a trial/calibration, and records a bounded idempotency key,
boot ID, reset count/reason and monotonic elapsed time. Changing the configured
starting hue affects future restarts and does not reset the current walk. Boot
and trial initialization have separate reset reasons.

## What is recorded

New exports use schema 2. The header preserves schema 1 settings and raw-word
fields, plus source commit/dirty flag, running ELF SHA-256, SDK/dependency/config
hashes, pseudonymous device and boot IDs, observed model/PCB marking, initial walk
state and continuous-health run/window state. Client UTC is self-reported;
acquisition timestamps are monotonic. Unallocated sessions use
`exploratory_unplanned` status.
The API also reads legacy schema-1 files without silently upgrading them.

## Optional Duo status link

Duo uses two explicit roles: `measurement_light` remains the sole RNG/session
authority; `details_display` never calls the acquisition source and displays only
remote status using low-brightness green/active, blue/idle, amber/stale and
red/unpaired colors. Pair over a trusted local admin connection using reciprocal
STA MAC addresses and the same 128-bit key on both boards. Generate and retain the
key in a password manager; do not put it in logs or repository files. Provisioning
uses the lamp's WPA2 AP. NVS stores the key in device flash.

ESP-NOW uses encrypted peer links; each fixed 72-byte v2 little-endian message
also carries HMAC-SHA256-128. Frames bind protocol/role, sender identity, boot ID,
per-boot sequence, session epoch/ID, monotonic timestamp and status counters. The
sequence remains monotonic across sessions. A later higher-epoch frame recovers a
lost session-boundary update; retired epochs and recent boot IDs are rejected.
Receive buffering is fixed at eight frames. Duplicate/out-of-order frames, invalid
versions/peers, authentication failures and sequence gaps are accounted. Retries
reuse the same sequence; heartbeats refresh display status. Status becomes stale
after three seconds and never enters session data or study analysis. Both boards
must run v2 firmware. Physical pairing, RF/channel coexistence, reconnect, shared
USB power and display behavior are validated separately.

Each raw-word record includes its sequence index, elapsed session time, SDK word,
scheduler lateness, missed slots and replayed health result. Acquisition-fault and
recovery events preserve the fault history; the footer records counts and stop
reason. Files are staged as `.part` and committed after footer write/sync, close
and rename. Export adds a finalization marker to committed schema-2 records; partial
files remain available for diagnosis.

Session exports record raw bits and fixed color choices, not every animation
frame. The read-only display trace is a separate bounded RAM stream; collect it to
the host for replay of commits, timing-dependent rendering, palette state, RGB
commands and transmission results. Missing trace events fail replay. Analyze hue
movement from raw words because wrapping and smoothing hide cumulative changes.

## Important analysis choices

Predeclare the primary endpoint, stopping rule, health-failure handling, exclusions
and multiplicity before collection. Do not stop at a favorable live statistic or
resample until the health monitor passes. Early/faulted trials remain in the ledger
and are unavailable to the locked fixed-N analysis. Comparisons should use the
randomized session/block unit and account for session timing, radio activity,
temperature, drift and carryover. The pooled-bit comparison is exploratory; the
locked paired-session analysis is the study endpoint. Public hashes need an external
trusted reference to establish when a copy was recorded.
