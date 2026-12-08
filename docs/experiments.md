# Experiments and reproducibility

## Interpretation and external references

This recorder supports descriptive data collection, not a validated intention
effect study. Software causality, computational reproducibility, independent
replication, RNG source validation and causal effect inference are separate
claims. RNG output is not a direct measurement of raw physical noise, and a
passing health/battery check is not certification. The handbook example of 25+
hits in 100 independent one-of-eight trials has exact fair-null probability
0.00047820478606083424 (about 1 in 2,091), not its stated 0.000079; its quantity
labeled variance is a standard deviation. Those errors are not used here.

- National Academies, [Reproducibility and Replicability in Science, ch. 6](https://www.nationalacademies.org/read/25303/chapter/6) and [ch. 7](https://www.nationalacademies.org/read/25303/chapter/7).
- Center for Open Science, [TOP Guidelines](https://www.cos.io/initiatives/top-guidelines) (guidance, not certification).
- American Statistical Association, [statement on p-values](https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf).
- Nosek et al., [The preregistration revolution](https://pmc.ncbi.nlm.nih.gov/articles/PMC5856500/).
- Espressif, version-matched [ESP-IDF 6.1 ESP32-S3 RNG documentation](https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32s3/api-reference/system/random.html).
- NIST, [SP 800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final) (entropy-source assessment guidance; this project is not NIST-certified).

The lamp is an exploratory random-event-generator platform inspired by historical
mind-lamp experiments. It does not assume that intention can influence hardware
randomness. An unusual statistic is not an established mechanism or causal result.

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

The ordinary form's condition is explicitly chosen and visible; it does not
implement blinding or allocation. The separate host study CLI supports a narrow
paired, direction-blocked bit-outcome allocation and the browser can load one
assigned request. This is not public preregistration or participant blinding;
keep the allocation private when concealment is needed and register the protocol
externally. Fixed-color hit fraction now has a separate locked study outcome and
paired randomization analysis; it is not pooled with the bit-fraction statistic.
The separate Duo Details/Display board receives authenticated informational status
only; it contributes no RNG words to the measurement stream. Raw source selection
is fixed to hardware in production.

Ordinary settings changes outside a trial preserve the live walk. A change to
sensitivity/sample rate/accumulation first commits pending words using the old
setting, then begins the new sampling schedule; other display adjustments do not
discard pending walk history. Explicit Restart walk resets only the walk, is
unavailable during a trial/calibration, and records a bounded idempotency key,
boot ID, reset count/reason and monotonic elapsed time. Changing the configured
starting hue affects future restarts and does not reset the current walk. Boot
and trial initialization have separate reset reasons.

## What is recorded

New exports use schema 2. The header preserves schema 1's complete settings and
raw-word contract, plus source commit/dirty flag, the running ELF SHA-256 and its
recorded hex-length, SDK commit, dependency/config hashes, pseudonymous device ID,
boot ID, observed model/PCB marking, initial walk state, and the
continuous health algorithm's exact run/window state. Client UTC remains
unverified; acquisition times are monotonic. The study section explicitly says
`exploratory_unplanned` until a validated external plan/allocation workflow exists.
The API also reads legacy schema-1 files without silently upgrading them.

## Optional Duo status link

Duo uses two explicit roles: `measurement_light` remains the sole RNG/session
authority; `details_display` never calls the acquisition source and displays only
remote status using a low-brightness green/active, blue/idle, amber/stale,
red/unpaired indicator. Pair over the trusted local admin connection by entering the peer's
STA MAC and the same 128-bit key on both boards. Generate one privately (for
example, with a password manager); do not paste it into chat, screenshots, shell
history, or repository files. It is provisioned through the existing local HTTP
admin API, so configure only on the lamp's WPA2 AP or another trusted network.
The key is stored privately in NVS but storage-at-rest encryption is not claimed.

The v1 ESP-NOW peer is encrypted with that key, and every fixed 64-byte
little-endian message has an HMAC-SHA256-128 tag. Messages bind protocol/role,
sender identity, boot ID, session ID, sequence, monotonic timestamp, sample count
and a descriptive health counter. Receive buffering is fixed at eight frames;
duplicate, out-of-order, invalid, wrong-version, wrong-peer, wrong-session,
authentication failures and sequence gaps are rejected/accounted. A lost send is
retried with the same sequence; repeated heartbeats restore freshness without
duplicating an experimental observation. After three seconds without an accepted
message, the details display marks its status stale. This telemetry is explicitly
outside session data and cannot contribute measurement words, study allocation,
outcomes, or optical evidence. Physical pairing, Wi-Fi channel coexistence,
loss/reconnect, shared USB power and display behavior still require two-board
validation.

Each raw-word record includes sequential index, elapsed session microseconds,
unsigned SDK word, scheduler lateness, missed slots and replayed health result.
Acquisition-rejected, source-unready and recovered events preserve sequence and
session counters; recovery never clears an earlier fault. The fixed-N reader
keeps such records descriptive-only. Footer records counts, fault history and
stop reason. Files are first written as `.part`; only after footer write/sync,
close and rename do they become committed. The export endpoint appends an explicit
finalization marker only for committed schema-2 files. Partial files are retained
but cannot be mistaken for clean completions. This ordering reduces ambiguity; it
does not promise absolute power-loss atomicity or filesystem durability beyond
the storage stack's guarantees.

Schema 2 is raw-bit replay only. It does not record every jitter-dependent
accumulation/render/transmission event, so it cannot promise pixel-exact display
reconstruction. Missing/failed display transmissions remain a physical/display
validation issue, not an assumption of exact replay.

Browser color is illustrative, not calibrated colorimetry. Raw words and bit
counts are the primary measurements, not screenshots, hue alone, or visual impressions.
Hue wraps and smoothing obscure large cumulative motion; analyze raw data.

## Important analysis choices

Use fixed-N, preregistered primary endpoints for confirmatory inference. Repeatedly
checking a live z-score and stopping at a favorable excursion invalidates an
ordinary fixed-N p-value. The dashboard deliberately reports diagnostic fractions
without a live significance claim. Early/failure-stopped trials receive descriptive
statistics but are marked ineligible for fixed-N interpretation by the analyzer.

Basic health monitors themselves impose a failure stopping rule. Keep every such
failure and specify handling before data collection; do not quietly resample until
the RNG passes. Very broad limits make fair-source failures unlikely but do not
remove the selection issue in principle.

Control comparisons must consider session/time clustering, temperature, radio
activity, device drift, optional stopping, carryover and multiple comparisons.
The included pooled-bit comparison is **exploratory**, not a substitute for a
randomized session-level analysis. Independent replication should use new runs,
published code/configuration and the same protocol. Public hashes detect later
changes only if anchored externally; the device journal is not a signed,
tamper-proof laboratory record.
