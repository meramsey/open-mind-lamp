# Locked study planning and offline verification

The recorder's ordinary workflow is exploratory. The host CLI can prepare a
versioned paired-block allocation and hash-chained ledger; the browser accepts a
single CLI-generated allocation request and the schema-2 record carries its plan
and allocation digests. The browser **does not validate a public registration**,
and the device's source/provenance strings are not authenticated. Public
preregistration still requires an independent registration service and a trusted
timestamp. Do not call a study confirmatory based only on a local hash.

## Plan requirements

`analysis/src/study.py` accepts only `open-mind-lamp-study-plan-v1`. It requires a
predeclared hypothesis/outcome/direction, fixed words per session and paired
blocks, source/firmware/apparatus/settings requirements, randomized direction and
condition allocation, sidedness/alpha/single-primary multiplicity/interval
method, fixed stopping and missing/fault/exclusion/replacement/deviation policies,
a user-specified minimum effect, a calculated power target, analysis environment,
and pilot/confirmatory status. The implemented design randomizes one control and
one intention session within each pair; both use the same preallocated high/low
direction. Direction is balanced across blocks. This is one deliberately narrow
design, not a claim that every study design is interchangeable.

The locked-plan CLI currently supports the direction-adjusted bit-fraction
outcome. The separate fixed-N eight-way color session is recorded and scored by
schema 2, but its M-block choices are not yet integrated into the matched-pair
study ledger/randomization analysis. Treat those color sessions as exploratory,
even with an external protocol, until that study-level integration is implemented
and independently reviewed.

Confirmatory status requires an external registration reference and a block
count meeting the CLI's approximate power calculation for the user's own minimum
effect. That calculation assumes independent fair bits, fixed word counts and no
faults/exclusions; it is a planning approximation, not evidence that the effect
is established or that the design has guaranteed power. The tool never supplies
an effect size for the investigator.

## Create the bundle before collection

Create a plan JSON using the exact field schema enforced by the CLI. The plan's
apparatus settings and `apparatus_manifest.json` hash must describe the actual
apparatus; keep unknown PCB, cable, viewing, supply or optical details explicitly
unknown. Then run:

`examples/study/study-plan.synthetic.json` and
`examples/study/apparatus.synthetic.json` are complete **synthetic software
examples only**. Their arbitrary 0.03 minimum-effect value is not established or
recommended; replace every synthetic field and supply an investigator-chosen
minimum effect before any real study. The example cannot be used with real exports.

```sh
python3 analysis/src/study.py validate study-plan.json
python3 analysis/src/study.py power study-plan.json
python3 analysis/src/study.py init-bundle study-plan.json \
  --apparatus hardware/enclosures/apparatus_manifest.json \
  --directory /safe/private/study-2026-01
```

The bundle contains the plan, full allocation/reveal, allocation commitment,
hash-chained append-only attempt ledger, actual apparatus manifest, exact
standard-library analyzer/study sources and an empty export directory. Allocation
uses a versioned HMAC-SHA256 counter/rejection stream with a revealed 256-bit seed;
it is independent of the lamp outcome RNG. Protect the allocation file if future
conditions must be concealed. Hashes are tamper evidence relative to a trusted
copy, not external timestamps.

## Run one assigned session

The request file contains only the next assigned condition/direction and digest
references. Mark the slot started, then generate its request once:

```sh
python3 analysis/src/study.py record /safe/private/study-2026-01 \
  --slot B0001-S1 --state started
python3 analysis/src/study.py api-request /safe/private/study-2026-01 \
  --slot B0001-S1
```

Load the resulting `requests/B0001-S1.json` file in the browser's locked
allocation request input and start recording. A refresh does not issue an RNG
read or create another observation. The browser does not expose treatment
blinding; participants who see their instructions are not double-blinded. Export
the saved trial from the lamp and verify the copy before ledger completion:

```sh
python3 analysis/src/study.py record /safe/private/study-2026-01 \
  --slot B0001-S1 --state completed --export /safe/exports/session.ndjson
```

Failures, nulls, missing sessions and deviations stay in the ledger. There are
no replacements in this implemented plan policy. Do not delete a board record
or replace a missing/failed slot just to make the planned count balance.
For a failed/aborted attempt with a saved export, use the same `record` command
with `--state failed` or `--state aborted` and `--export`; the bundle retains and
hashes the raw copy even when its parser rejects it. The verifier reports that
attempt and its parse/fault status while withholding complete-case inference.

## Verify and recompute offline

After all scheduled sessions, verify the bundle with the versioned scripts it
contains. Save the output once, outside the input bundle; it includes checksums,
analysis/source hashes, effect and interval, session/attempt accounting,
exclusions/fault behavior and exact or Monte-Carlo randomization result with its
Monte-Carlo standard error where applicable:

```sh
python3 /safe/private/study-2026-01/analysis/study.py verify-bundle \
  /safe/private/study-2026-01 --output /safe/results/study-2026-01.json
```

For a first-party verification archive, copy the expected result to
`results.json` inside the bundle only after successful verification. The verifier
then checks that expected output against a fresh recomputation within `1e-12`.
Analysis requires no lamp, network, private token, or chat context. The exact
randomization test flips treatment assignment within each paired block for up to
20 blocks; larger designs use a deterministic Monte-Carlo randomization test and
report its sampling error. Effect sizes use
`direction * (ones/bits - 0.5)` (high `+1`, low `-1`) and paired intention-minus-
control differences. The paired-t 95% interval uses published two-sided critical
values for 1–30 degrees of freedom and a large-df asymptotic expansion thereafter;
its method/version is recorded and it is supplementary/approximate at large df.
With fewer than two complete blocks it is reported as not estimable. The paired
randomization inference is the design-based test.

Any incomplete/faulted/excluded/missing slot makes the current all-complete
confirmatory analysis unavailable rather than silently dropping or replacing
it. Ordinary schema-1 and schema-2 exports remain descriptive/exploratory unless
their plan/allocation bundle verifies. Reproduction of this software bundle is
not replication of a physical effect; null and failed records remain part of the
report.
