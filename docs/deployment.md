# Installing and upgrading v0.3.0

Download the firmware assets and `SHA256SUMS` from the
[v0.3.0 release](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0).
Use the pinned ESP-IDF 6.1 environment from `tools/setup.sh`, or a compatible
esptool 5.x installation. No release-build command flashes a board automatically.

The commands below use the individually downloaded, versioned binaries. The complete
bundle contains the same bytes under `firmware/open-mind-lamp.bin`,
`firmware/bootloader/bootloader.bin` and `firmware/partition_table/partition-table.bin`.
If downloading only a subset of assets, use `sha256sum -c --ignore-missing SHA256SUMS`
and ensure every binary you intend to write is explicitly reported OK.

## Choose the correct path

| Path | Intended use | Writes |
|---|---|---|
| Application-only upgrade | Existing Open Mind Lamp, matching partition table and compatible ESP-IDF 6.1 bootloader | Application at `0x10000` only |
| Full installation | Deliberately provisioned/blank supported board, after preserving its factory data | Bootloader `0x0`, table `0x8000`, application `0x10000` |

Both paths are for **Waveshare ESP32-S3-Matrix, ESP32-S3, 4 MiB flash, DIO/40 MHz**.
Confirm PCB markings and USB identity; the generic Espressif USB VID/PID does not
identify the PCB. Secure-boot/encrypted devices need a device-specific plan; do
not use force flags to override security checks.

NVS is `0x9000/0x6000`, PHY `0xf000/0x1000`, application `0x10000/0x2f0000`, and
sessions `0x300000/0x100000`. Calibration, Wi-Fi and legacy schema-1/2 records remain
compatible. Ordinary startup may recommit equivalent credentials; this is not a
data migration or a promise that NVS never changes during normal operation.

## Application-only upgrade

First stop any experiment deliberately, export/verify the retained trial, and keep
existing backups. Choose the **stable by-id path** for the intended board, not an
unverified `ttyACM0`. Keep private backups outside the public release directory.
The following commands are for an operator-authorized deployment:

```sh
set -e
umask 077
sha256sum -c SHA256SUMS
read -r -p 'Verified /dev/serial/by-id device: ' PORT
python -m esptool --chip esp32s3 --port "$PORT" get-security-info
python -m esptool --chip esp32s3 --port "$PORT" flash-id
mkdir -p "$HOME/Documents/open-mind-lamp-private"
BACKUP="$HOME/Documents/open-mind-lamp-private/flash-$(date -u +%Y%m%dT%H%M%SZ).bin"
test ! -e "$BACKUP"
python -m esptool --chip esp32s3 --port "$PORT" --after no-reset \
  read-flash 0 0x400000 "$BACKUP"
test "$(stat -c %s "$BACKUP")" -eq 4194304
sha256sum "$BACKUP" > "$BACKUP.sha256"
python -m esptool --chip esp32s3 --port "$PORT" \
  --before no-reset --after no-reset \
  read-flash 0x8000 0x1000 installed-partition-table.bin
cmp -n "$(stat -c %s open-mind-lamp-0.3.0-partition-table.bin)" \
  installed-partition-table.bin open-mind-lamp-0.3.0-partition-table.bin
```

Stop if identity, capacity, security, backup or partition checks fail. The backup
contains credentials and recordings; never attach it to a public issue. eFuses are
not included. For an independent backup check, read a second full image and compare
its bytes/hash before proceeding.

After separately confirming the application write:

```sh
python -m esptool --chip esp32s3 --port "$PORT" \
  --before no-reset --after no-reset \
  write-flash --flash-mode keep --flash-freq keep --flash-size keep \
  0x10000 open-mind-lamp-0.3.0-esp32s3.bin
python -m esptool --chip esp32s3 --port "$PORT" \
  --before no-reset --after no-reset \
  read-flash 0 0x400000 after-upgrade.bin
python3 - "$BACKUP" after-upgrade.bin open-mind-lamp-0.3.0-esp32s3.bin <<'PY'
import pathlib, sys
before, after, app = [pathlib.Path(p).read_bytes() for p in sys.argv[1:]]
start = 0x10000
end = (start + len(app) + 4095) & ~4095
assert len(before) == len(after) == 0x400000 and end <= 0x300000
assert after[start:start + len(app)] == app
assert before[:start] == after[:start] and before[end:] == after[end:]
print('Application exact; all non-target bytes preserved.')
PY
python -m esptool --chip esp32s3 --port "$PORT" \
  --before no-reset --after hard-reset read-mac
```

Programming inherently erases the application's affected sectors. Do not add
`erase-flash`, `--erase-all`, bootloader/table writes or a restore to this upgrade.
The final command is a non-flashing normal reset after verification. Reload the
dashboard; check 0.3.0, saved settings/calibration, completed-record classification,
byte-identical export and stable RNG/LED/stack diagnostics before a new trial.

## Full installation on a deliberately provisioned board

Only after identifying/backing up the board and deciding on a new installation:

```sh
python -m esptool --chip esp32s3 --port "$PORT" \
  write-flash --flash-mode dio --flash-freq 40m --flash-size 4MB \
  0x0 open-mind-lamp-0.3.0-bootloader.bin \
  0x8000 open-mind-lamp-0.3.0-partition-table.bin \
  0x10000 open-mind-lamp-0.3.0-esp32s3.bin
```

This is **not** an upgrade shortcut for an unknown layout. Populated incompatible
storage is preserved rather than automatically formatted; initialization of such
storage is a separate destructive decision. The source helper `tools/flash.sh`
also performs a full installation, not the application-only procedure above.

## Recovery and records

If startup fails, retain logs privately and stop repeated boots while investigating.
A full backup restore replaces all flash—including newer settings and trials—with
backup-time data. Never restore another device's backup or change security eFuses
as a shortcut. Use a separately approved recovery plan; this release does not run
a restore automatically. See [troubleshooting](troubleshooting.md),
[validation](validation.md) and the [Owner's Manual](manuals/owners-manual.md).
