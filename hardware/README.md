# Hardware

The supported design and primary-source links are in [docs/hardware.md](../docs/hardware.md).
No manufacturer schematic/demo has been copied or relicensed here. Confirm the
actual PCB revision before flashing. Pin assignments are specific to Waveshare
ESP32-S3-Matrix and are not a generic ESP32-S3 preset.

Suggested bill of materials: matrix board, USB data cable, regulated 5 V USB
supply with headroom, and optional ventilated frosted diffuser. No soldering,
external server, or sensor is needed for the default lamp.

## Enclosure files

The repository includes the imported [Solo/Duo fit-prototype enclosure](enclosures/README.md),
its [print order](enclosures/PRINT_ORDER.md), [BOM](enclosures/BOM.md),
[assembly guide](enclosures/docs/README.md), and [validation/status record](enclosures/VALIDATION.md).
See the enclosure validation record for current print and test status. Confirm
actual PCB revision and fit before printing. Keep vents and BOOT/RESET/USB access
clear; do not bury a powered board in resin or foam.

The [v0.3.0 release](https://github.com/meramsey/open-mind-lamp/releases/tag/v0.3.0)
includes the unchanged complete editable package and separate Solo/Duo STL packs.
Their enclosure version remains **1.0-fit-prototype**, independent of firmware.
