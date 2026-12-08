# Build and bundle reproducibility notes

## Host CMake / pinned cJSON

The host invariant tests fetch cJSON at immutable commit
`c859b25da02955fef659d658b8f324b5cde87be3`. Its `cmake_minimum_required(VERSION
3.0)` fails on CMake 4.5.1 after compatibility below 3.5 was removed. The host
test project now sets `CMAKE_POLICY_VERSION_MINIMUM=3.5` only on CMake 4.x before
configuring this pinned subproject; it does not edit/vendor-rewrite cJSON.

This was reproduced and verified in isolated build directories with CMake 4.5.1:

```sh
cmake -S firmware/test -B /tmp/cmake451-repro -DCMAKE_BUILD_TYPE=Debug
cmake --build /tmp/cmake451-repro --parallel 4
ctest --test-dir /tmp/cmake451-repro --output-on-failure
```

The host-side test run for this continuation used the pinned checkout in
`.tools/host-tests/_deps/cjson-src` as the fetched source. CMake 4.5.1 configured,
built all four native targets, and passed all four CTest cases after the policy
shim. No global CMake installation or board configuration was changed.

## Firmware and study bundle

Build with the repository-pinned ESP-IDF 6.1 checkout and the host tool location
explicitly selected (do not repurpose `HOME`):

```sh
IDF_TOOLS_PATH=/path/to/espressif/tools \
OML_IDF_PATH="$PWD/.tools/esp-idf" ./tools/build.sh
```

`tools/build.sh` reconfigures before building so the embedded commit/dirty flag,
IDF commit, dependency-lock digest and effective sdkconfig digest are refreshed.
The schema-2 writer records the full 32-byte ELF SHA-256 from the running
application descriptor. This is the ELF identity, **not** the SHA-256 of the
merged downloadable `open-mind-lamp.bin`; record that separate binary digest in
the host build manifest. Fresh configurations also request a full 64-character
ESP-IDF panic/core-dump SHA string. The tool hashes `sdkconfig` into provenance
but never exports its contents; ignored local `firmware/sdkconfig` files are not
overwritten by the workflow.

Study bundles use only Python's standard library. The bundle contains the exact
analysis/study tools and a source inventory, so a second verifier can run
`python3 source/analysis/src/study.py verify-bundle .` offline after extracting
it. Source/build hashes and report tolerances are outputs; they do not establish
physical acquisition or a trusted external timestamp.
