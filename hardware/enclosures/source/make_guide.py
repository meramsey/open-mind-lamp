#!/usr/bin/env python3
"""Create the complete Open Mind Lamp print guide and Markdown instructions.

Requires ReportLab. Reads only the supplied CAD preview images. All dimensions,
parts and procedures describe enclosure revision 1.0, a physical fit prototype.
Run: python source/make_guide.py
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PREVIEWS = ROOT / "previews"
PAGE_W, PAGE_H = 612, 792
MARGIN = 42
WIDTH = PAGE_W - MARGIN * 2
INK = colors.HexColor("#173138")
TEAL = colors.HexColor("#087C82")
MUTED = colors.HexColor("#586A70")
PALE = colors.HexColor("#EDF5F4")
LINE = colors.HexColor("#D9E4E4")
WHITE = colors.white
BODY = "OpenSans"
BOLD = "OpenSans-Semibold"

README = r"""# Open Mind Lamp - Solo and Duo printable enclosures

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
"""


PRINT_ROWS = [
    ["Part (under stl/)", "Solo", "Duo", "Filament"],
    ["common/lamp_board_carrier", "1", "1", "Opaque"],
    ["common/board_keeper", "1", "2", "Opaque"],
    ["common/opal_shade_1p2mm", "1", "1", "White"],
    ["common/mixing_baffle", "1", "1", "White"],
    ["common/foot_pad_print_four", "4", "4", "Opaque / TPU"],
    ["solo/solo_base", "1", "-", "Opaque"],
    ["solo/solo_top_deck", "1", "-", "Opaque"],
    ["solo/solo_usb_gate", "1", "-", "Opaque"],
    ["duo/duo_base", "-", "1", "Opaque"],
    ["duo/duo_top_deck", "-", "1", "Opaque"],
    ["duo/duo_usb_gate", "-", "1", "Opaque"],
    ["duo/duo_lamp_shelf", "-", "1", "Opaque"],
    ["duo/duo_display_panel", "-", "1", "Opaque"],
    ["duo/duo_display_bezel", "-", "1", "Opaque"],
    ["duo/duo_display_window_0p6mm", "-", "1 optional", "White"],
]


def font_setup():
    global BODY, BOLD
    folder = Path("/usr/share/fonts/truetype/open-sans")
    if not all((folder / name).exists() for name in ("OpenSans-Regular.ttf", "OpenSans-Semibold.ttf")):
        # Keep the generator usable on macOS/Windows or minimal Linux hosts.
        BODY, BOLD = "Helvetica", "Helvetica-Bold"
        pdfmetrics.registerFontFamily(BODY, normal=BODY, bold=BOLD, italic=BODY, boldItalic=BOLD)
        return
    pdfmetrics.registerFont(TTFont(BODY, str(folder / "OpenSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(BOLD, str(folder / "OpenSans-Semibold.ttf")))
    pdfmetrics.registerFontFamily(BODY, normal=BODY, bold=BOLD, italic=BODY, boldItalic=BOLD)


def style(size=9.5, leading=None, color=INK, bold=False):
    return ParagraphStyle("text", fontName=BOLD if bold else BODY, fontSize=size,
                          leading=leading or size * 1.36, textColor=color,
                          alignment=TA_LEFT, spaceBefore=0, spaceAfter=0)


def paragraph(c, text, x, top, width, size=9.5, color=INK, leading=None, bold=False):
    p = Paragraph(text, style(size, leading, color, bold))
    _, h = p.wrap(width, 900)
    if top - h < 42:
        raise RuntimeError(f"Page text overflow at {top - h:.1f}: {text[:80]}")
    p.drawOn(c, x, top - h)
    return top - h


def heading(c, text, top, size=14):
    return paragraph(c, text, MARGIN, top, WIDTH, size, TEAL, bold=True) - 8


def table(c, rows, top, widths, size=8.6, row_h=None):
    cell_rows = []
    for ri, row in enumerate(rows):
        cell_rows.append([Paragraph(escape(str(value)), style(size, size * 1.25,
                           WHITE if ri == 0 else INK, ri == 0)) for value in row])
    t = Table(cell_rows, colWidths=widths, rowHeights=row_h)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, PALE]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, LINE),
    ]))
    _, height = t.wrap(WIDTH, 900)
    if top - height < 42:
        raise RuntimeError("Table overflow")
    t.drawOn(c, MARGIN, top - height)
    return top - height


def note(c, title, text, top, size=9.3):
    title_p = Paragraph(title, style(size + 0.5, color=TEAL, bold=True))
    body_p = Paragraph(text, style(size, color=INK))
    _, th = title_p.wrap(WIDTH - 24, 900)
    _, bh = body_p.wrap(WIDTH - 24, 900)
    height = th + bh + 29
    c.setFillColor(PALE)
    c.roundRect(MARGIN, top - height, WIDTH, height, 7, fill=1, stroke=0)
    title_p.drawOn(c, MARGIN + 12, top - 11 - th)
    body_p.drawOn(c, MARGIN + 12, top - 17 - th - bh)
    return top - height


def picture(c, name, top, max_height):
    path = PREVIEWS / name
    if not path.exists():
        raise FileNotFoundError(path)
    c.drawImage(str(path), MARGIN, top - max_height, width=WIDTH, height=max_height,
                preserveAspectRatio=True, anchor="c", mask="auto")
    return top - max_height


def start_page(c, index, section, title):
    c.setFillColor(TEAL)
    c.rect(MARGIN, PAGE_H - 32, 34, 3, fill=1, stroke=0)
    paragraph(c, f"OPEN MIND LAMP  /  {section.upper()}", MARGIN, 743, WIDTH, 8.4, MUTED, bold=True)
    paragraph(c, title, MARGIN, 721, WIDTH, 24, INK, leading=29, bold=True)
    c.setStrokeColor(LINE)
    c.line(MARGIN, 34, PAGE_W - MARGIN, 34)
    c.setFont(BODY, 7.8)
    c.setFillColor(MUTED)
    c.drawString(MARGIN, 21, "Mechanical prototype 1.0  |  STL units: mm  |  Print at 100%")
    c.drawRightString(PAGE_W - MARGIN, 21, f"{index} / 6")
    return 681


def numbered(c, steps, top, size=9.4, gap=8):
    y = top
    for i, text in enumerate(steps, 1):
        c.setFillColor(TEAL)
        c.circle(MARGIN + 8, y - 6.5, 8, fill=1, stroke=0)
        c.setFillColor(WHITE)
        c.setFont(BOLD, 8)
        c.drawCentredString(MARGIN + 8, y - 9.3, str(i))
        y = paragraph(c, text, MARGIN + 25, y, WIDTH - 25, size) - gap
    return y


def make_pdf():
    font_setup()
    DOCS.mkdir(parents=True, exist_ok=True)
    output = DOCS / "PRINT_AND_ASSEMBLY.pdf"
    c = canvas.Canvas(str(output), pagesize=(PAGE_W, PAGE_H))
    c.setTitle("Open Mind Lamp - Solo and Duo Print and Assembly Guide")
    c.setAuthor("Open Mind Lamp")
    c.setSubject("Revision 1.0 physical fit prototype; printable STL enclosure instructions")

    # 1 - Cover and choice.
    y = start_page(c, 1, "Two printable designs", "A softer light. Two builds.")
    y = paragraph(c, "A diffused lamp for one Waveshare board, or a lamp with a separate front information matrix. Concealed USB routes are part of both designs.", MARGIN, y, WIDTH, 11) - 7
    y = picture(c, "hero.png", y, 284)
    y = paragraph(c, "Actual STL geometry. Light colors, electronics and optical appearance are illustrative, not measurements or photographs of a print.", MARGIN, y - 4, WIDTH, 7.9, MUTED) - 13
    y = table(c, [["Build", "Boards", "Assembled size including feet"],
                  ["Solo", "1", "112 x 112 x 146.6 mm"],
                  ["Duo", "2", "132 x 128.8 x 188.6 mm"]], y, [120, 60, 348], 9.1) - 15
    y = heading(c, "One shared optical stack", y)
    y = paragraph(c, "The upward-facing lamp board shines through a small white mixing screen and then a larger removable shade. Duo adds a dark recessed bezel and a thin optional front veil, preserving detail on the second board's 8 x 8 matrix.", MARGIN, y, WIDTH, 9.7) - 14
    note(c, "Print the small fit parts first", "CAD solids and assembly clearances were checked. Physical fit, cable clearance, diffusion and temperature still need a first-print check with your actual boards and filament. The 25 x 25 mm PCB outline is manufacturer-confirmed [1, 2]; its thickness and your plug dimensions were not measured.", y, 9)
    c.showPage()

    # 2 - Exact printable inventory and fit sequence.
    y = start_page(c, 2, "Print list", "Print one version at a time.")
    y = paragraph(c, "Every filename below ends in .stl. Files are already in print orientation. White means neutral white or natural translucent filament; colored plastic tints the lamp.", MARGIN, y, WIDTH, 9.3) - 12
    y = table(c, PRINT_ROWS, y, [306, 44, 72, 106], 8.1) - 11
    y = paragraph(c, "<b>Alternatives:</b> use opal_shade_0p8mm_alternative instead of the 1.2 mm shade if needed. Duo's 0.4 mm window is an alternative to the 0.6 mm insert, not a second layer. Adhesive rubber feet at least 3 mm tall can replace the four printed pads.", MARGIN, y, WIDTH, 8.8) - 12
    y = heading(c, "Four quick first-print checks", y, 12.5)
    numbered(c, [
        "<b>Holder:</b> print the actual carrier and keeper. Test the bare board with power off. It must sit on the edges without bowing or pressing components.",
        "<b>Shade:</b> print shade_socket_test + shade_ring_test. The full-size joint should slip together; nominal radial clearance is 0.4 mm.",
        "<b>USB:</b> print usb_route_test and check the real cable. Its 40 x 30 mm footprint is a reference allowance, not a universal plug-fit guarantee.",
        "<b>Light:</b> compare the 0.8 / 1.2 / 1.6 mm diffusion tiles above the LEDs at low brightness before choosing the shade thickness."
    ], y, 8.7, 5)
    c.showPage()

    # 3 - Solo physical sequence.
    y = start_page(c, 3, "Solo assembly", "The compact one-board lamp.")
    y = picture(c, "exploded.png", y + 5, 205)
    y = paragraph(c, "Exploded assemblies: Solo left, Duo right. Print separate parts; the image is not a single printable assembly.", MARGIN, y - 4, WIDTH, 7.8, MUTED) - 10
    y = table(c, [["Fasteners", "Quantity", "Location"],
                  ["M3 x 10 mm + M3 nut", "3 each", "Top deck"],
                  ["M3 x 20 mm + M3 nut", "2 each", "Carrier and keeper to floor"]], y, [208, 68, 252], 8.8) - 13
    y = numbered(c, [
        "<b>Load nuts.</b> Two carrier nuts enter from under the floor. Three deck nuts slide sideways into the inward-facing post slots, under their solid roofs. Unplug the board before assembly.",
        "<b>Mount board.</b> Set the carrier on the floor, USB opening toward the rear. Place the PCB LED-side up on its edge ledges, then the keeper. Use the two M3 x 20 screws. Snug the plastic spacers without clamping the populated PCB faces.",
        "<b>Route USB.</b> Plug in the cable, keep slack at the socket, and route the jacket to the rear channel. Use small zip ties through the floor slots; keep tie heads inside. Slide the short rear gate over the cable.",
        "<b>Close.</b> Fit the deck with three M3 x 10 screws. Flip the printed mixing screen over, seat its four pins and shoulders on the deck, then slip the shade over the collar.",
        "<b>Finish.</b> Add four 3.2 mm feet. Check that screw tips and tie straps clear the desk. Lift the lamp by its base; the removable shade is not a locking handle."
    ], y, 9.1, 8)
    note(c, "Service remains accessible", "Lift the shade and screen and remove the deck to reach the plug, BOOT and RESET. No external button plunger relies on guessed switch coordinates.", y - 2, 8.8)
    c.showPage()

    # 4 - Duo assembly and explicit firmware boundary.
    y = start_page(c, 4, "Duo assembly", "Lamp above. Information in front.")
    y = table(c, [["Screw", "Qty", "Use", "Nuts"],
                  ["M3 x 8", "2", "Front-board keeper; printed pilots", "None"],
                  ["M3 x 10", "8", "4 deck + 4 front panel", "8"],
                  ["M3 x 12", "2", "Lamp shelf", "2"],
                  ["M3 x 20", "2", "Lamp carrier to shelf", "2"]], y, [92, 40, 326, 70], 8.6) - 13
    y = numbered(c, [
        "<b>Load the 12 nuts.</b> Four deck and two shelf nuts enter their posts sideways. Four front-panel nuts enter from inside the body. Two carrier nuts enter from underneath the separate shelf.",
        "<b>Fit the front PCB.</b> Put the panel face down. Seat the board with LEDs toward the window and USB pointing down when upright. Add its keeper using only M3 x 8 screws, gently hand-threaded into the 2.7 mm blind pilots.",
        "<b>Connect before closing.</b> The port faces down. Use a compact right-angle plug that turns sideways in the PCB plane; generic 90-degree leads are not guaranteed to fit. Check the actual plug before assembly.",
        "<b>Add the veil.</b> Place the 0.6 mm insert in the bezel's rear pocket. Tape the blank outer bezel rim to the panel, trapping the insert. Keep tape off the lit area. Use 0.4 mm or omit the insert if it blurs the pixels too much.",
        "<b>Build the upper lamp module.</b> Mount carrier, upward-facing PCB and keeper to the shelf with two M3 x 20 screws and underside nuts. USB faces rear. Plug it in, then fix the shelf to its two posts with M3 x 12 screws.",
        "<b>Separate the routes.</b> Secure the lower display cord before the shelf hides it. Route each jacket to its own rear channel, leaving socket slack. Keep both cords clear of vents and the shelf. Fit the tall two-slot gate.",
        "<b>Finish.</b> Fit the deck with four M3 x 10 screws, inverted mixing screen, shade and feet. Use independent USB leads to power the two boards."
    ], y, 9.6, 9)
    note(c, "The second board needs a software role", "This enclosure adds no firmware pairing or synchronized status display. The 8 x 8 front matrix suits icons, bars, a digit or scrolling short text. USB-down mounting may need 180-degree output rotation. Keep the full dashboard in your browser.", y - 2, 8.7)
    c.showPage()

    # 5 - Cable routes and retention.
    y = start_page(c, 5, "Cable routing", "Plug space. Slack. A removable exit.")
    y = picture(c, "routing.png", y + 2, 275)
    y = paragraph(c, "Rear view of both cable routes. Housings are transparent only for explanation. Cable curves and plugs are schematic; check actual fit and bend with your cords.", MARGIN, y - 4, WIDTH, 7.9, MUTED) - 13
    y = numbered(c, [
        "<b>Lay in the cable before the gate.</b> Remove the top deck and slide the gate upward. Plug the board in and lay the cable jacket in the channel. Never force the USB plug through the 7.2 mm cable notch.",
        "<b>Use the channels independently.</b> Solo has one exit. Duo has two: lamp cable down the rear cavity, display cable sideways from its right-angle plug and under the shelf. Jacket diameter allowance is about 6 mm.",
        "<b>Retain the jacket, not the socket.</b> Small ties through the floor slots stop cable sliding. Keep tie heads inside, leave a service loop at each board, and do not crush the jacket. A gentle external pull should stop at the tie.",
        "<b>Check closure.</b> With the gate and deck seated, neither cord should be kinked, stretched, pinched or trapped under the shelf. The gate is a removable cover, not a compression gland."
    ], y, 9.2, 8)
    note(c, "Two cables means two independent USB power paths", "A suitable external dual-port 5 V supply can feed both boards through separate leads; record the supply in apparatus notes. Keep its mains adapter outside the case. Do not join board 5 V pins or use a passive Y-splitter. No internal extender is validated.", y - 1, 9)
    c.showPage()

    # 6 - Slicer settings, acceptance, and evidence.
    y = start_page(c, 6, "Printing and validation", "A careful first print saves a reprint.")
    y = table(c, [["Setting", "Starting point for P1S / 0.4 mm nozzle"],
                  ["Scale / mode", "100%; millimetres; standard mode, not vase"],
                  ["Layers", "0.20 mm structures; 0.16 mm shade/screen; 0.20 mm films"],
                  ["Walls / infill", "3 walls; 15-20% structures; modeled optical shell, 0% infill"],
                  ["Top / bottom", "4-5 structural layers; solid screen; 3 layers for 0.6 mm film"],
                  ["Supports", "Off initially; inspect 2.6 mm vent and ~5.9 mm nut bridges"],
                  ["Orientation", "Use STL orientation; screen disc down, posts up; flip to assemble"],
                  ["Material", "Opaque base; neutral white/natural optical parts; test transmission"]], y, [124, 404], 8.5) - 13
    y = paragraph(c, "Use your filament's normal temperature/cooling profile. Inspect thin shade walls in the slicer: 1.2 mm radial thickness becomes about 0.85 mm normal on the 45-degree upper slope; the thinner alternative is about 0.57 mm there. Keep continuous walls and use a brim if the open shade rim lifts.", MARGIN, y, WIDTH, 8.8) - 13
    y = heading(c, "Before regular use", y, 12.5)
    y = paragraph(c, "Check that the PCB sits flat, the keeper avoids the populated faces, the feet clear fasteners/ties, both plugs remain accessible and all vents are open. Verify your saved color calibration and Wi-Fi still work. Begin at the project's conservative low brightness (previously 0.04), then test actual temperature. White plastic does not replace brightness limits.", MARGIN, y, WIDTH, 9.1) - 10
    y = paragraph(c, "Waveshare warns that excessive brightness can rapidly heat and damage the board [1]. PLA is suitable for initial low-brightness fit trials; PETG offers more material thermal margin, but neither is a substitute for physical thermal validation. Do not seal the vents or add stuffing. Stop if plastic softens, smells or the board behaves abnormally.", MARGIN, y, WIDTH, 8.8) - 13
    y = heading(c, "Editable, reproducible, and honest about fit", y, 12.5)
    y = paragraph(c, "Full CadQuery source, editable STEP files and validation records are included. User reports Solo provisionally assembled and powered; final screws remain pending. Measured fit/cable clearance, electrical/current, thermal and calibrated optical acceptance remain pending. Duo is unassembled. Actual board/cable dimensions remain unmeasured. See docs/README.md and VALIDATION.md.", MARGIN, y, WIDTH, 8.8) - 13
    y = heading(c, "References", y, 12)
    y = paragraph(c, '[1] Waveshare board resources and thermal warning:<br/><link href="https://docs.waveshare.com/ESP32-S3-Matrix" color="#087C82">docs.waveshare.com/ESP32-S3-Matrix</link>', MARGIN, y, WIDTH, 8.0) - 7
    y = paragraph(c, '[2] Waveshare official dimensional drawing (25 x 25 mm; R1 corners):<br/><link href="https://docs.waveshare.net/assets/images/ESP32-S3-Matrix_entity_4-f2ff12438008f6d521261f087156d46a.webp" color="#087C82">Official ESP32-S3-Matrix dimension artwork</link>', MARGIN, y, WIDTH, 8.0) - 7
    paragraph(c, "[3] PCB revision is unmarked in the reported build. No final Duo USB plug/cable fit has been measured.", MARGIN, y, WIDTH, 8.0, MUTED)
    c.save()
    (DOCS / "README.md").write_text(README.strip() + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    make_pdf()
