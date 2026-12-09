#!/usr/bin/env bash
# Software-only clean build. Never opens a device or invokes a flash target.
set -euo pipefail
source "$(dirname -- "$0")/common.sh"
[[ $# -eq 1 ]] || { printf 'Usage: %s NEW_BUILD_DIRECTORY\n' "$0" >&2; exit 2; }
[[ -z "$(git -C "$ROOT" status --porcelain)" ]] || { printf 'A clean committed tree is required.\n' >&2; exit 1; }
OUT="$(realpath -m -- "$1")"
[[ ! -e "$OUT" ]] || { printf 'Refusing to reuse an existing build directory: %s\n' "$OUT" >&2; exit 1; }
activate_idf
SOURCE_DATE_EPOCH="$(git -C "$ROOT" show -s --format=%ct HEAD)"
export SOURCE_DATE_EPOCH
export TZ=UTC LC_ALL=C.UTF-8 PYTHONHASHSEED=0
printf 'Source commit: %s\nSource epoch: %s\n' "$(git -C "$ROOT" rev-parse HEAD)" "$SOURCE_DATE_EPOCH"
idf.py -C "$ROOT/firmware" -B "$OUT" -D SDKCONFIG="$OUT/sdkconfig" \
  -D SDKCONFIG_DEFAULTS="$ROOT/firmware/sdkconfig.defaults" build
idf.py -C "$ROOT/firmware" -B "$OUT" size
