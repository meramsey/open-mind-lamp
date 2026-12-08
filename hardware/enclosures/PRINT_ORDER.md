# Print order — design 1.0-fit-prototype

Individual STL files are already oriented. Use millimetres, 100% scale, normal
mode (not vase mode) for the shade. The supplied 0.20 mm structural and 0.16 mm
white-part layer heights are starting points, not a measured P1S profile. For a
0.4 mm nozzle, start with 3 walls, 15–20% gyroid and 4–5 top/bottom layers on
structural parts. Follow the filament maker's profile; inspect first layers,
bridges and slicer estimates. No tested 3MF, G-code, print time or material
estimate is supplied.

## First-time fit and print

1. Print `stl/common/lamp_board_carrier.stl` and the number of keepers in
   [BOM.md](BOM.md). Check the unpowered bare board sits flat without pressure.
2. Print shade socket/ring and USB route coupons. Test the actual cable and plug;
   coupons do not guarantee full-case fit.
3. Optionally compare the three diffusion tiles using the intended white
   filament, held away from powered LEDs.
4. Print one selected enclosure variant, then the common optical parts, one
   shade thickness, and four foot pads (or use suitable adhesive feet).
5. Assemble with power disconnected; route and restrain cables before closing.

### Print Solo

Print one carrier, one keeper, one `solo_base`, one `solo_top_deck`, one
`solo_usb_gate`, one mixing baffle, one selected shade thickness, and four
single-foot pads. The shade, carrier and keeper are already printed in the
reported in-progress build; do not reprint unless a fit check calls for it.

### Print Duo

Print one carrier, two keepers, one each of `duo_base`, `duo_top_deck`,
`duo_usb_gate`, `duo_lamp_shelf`, `duo_display_panel`, and `duo_display_bezel`,
one mixing baffle, one selected shade thickness, four single-foot pads, and
optionally one selected 0.6 or 0.4 mm display window. Do not print both window
alternatives. Duo is not physically assembled or qualified.

## Continue the reported, already-started Solo build

The shade, lamp carrier and keeper have already been printed in the reported
build. Do not mark the remaining items complete until the builder reports it.

1. Print `stl/common/mixing_baffle.stl` in neutral/frosted white; flat disc on
   the bed, legs up (0.16 mm starting layer height).
2. Switch to the actual black filament and its appropriate printer profile.
3. Print `stl/solo/solo_base.stl` next, open top up. This is the large
   overnight-job candidate; use the slicer's estimate, not an assumed duration.
4. Print `stl/solo/solo_top_deck.stl` flat face down, shade collar up.
5. Finish with one `stl/solo/solo_usb_gate.stl` and FOUR copies of
   `stl/common/foot_pad_print_four.stl`. That STL contains one foot. Four
   suitable adhesive feet are an alternative.

The 0.8 mm shade is an alternative to the 1.2 mm shade, not an extra layer.
For Duo, the 0.4 mm display window is an alternative to the 0.6 mm window.
Assembly STEP files are references, not single-piece print jobs.
