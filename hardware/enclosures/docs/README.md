# Open Mind Lamp - Solo and Duo printable enclosures

See [PRINT_ORDER.md](../PRINT_ORDER.md) for the complete first-time and
already-started Solo sequences, [BOM.md](../BOM.md) for quantities, and
[VALIDATION.md](../VALIDATION.md) for current physical status.

**Mechanical enclosure revision 1.0-fit-prototype.** Actual STL geometry has
been checked as CAD solids and for assembly interference. All 23 STL designs
passed closed-mesh, coherent-winding, single-shell, positive-volume and
nondegenerate-triangle checks. The user reports printing the Solo shade, carrier
and keeper, then provisionally assembling and powering Solo; final screws are
pending. Measured fit/cable clearance, electrical/current, thermal and calibrated
optical acceptance remain pending. Duo is unassembled. Print fit parts first. See
../PRINT_ORDER.md for the already-started Solo continuation sequence.

## Two builds

| Build | Boards | Assembled envelope, including 3.2 mm feet | Purpose |
|---|---:|---|---|
| Solo | 1 | 112 x 112 x 146.6 mm | Compact diffused ambient lamp |
| Duo | 2 | 132 x 128.8 x 188.6 mm | Diffused lamp plus recessed front information matrix |

The Duo base itself is 132 x 124 mm; its front bezel adds 4.8 mm to the depth.
The common shade is 98 mm maximum diameter and 107 mm tall.

Both models use the **Waveshare ESP32-S3-Matrix, 25 x 25 mm**, with the 8 x 8 LED
matrix integrated on the PCB. This is not the larger ESP32-S3-RGB-Matrix product.
The board dimensions and R1 corners come from Waveshare's drawing [1, 2]. The
holes around the PCB edges are electrical connections, not mechanical mounting
holes. No screws pass through the board.

The lamp board faces upward. A removable white mixing screen sits above it and
a larger white shade spreads the light. The Duo information board is separate,
behind a thin optional window and a dark bezel, so it is not blurred by the
lamp's deep diffuser. Renders show illustrative colors; they are not measured
optical predictions. Boards, LEDs, connectors and cable curves in the renders
are reference illustrations, not printable parts.

## What is included

- Separate STL parts in print orientation, in millimetres.
- Editable STEP parts and assemblies.
- Complete parametric CadQuery source in `source/build_enclosures.py`.
- Actual-mesh CAD previews, an illustrated PDF, and this Markdown guide.
- Small fit and diffusion samples.
- CAD/mesh validation records and a machine-readable parts manifest.

Import the individual STLs into Bambu Studio at **100% scale, millimetres**.
Do not import the assembled STEP as one printable object. Do not use vase mode.
If Bambu Studio asks whether several imported STLs are one multicolor object,
keep them as separate objects for these parts.

## Print list

Use opaque black, charcoal or another opaque color for structural parts. Use
neutral white or natural translucent filament for optical parts; colored
filament will tint the apparent lamp color. Do not use conductive/carbon-filled
filament for a holder that touches the PCB margins.

| STL filename | Solo qty | Duo qty | Material |
|---|---:|---:|---|
| `common/lamp_board_carrier.stl` | 1 | 1 | Opaque |
| `common/board_keeper.stl` | 1 | 2 | Opaque |
| `common/opal_shade_1p2mm.stl` | 1 | 1 | Neutral white |
| `common/mixing_baffle.stl` | 1 | 1 | Neutral white |
| `common/foot_pad_print_four.stl` | 4 | 4 | Opaque or TPU |
| `solo/solo_base.stl` | 1 | 0 | Opaque |
| `solo/solo_top_deck.stl` | 1 | 0 | Opaque |
| `solo/solo_usb_gate.stl` | 1 | 0 | Opaque |
| `duo/duo_base.stl` | 0 | 1 | Opaque |
| `duo/duo_top_deck.stl` | 0 | 1 | Opaque |
| `duo/duo_usb_gate.stl` | 0 | 1 | Opaque |
| `duo/duo_lamp_shelf.stl` | 0 | 1 | Opaque |
| `duo/duo_display_panel.stl` | 0 | 1 | Opaque |
| `duo/duo_display_bezel.stl` | 0 | 1 | Opaque |
| `duo/duo_display_window_0p6mm.stl` | 0 | 1 optional | Neutral white |

Print `opal_shade_0p8mm_alternative.stl` instead of the 1.2 mm shade if your
filament's 1.2 mm sample is too opaque. Both shades use the same collar fit.
For the Duo window, `duo_display_window_0p4mm_alternative.stl` is a thinner
alternative. These alternatives are not additional stacked layers.

## Print the fit parts first

1. **Board holder:** print the actual `lamp_board_carrier` and one `board_keeper`.
   With power disconnected, test the bare PCB, LED face up, USB toward the open
   end. The 26 mm pocket allows 0.5 mm nominal clearance per side. It must sit on
   its perimeter ledges without contacting components or bending. The keeper is
   intentionally loose: the seat-to-keeper space is 2.6 mm. PCB thickness is not
   specified in the official drawing; 1.6 mm is only a reference assumption.
   If the board rattles, add small nonconductive shims to the blank edge support
   surfaces, without covering LEDs or pressing the populated faces.
2. **Shade joint:** print `fit_tests/shade_socket_test.stl` and
   `fit_tests/shade_ring_test.stl`. The full-size ring should slip onto the collar
   without force. The nominal radial clearance is 0.4 mm. Remove any elephant's
   foot or seam burr first. Adjust only this interface in the source if needed;
   scaling every part changes the board and fastener fit too.
3. **Cable:** print `fit_tests/usb_route_test.stl`. Its open footprint is 40 x
   30 mm with a 20 mm reference wall, and its jacket openings are 7.2 mm wide.
   This is a quick size check, not proof that every plug/bend fits the complete
   enclosure. Fit the actual plugged-in board and cable before the large print.
4. **Diffusion:** print the 0.8, 1.2 and 1.6 mm tiles in `fit_tests/` using your
   chosen white filament. Hold them above the LEDs at low brightness. Compare
   tint, transmission and pixel visibility. Never place a test tile directly
   against powered LEDs.

## Bambu P1S starting settings

These are design starting points, not a tested printer profile or supplied G-code.

| Setting | Structural parts | Shade and mixing screen | Thin display windows |
|---|---|---|---|
| Nozzle | 0.4 mm | 0.4 mm | 0.4 mm |
| Layer height | 0.20 mm | 0.16 mm | 0.20 mm |
| Wall loops | 3 | 3, with thin-wall handling | 2-3 |
| Infill | 15-20% gyroid | 0%; wall itself is modeled | 100% / all solid layers |
| Top/bottom layers | 4-5 | Keep normal solid layers for mixing screen | At least 3 for 0.6 mm; 2 for 0.4 mm |
| Supports | Off initially; inspect preview | Off | Off |
| Orientation | Supplied STL orientation | Shade open rim down; screen flat disc down | Flat |
| Adhesion | Normal; brim if needed | 3-5 mm brim if rim lifts | Clean smooth plate preferred |

Use the material manufacturer's temperature and cooling profile. The 1.2 mm
shade thickness is radial; on its 45-degree upper slope the normal thickness is
about 0.85 mm. The 0.8 mm version is about 0.57 mm normal there, so inspect that
the slicer produces continuous walls. Do not enable vase mode. No large roof
must be bridged: the shade is open at the top, and lids/screens print separately.
There are small bridges at the 2.6 mm side vents and approximately 5.9 mm nut
entries. Inspect the layer preview, especially over the captive nut pockets.

PLA can be used for initial low-brightness fit trials. PETG is a reasonable
choice for the base and holders if you want more thermal margin; neither
material makes the enclosed board safe at unrestricted brightness. Material
translucency varies substantially. Use slicer estimates for filament and print
time rather than treating the CAD previews as a production print result.

## Hardware and supplies

Use M3 pan-head or socket-head machine screws and ordinary M3 hex nuts. Screw
lengths below are measured under the head. No heat-set inserts are required.

| Fastener or supply | Solo | Duo |
|---|---:|---:|
| M3 x 8 mm | 0 | 2, front-board keeper only |
| M3 x 10 mm | 3, top deck | 8, top deck and front panel |
| M3 x 12 mm | 0 | 2, lamp shelf |
| M3 x 20 mm | 2, lamp carrier | 2, lamp carrier |
| M3 hex nuts | 5 | 12 |
| Small nylon zip ties, about 2.5 mm wide | 1-2 | 2-4 |
| USB-C cables | 1 | 2 independent cables |
| Adhesive feet or printed feet plus tape | 4 | 4 |
| Thin double-sided tape | Feet as needed | Feet and outer bezel rim |

Use feet at least 3 mm tall; the supplied pads are 3.2 mm. Keep zip-tie heads
inside the case. The feet provide room for the thin tie straps under the floor
and for possible small screw-tip protrusion. Confirm nothing scratches the desk.

The Duo front board's USB port points downward. A final fitted lead should use a
compact right-angle USB-C plug turning left/right in the PCB plane. A generic
"90-degree" plug and illustrative rendered cable are not measured or guaranteed
to fit. Check the actual plug and overmold before assembly.

## Solo assembly

1. Remove burrs and verify the board, collar and cable fits. Unplug power.
2. Insert the two carrier M3 nuts into the underside pockets in the base. Load
   the three deck nuts sideways into the inward-facing slots near the tops of
   the posts. Their solid roofs retain the nuts; do not put nuts on top of the
   posts. Tape can temporarily hold loose nuts during assembly.
3. Set the carrier on the base floor with its USB opening toward the rear gate.
   Place the board LED-side up on the edge ledges, then the keeper. Fasten through
   both printed parts using two M3 x 20 screws into the floor nuts. Snug only;
   the screws clamp the plastic spacers, not the board faces.
4. Plug in the USB cable. Leave a relaxed service loop, route its jacket into
   the rear channel, and use the floor tie slots for strain relief. Tighten ties
   just enough to stop sliding, not enough to flatten the cable. Keep the tie
   head inside. With the gate removed the plug never needs to pass through the
   cable-only notch. Slide the short Solo gate down over the jacket.
5. Fit the top deck with three M3 x 10 screws. Flip the mixing screen from its
   print orientation, insert its four pins into the deck, and seat its shoulders
   on the top surface. Slip the white shade over the collar.
6. Add four feet. Confirm access to USB/BOOT/RESET by lifting the shade/screen
   and removing the top deck when needed. Lift the lamp by the base, because
   the shade is a gravity slip fit rather than a locking handle.

## Duo assembly

1. Verify both bare boards fit and test the front board's right-angle cable.
   Keep power disconnected throughout mechanical assembly.
2. Load four top-deck nuts and two shelf nuts sideways into their inward-facing
   captive slots. Insert four front-panel nuts from inside the base into the
   front bosses. The two carrier nuts go into the underside of the separate
   lamp shelf.
3. With the front panel face down, place the information board LED-side toward
   the panel window. Its USB edge must point down when the panel is upright.
   Add a keeper with two M3 x 8 screws. These two screws gently form threads in
   2.7 mm blind printed pilots; there are no nuts here. Hand-tighten, and do not
   substitute longer screws or use a power driver.
4. Connect the right-angle USB plug before mounting the panel. Route the cord
   sideways into the lower cavity, then toward a rear channel with a relaxed
   bend. Attach the front panel using four M3 x 10 screws.
5. For the optional display veil, put the 0.6 mm window in the back pocket of
   the separate bezel. Attach the bezel's blank outer rim to the front panel
   with thin double-sided tape, trapping the window. Keep adhesive outside the
   lit aperture. Try the 0.4 mm window or omit it if detail becomes too soft.
6. Assemble the lamp carrier, upward-facing board and keeper onto the shelf
   with two M3 x 20 screws and underside nuts. The lamp USB points toward the
   rear. Plug its cable in, then mount the shelf on its two posts using M3 x 12
   screws. The shelf underside sits 43 mm above the base floor reference.
7. Route each cord to its own rear channel. Use separate tie points, keeping
   the jacket slack between each board and its tie. Secure the display cable
   before the shelf hides it, and verify that neither cable is trapped under
   the shelf or across a vent. Slide the tall two-slot rear gate into place.
8. Attach the deck with four M3 x 10 screws. Fit the inverted mixing screen,
   shade and four feet as for Solo. Check that the base stands flat.
9. Power each board from its own USB lead. Recheck light, front display and
   Wi-Fi while watching for pressure, overheating or cable movement.

## USB routing and service access

- **Solo:** board USB faces rear; the cable stays inside the base until its
  jacket passes under the removable short gate.
- **Duo lamp:** board USB faces rear above the shelf; route its cord down the
  rear cavity to one floor channel.
- **Duo display:** USB faces down; use the existing right-angle plug to turn
  sideways, then route beneath the shelf to the other channel.
- Jacket diameter up to about 6 mm is the design allowance. The notches are
  7.2 mm wide; they are not compression glands and do not provide strain relief
  without the tie points.
- The board and cable envelopes were chosen as allowances. No final lead has
  been physically measured, so do not force a plug or kink its jacket to fit.
  Confirm a gentle pull is stopped at the tie rather than the USB socket.
- The rear gate lifts out after the top deck is removed. Removing the shelf
  and/or front panel provides access to the second board. No remote button
  plungers rely on guessed BOOT/RESET coordinates.
- Use two independent USB leads for Duo. A suitable external dual-port 5 V
  supply can power both; record it as apparatus and keep power separate from
  telemetry. Keep the mains adapter outside the case. Do not join 5 V pins or
  use a passive Y-splitter. No internal extender is validated.

## Light, firmware and temperature

The enclosure does not change your installed firmware or saved calibration.
Solo can use the existing uniform-color / Random Walk lamp mode.

Duo provides a physical place for a separate 8 x 8 information board. Pairing,
role assignment and synchronized status display must be implemented in firmware
if they are not already present in your project. These CAD files do not add that
software. An 8 x 8 display suits icons, bars, a digit or scrolling short text;
keep the full dashboard in the browser. USB-down mounting may require a
180-degree image rotation compared with a USB-up firmware layout.

The diffuser does not replace brightness control. Keep the conservative
firmware limits; the project's previous 0.04 brightness setting is a reasonable
first test value, not a guarantee of temperature or power. Waveshare explicitly
warns that excessive LED brightness rapidly heats the board and may damage it
[1]. Leave the side intakes, deck holes and top exhaust open. Do not seal the
shade or pack the enclosure with stuffing. Begin with short supervised runs,
inspect actual temperature, and stop if the plastic softens, smells, or the
board behaves abnormally. Physical thermal validation remains required.

## Final fit checks

- PCB sits flat; no pressure on LED packages, USB case, antenna or buttons.
- Keeper does not bow the board. No fastener enters a GPIO/power hole.
- Both cables retain slack and are not pinched when covers close.
- Gentle cable pulls are intercepted by the ties. Tie heads stay inside.
- Front window preserves enough detail at low brightness.
- Mixing-screen shoulders seat correctly, shade remains removable, all vents
  stay open, and feet clear ties and screw tips.
- Current calibration and Wi-Fi access still work after assembly.

## Editable source and reproducibility

`source/build_enclosures.py` contains the full parametric design. It requires
CadQuery 2.7.0. Run `python source/build_enclosures.py` from the package root to
regenerate STL/STEP files and assembly records. `source/render_previews.py`
generates the CAD previews in Blender; `source/make_guide.py` rebuilds this guide
with ReportLab. Review any geometry changes and rerun validation before printing.

STL is a surface-mesh format and carries no reliable units metadata; use mm.
STEP is preferable for subsequent CAD editing. The source code, not a preview
image, is the authority for dimensions and mounting features.

## Sources and assumptions

1. Waveshare ESP32-S3-Matrix documentation: board resources, USB-C, 64 LEDs,
   BOOT/RESET and LED thermal warning.
   https://docs.waveshare.com/ESP32-S3-Matrix
2. Waveshare official dimension artwork: 25 x 25 mm, R1 corners; electrical
   pad spacing is not a mounting pattern.
   https://docs.waveshare.net/assets/images/ESP32-S3-Matrix_entity_4-f2ff12438008f6d521261f087156d46a.webp
3. The reported board revision is unmarked. No final Duo USB plug or cable
   dimensions have been measured.

Nominal PCB thickness, component height, cable envelopes, printing tolerances,
diffusion and temperature remain fit-prototype assumptions. All CAD geometry is
original; do not interpret the preview as a photograph of a completed print.
