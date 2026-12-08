#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
activate_idf
# Refresh source/dependency/config provenance embedded by firmware/main/CMakeLists.txt.
idf.py -C "$ROOT/firmware" reconfigure
idf.py -C "$ROOT/firmware" build
idf.py -C "$ROOT/firmware" size
