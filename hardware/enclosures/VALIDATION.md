# Enclosure validation record

Design identifier: **1.0-fit-prototype**. This is distinct from firmware
0.2.1. CAD/mesh results are computational checks, not physical qualification.

The supplied CAD and mesh reports describe their original digital checks. The
STL/STEP source hashes are retained in `imported_SHA256SUMS.txt`; the original
archive and its internal inventory are recorded in `import_provenance.json`.
The user reports printing the Solo shade, lamp carrier, and keeper, then
provisionally assembling and powering Solo successfully. Final screws are not
yet installed. Full measured fit/cable clearance, electrical/current, thermal
and calibrated optical acceptance remain pending. Duo is unassembled; the
software pairing/telemetry implementation has not been validated between physical
boards. Two boards may use one
external dual-port 5 V supply via separate USB leads; record the actual supply
and cable arrangement in an [apparatus manifest](apparatus_manifest.json).

## Local validation

From any working directory, run:

```sh
python -m venv .venv-enclosures
. .venv-enclosures/bin/activate
python -m pip install -r hardware/enclosures/source/requirements-validation.lock.txt
python hardware/enclosures/source/verify_meshes.py --root hardware/enclosures
python hardware/enclosures/source/package_deliverables.py --root hardware/enclosures
```

The observed validation environment was Python 3.12.3, NumPy 2.5.5 and SciPy
1.18.1 on Linux x86_64. Optional CAD regeneration uses CadQuery 2.7.0 and the
complete `source/requirements.lock.txt`; run it with `--output` pointing to a
separate candidate directory. Optional preview rendering additionally uses
Blender and is not needed to validate or package existing assets. These pins
describe the tested environment, not a bit-identical CAD/PDF promise.

The package/import checks must be rerun after asset changes. `mesh_validation.json`
in the source archive is historical evidence only; it is not proof that current
files match it. For any geometry edit, increment/document the design version,
record affected files and reprint implications, regenerate into a separate
build directory, and compare shape/dimensions before replacing established
assets.

## Still requiring physical measurements

- Solo assembly, board/keeper pressure, shade joint, USB gate and actual cable.
- AP, AP+STA, recovery and acquisition-fault retention on the preserved board.
- Long-session export and reboot/power interruption/storage recovery.
- Final enclosure current, temperature, optical mapping and calibration checks.
- Duo fit, front-board plug clearance, supply behavior and any future telemetry.

Do not erase, reconfigure, flash, or change saved calibration as part of these
checks without separate authorization.
