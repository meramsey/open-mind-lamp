#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
"$ROOT/tools/test.sh"
"$ROOT/tools/test-web.sh"
"$ROOT/tools/build.sh"
activate_idf
mkdir -p "$ROOT/release"
python3 -m venv "$ROOT/.tools/manuals-venv"
"$ROOT/.tools/manuals-venv/bin/python" -m pip install -r "$ROOT/docs/manuals/requirements.lock.txt"
"$ROOT/.tools/manuals-venv/bin/python" "$ROOT/tools/build-manuals.py" --output "$ROOT/release/manuals"
"$ROOT/.tools/manuals-venv/bin/python" "$ROOT/tools/validate-manuals.py" "$ROOT/release/manuals" --renders "$ROOT/release/manual-renders"
python -m pip freeze > "$ROOT/release/python-tools.txt"
python -m esp_idf_sbom create "$ROOT/firmware/build/project_description.json" \
    --no-sync-excluded-cves --file-tags --rem-unused --format spdx-json@2.2 \
    --output "$ROOT/release/sbom.spdx.json"
python "$ROOT/tools/package-release.py" "$IDF_DIR"
VERSION="$(<"$ROOT/VERSION")"
python "$ROOT/tools/verify-release.py" "$ROOT/release/open-mind-lamp-$VERSION-candidate.tar.gz"
