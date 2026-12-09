# Contributing

Use small modules and native ESP-IDF facilities. Original contributions are
accepted under the MIT license; preserve upstream notices. Describe hardware
revision, IDF version, protocol effects and verification in changes. Never change
an existing physical board's saved calibration based only on another board.

Run `./tools/test.sh`, `./tools/test-web.sh` and `./tools/build.sh` as appropriate.
Keep acquisition separate from visualization and statistical interpretation;
changes to sampling, health checks or export format need explicit algorithm/schema
versioning and reproducibility analysis. Never make a deterministic stream appear
to be hardware entropy. Report the registered endpoint, uncertainty and protocol
deviations; a p-value alone does not describe a causal mechanism.

Hardware qualification follows `docs/validation.md`; include actual measurements
and distinguish them from simulations or mocks. Do not commit private flash
backups, tokens, Wi-Fi credentials, participant data or full onboarding logs.

## Documentation

Write for the person using or maintaining the feature. State current behavior,
commands, units, assumptions and validation in the nearest relevant document.
Keep caveats and pending physical checks in their canonical technical section;
link there rather than repeating them in the README or dashboard. Distinguish
measured values, synthetic fixtures, simulations and host tests, and update version
numbers and links when behavior changes.
