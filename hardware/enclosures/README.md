# Open Mind Lamp Solo/Duo enclosures

## Quick links

- [Print order and in-progress Solo continuation](PRINT_ORDER.md)
- [Bill of materials](BOM.md)
- [Assembly guide](docs/README.md) · [USB routing](docs/README.md#usb-routing-and-service-access)
- [Editable CadQuery source](source/build_enclosures.py) · [STEP parts/assemblies](step/)
- [Validation and physical status](VALIDATION.md)
- [Apparatus manifest with explicit unknowns](apparatus_manifest.json)

Design **1.0-fit-prototype** is separate from firmware 0.2.1. The imported
geometry is a prototype, not a mechanically or thermally qualified design.
Current physical observations and outstanding tests are in
[VALIDATION.md](VALIDATION.md), not generated CAD output.

Use the manufacturer's [official 3D model](https://files.waveshare.com/wiki/ESP32-S3-Matrix/esp32-s3-matrix-3d.zip)
as a compatibility reference for your physical revision. The board is the
Waveshare ESP32-S3-Matrix; confirm your actual PCB revision before fitting or
flashing. Maintain access to BOOT, RESET and USB-C, cable strain relief,
ventilation on both faces, nonconductive supports, and clearance between LEDs
and the diffuser. Validate temperature and supply current in the final enclosure
at intended brightness. Do not bury a powered board in resin or foam.

## Assets and digital checks

This package contains 23 STL files, 25 STEP files (including reference assembly
files), five Python source files, three preview PNGs, PDF/Markdown instructions,
and the manifest. The supplied files are preserved byte-for-byte from the
verified input archive; `imported_SHA256SUMS.txt` and `import_provenance.json`
record that evidence. CAD checks do not establish physical fit, cable clearance,
thermal safety, electrical acceptance, or optical calibration.

Run `python3 source/verify_meshes.py --root .` from any current directory to
check the manifest inventory and mesh geometry. See [validation](VALIDATION.md)
before regeneration or packaging. Assembly STEP files are references, not
single-piece print jobs. No CAD cleanup has changed geometry, scale, tolerances,
filenames, shade thicknesses, or baffle placement.
