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
Design 1.0-fit-prototype is not a mechanically or thermally qualified release.
The user reports printing the Solo shade, lamp carrier and keeper; full assembly,
electrical, thermal and optical acceptance remain pending. Duo has not been
assembled. Confirm actual PCB revision and fit against the physical board. Keep
vents and BOOT/RESET/USB access clear; do not bury a powered board in resin or foam.
