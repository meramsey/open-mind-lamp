# Enclosure validation record

Design identifier: **1.0-fit-prototype**, independent of firmware version. Local
CAD/mesh checks are recorded below; physical assembly measurements remain separate.

The supplied CAD and mesh reports describe their original digital checks. The
STL/STEP source hashes are retained in `imported_SHA256SUMS.txt`; the original
archive and its internal inventory are recorded in `import_provenance.json`.
The user reports printing the Solo shade, lamp carrier and keeper, then
provisionally assembling and powering Solo. Final screws are pending. Duo is
unassembled; its software pairing/telemetry path awaits two-board testing. Record
the actual external supply and separate USB-lead arrangement in the
[apparatus manifest](apparatus_manifest.json).

## Local validation

From any working directory, run:

```sh
python -m venv .venv-enclosures
. .venv-enclosures/bin/activate
python -m pip install -r hardware/enclosures/source/requirements-validation.lock.txt
python hardware/enclosures/source/verify_meshes.py --root hardware/enclosures
python hardware/enclosures/source/package_deliverables.py --root hardware/enclosures
```

The checked package environment was Python 3.12.3, NumPy 2.5.5 and SciPy 1.18.1
on Linux x86_64. CAD regeneration uses CadQuery 2.7.0 and
`source/requirements.lock.txt`; direct output to a separate candidate directory.
Preview rendering uses Blender.

Rerun package/import checks after asset changes. For any geometry edit,
increment/document the design version,
record affected files and reprint implications, regenerate into a separate
build directory, and compare shape/dimensions before replacing established
assets.

## Enclosure checks

- Complete Solo screw installation; check board/keeper pressure, shade joint, USB
  gate, strain relief and actual cable bend.
- Assemble Duo and check display-board plug clearance, shelf/cable routing, fit and
  combined supply behavior with two separate USB leads.
- Measure current and board temperature in each final enclosure at intended
  brightness; complete the physical RGB/GRB observation on the lamp board.

For network/recovery, export/reboot/interruption and firmware acceptance, use the
project [validation checklist](../../docs/validation.md).

Do not erase, reconfigure, flash, or change saved calibration as part of these
checks without separate authorization.
