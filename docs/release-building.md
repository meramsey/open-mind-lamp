# Reproducing the v0.3.0 release

Use the `v0.3.0` source tag, the pinned ESP-IDF 6.1 checkout/toolchain and an empty
output directory. No command below accesses or flashes an ESP32 board.

```sh
./tools/test.sh
./tools/test-web.sh
bash tools/build-reproducible.sh ../oml-build-a
bash tools/build-reproducible.sh ../oml-build-b
cmp ../oml-build-a/open-mind-lamp.bin ../oml-build-b/open-mind-lamp.bin
cmp ../oml-build-a/open-mind-lamp.elf ../oml-build-b/open-mind-lamp.elf
cmp ../oml-build-a/bootloader/bootloader.bin ../oml-build-b/bootloader/bootloader.bin
cmp ../oml-build-a/partition_table/partition-table.bin ../oml-build-b/partition_table/partition-table.bin
```

Install the pinned environment first using the getting-started guide if needed;
setup may enumerate USB permissions and is not part of this software-only recipe.
The build helper refuses dirty sources or
an existing output directory. Set `IDF_TOOLS_PATH`/`OML_IDF_PATH` when reusing an
installation outside the defaults. ESP-IDF's `CONFIG_APP_REPRODUCIBLE_BUILD` removes
volatile compile dates/times and maps debug paths; the manifest records the source
commit/epoch instead. Application provenance hashes the actual active sdkconfig.

Reproducibility here means matching outputs for the same source, configuration,
pinned SDK/tool binaries and environment—not rebuilding proprietary radio-library
internals from unavailable source. Compare binary and ELF bytes, not just versions.

Build and validate the [manual PDFs](manuals/README.md) twice using the pinned
rendering environment and the same `SOURCE_DATE_EPOCH`; compare their SHA-256.
The enclosure packager validates imported geometry/manifests without regenerating
CAD. Official releases preserve the already verified enclosure ZIP bytes.

`tools/package-release.py` packages Git-tracked allowlisted source, firmware,
validated manuals, upstream notices and an SPDX SBOM. Its `--official` mode requires
a clean stable-version checkout matching `origin/main`; `--build-dir`,
`--sdkconfig`, `--manuals-dir` and `--output` select independently verified artifacts.
`tools/verify-release.py` checks its complete member inventory and hashes. Local
debugger mappings/linker maps and private device data are not official assets.

The release's `build-manifest.json` and `validation-summary.md` record exact
results. `SHA256SUMS` covers uploaded payloads; the annotated tag records that
manifest's own hash. Publication verifies downloaded bytes after upload. There is
no automatic deployment, tag replacement or release overwrite in the build tools.
