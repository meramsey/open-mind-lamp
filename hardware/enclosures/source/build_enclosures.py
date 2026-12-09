#!/usr/bin/env python3
"""Open Mind Lamp enclosure family, mechanical prototype 1.0.

Original parametric CAD, MIT licensed. Requires CadQuery 2.7.0.
Run from any directory: python build_enclosures.py --output ../

All lengths are millimetres. STLs are separate parts, already oriented for
printing. STEP files preserve editable solids. The assembly manifest records
transforms for previews; never print the assembled preview as one object.

Manufacturer-confirmed: PCB 25 x 25, corner R1; side holes are electrical.
Clearances, PCB thickness envelope, cable bay and optical geometry are DESIGN
ALLOWANCES, not measured specifications of the user's cable or board revision.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib


BOARD = 25.0
POCKET = 26.0
EDGE_APERTURE = 23.4
BOARD_SEAT = 10.0
KEEPER_Z = 12.6
KEEPER_T = 1.6
FLOOR = 4.8
SOLO_H = 34.0
DUO_H = 76.0
DECK_T = 2.4
SHADE_INNER_R = 45.4
COLLAR_R = 45.0
COLLAR_H = 7.0
NUT_AF = 5.8
NUT_R = NUT_AF / math.sqrt(3)
EPS = 0.05


def box(w, d, h, x=0, y=0, z=0):
    return cq.Workplane("XY").box(w, d, h, centered=(True, True, False)).translate((x, y, z)).val()


def cylinder(r, h, x=0, y=0, z=0):
    return cq.Workplane("XY").circle(r).extrude(h).translate((x, y, z)).val()


def rounded_box(w, d, h, r=3.0, x=0, y=0, z=0):
    p = cq.Workplane("XY").box(w, d, h, centered=(True, True, False))
    if r:
        p = p.edges("|Z").fillet(r)
    return p.translate((x, y, z)).val()


def hex_prism(h, x=0, y=0, z=0):
    return cq.Workplane("XY").polygon(6, 2 * NUT_R).extrude(h).translate((x, y, z)).val()


def fuse_all(parts):
    out = parts[0]
    for part in parts[1:]:
        out = out.fuse(part)
    return out.clean()


def cut_all(part, cutters):
    out = part
    for cutter in cutters:
        out = out.cut(cutter)
    return out.clean()


def nut_post(x, y, height, radius=5.5):
    p = cylinder(radius, height, x, y)
    # A solid 3mm roof CAPTURES the nut axially. An open-top hex recess would
    # merely lift the nut out when a lid screw is tightened and is not used.
    angle = math.degrees(math.atan2(-y, -x))
    nut = hex_prism(2.7).rotate((0, 0, 0), (0, 0, 1), angle)
    entry = box(11, 5.9, 2.7, x=5.5).rotate((0, 0, 0), (0, 0, 1), angle)
    slot = nut.fuse(entry).translate((x, y, height - 5.7))
    return cut_all(p, [cylinder(1.7, 12, x, y, height - 11.5), slot])


def floor_nut(part, x, y, top=FLOOR):
    return cut_all(part, [cylinder(1.7, top + 1, x, y, -0.5),
                          hex_prism(2.6, x, y, -0.1)])


def carrier():
    # Open rear and open central floor preserve space around populated faces.
    floor = rounded_box(48, 36, 2.4, 3)
    floor = floor.cut(box(22.8, 30, 3.4, z=-0.5))
    parts = [floor]
    for sign in (-1, 1):
        # Side walls and narrow insulating ledges contact the PCB margin only.
        parts.append(box(2.4, 28.0, KEEPER_Z, x=sign * 14.2))
        parts.append(box(1.3, 25.0, 0.8, x=sign * 12.35, z=BOARD_SEAT - 0.8))
        gusset = cq.Workplane("XZ").polyline([(11.7, 9.2), (13.0, 7.9), (13.1, 9.2)]).close().extrude(25).translate((0, 12.5, 0)).val()
        if sign < 0:
            gusset = gusset.rotate((0, 0, 0), (0, 0, 1), 180)
        parts.append(gusset)
        parts.append(box(9, 10, KEEPER_Z, x=sign * 19.0))
        parts.append(box(4.8, 1.6, KEEPER_Z, x=sign * 13.0, y=13.8))
    parts.append(box(30.8, 1.6, KEEPER_Z, y=-13.8))
    out = fuse_all(parts)
    return cut_all(out, [cylinder(1.7, 15, x=s * 19, z=-0.5) for s in (-1, 1)])


def keeper():
    # A loose keeper deliberately does not clamp an unmeasured PCB thickness.
    p = rounded_box(48, 30.8, KEEPER_T, 3)
    p = p.cut(box(EDGE_APERTURE, 24.4, 3, y=0.5, z=-0.5))
    p = p.cut(box(20, 9, 3, y=14, z=-0.5))
    return cut_all(p, [cylinder(1.7, 3, x=s * 19, z=-0.5) for s in (-1, 1)])


def rear_rails(body, height, rear_y):
    # A top-loading gate creates a split cable exit. Plugs are never threaded
    # through the 7.2 mm cable openings. Removing the deck releases the gate.
    p = body.fuse(box(48, 9.2, height, y=rear_y - 4.6))
    p = p.cut(box(36, 13, height, y=rear_y - 4.0, z=FLOOR))
    p = p.cut(box(42.7, 2.9, height, y=rear_y - 2.5, z=FLOOR))
    return p.clean()


def rear_gate(height, double=False):
    # Print flat. Local XY becomes the vertical rear panel in the assembly.
    gate_h = height - FLOOR - 0.3
    p = box(42.0, gate_h, 2.4, y=gate_h / 2)
    xs = (-7.5, 7.5) if double else (0,)
    for x in xs:
        # Open-ended slot with a round top; accommodates cables up to 6 mm OD.
        slot = box(7.2, 5.2, 4, x=x, y=2.0, z=-0.5)
        slot = slot.fuse(cylinder(3.6, 4, x=x, y=4.6, z=-0.5))
        p = p.cut(slot)
    # Finger recess at upper edge does not lock the gate shut.
    p = p.cut(cylinder(6, 4, y=gate_h + 3, z=-0.5))
    return p.clean()


def add_floor_guides_and_ties(part, rear_y, double=False):
    # The channels locate only the cable jacket. Zip ties provide retention;
    # the gate is not a compression gland and does not grip cables by itself.
    centers = (-7.5, 7.5) if double else (0,)
    for x in centers:
        for side in (-1, 1):
            part = part.fuse(box(1.6, 12, 3.2,
                                 x=x + side * 4.6, y=rear_y - 12, z=FLOOR))
            part = part.cut(rounded_box(2.8, 7, FLOOR + 1, 0.6,
                                        x=x + side * 6.2, y=rear_y - 12, z=-0.5))
    return part.clean()


def add_side_vents(part, width, z0):
    # Narrow bridges only. Side apertures are remote from the two LED faces.
    for sign in (-1, 1):
        for yy in (-15, -8, -1, 6, 13):
            part = part.cut(box(10, 2.6, 10, x=sign * (width / 2 - 1), y=yy, z=z0))
    return part.clean()


SOLO_BOLTS = [(48, 0), (-48, 0), (0, -48)]
DUO_BOLTS = [(59, 44), (-59, 44), (59, -44), (-59, -44)]


def solo_body():
    p = cylinder(56, SOLO_H).cut(cylinder(52.8, SOLO_H, z=FLOOR))
    p = rear_rails(p, SOLO_H, 56)
    p = fuse_all([p] + [nut_post(x, y, SOLO_H) for x, y in SOLO_BOLTS])
    for x in (-19, 19):
        p = floor_nut(p, x, -5)
    p = add_floor_guides_and_ties(p, 56)
    return add_side_vents(p, 112, 12)


def front_fastener(x, z):
    # Axis starts at the outer front wall and points into the enclosure.
    outer = cylinder(4.8, 6.0)
    hole = cylinder(1.7, 8, z=-1)
    nut = hex_prism(3.0, z=3.4)
    p = cut_all(outer, [hole, nut])
    return p.rotate((0, 0, 0), (1, 0, 0), -90).translate((x, -62, z))


def duo_body():
    p = rounded_box(132, 124, DUO_H, 17)
    p = p.cut(rounded_box(125.6, 117.6, DUO_H, 13.8, z=FLOOR))
    p = rear_rails(p, DUO_H, 62)
    p = p.cut(box(50, 14, DUO_H, y=-61, z=14))
    p = fuse_all([p] + [nut_post(x, y, DUO_H) for x, y in DUO_BOLTS]
                 + [nut_post(x, 10, 43.0, 5.5) for x in (-45, 45)]
                 + [front_fastener(x, z) for x in (-28, 28) for z in (20, 70)])
    # Continue the panel fastener holes through the original front wall.
    for x in (-28, 28):
        for zz in (20, 70):
            hole = cylinder(1.7, 12).rotate((0, 0, 0), (1, 0, 0), -90).translate((x, -66, zz))
            nut = hex_prism(3).rotate((0, 0, 0), (1, 0, 0), -90).translate((x, -58.6, zz))
            p = p.cut(hole).cut(nut)
    p = add_floor_guides_and_ties(p, 62, True)
    return add_side_vents(p, 132, 16)


def lamp_shelf():
    p = rounded_box(104, 74, FLOOR, 7, y=10)
    # Lightening/air passages avoid the board support and attachment locations.
    for x in (-35, 35):
        for y in (-10, 30):
            p = p.cut(rounded_box(10, 16, 6, 2, x=x, y=y, z=-0.5))
    for x in (-19, 19):
        p = floor_nut(p, x, -5)
    for x in (-45, 45):
        p = p.cut(cylinder(1.7, 6, x=x, y=10, z=-0.5))
    return p.clean()


def deck(double=False):
    p = rounded_box(132, 124, DECK_T, 17) if double else cylinder(56, DECK_T)
    collar = cylinder(COLLAR_R, COLLAR_H, z=DECK_T).cut(
        cylinder(COLLAR_R - 2.0, COLLAR_H + 1, z=DECK_T - 0.5))
    p = p.fuse(collar)
    # Common large light opening; its rim does not act as a tight PCB cut-out.
    p = p.cut(rounded_box(38, 48, DECK_T + 1, 4, y=-3, z=-0.5))
    # Mixing-screen pins: cardinal positions are separate from the aperture.
    for x, y in [(27, 0), (-27, 0), (0, 31), (0, -31)]:
        p = p.cut(box(3.6, 3.6, DECK_T + 1, x=x, y=y, z=-0.5))
    for x, y in (DUO_BOLTS if double else SOLO_BOLTS):
        p = p.cut(cylinder(1.7, DECK_T + 1, x=x, y=y, z=-0.5))
    # Small convection holes beneath shade, outside the mixing screen.
    for a in (30, 60, 120, 150, 210, 240, 300, 330):
        x, y = 38 * math.cos(math.radians(a)), 38 * math.sin(math.radians(a))
        p = p.cut(cylinder(2.2, DECK_T + 1, x=x, y=y, z=-0.5))
    return p.clean()


SHADE_PROFILE = [(0, 46.6), (7, 46.6), (13, 47.4), (21, 48.5),
                 (29, 49.0), (49, 49.0), (59, 48.0), (67, 45.0),
                 (75, 40.0), (83, 33.0), (91, 25.0), (99, 17.0), (107, 9.0)]


def shade_outline(wall=1.2, short=False):
    # Axial wall measurement is radial: at 45-degree roof the normal thickness
    # is wall/sqrt(2), so a 1.2 mm radial wall is at least 0.85 mm normal.
    profile = SHADE_PROFILE[:2] if short else SHADE_PROFILE
    outer = [(r, z) for z, r in profile]
    inner = []
    for z, r in reversed(profile):
        # Both versions retain the same 0.4 mm radial collar clearance.
        ir = SHADE_INNER_R if z <= 7 else r - wall
        inner.append((ir, z))
    return outer + inner


def shade(wall=1.2, short=False):
    return cq.Workplane("XZ").polyline(shade_outline(wall, short)).close().revolve(360, (0, 0), (0, 1)).val()


def export_shade_mesh(path, wall=1.2, segments=256):
    """Mesh the same closed CAD profile with a welded periodic angle grid.

    This avoids degenerate seam triangles seen in OCC's default tessellation
    of the many joined conical faces. The STEP retains the analytic surface.
    """
    outline = shade_outline(wall)
    vertices = [[(r * math.cos(2 * math.pi * j / segments),
                  r * math.sin(2 * math.pi * j / segments), z)
                 for j in range(segments)] for r, z in outline]
    triangles = []
    for i in range(len(outline)):
        ni = (i + 1) % len(outline)
        for j in range(segments):
            nj = (j + 1) % segments
            triangles.extend([(vertices[i][j], vertices[i][nj], vertices[ni][nj]),
                              (vertices[i][j], vertices[ni][nj], vertices[ni][j])])
    with Path(path).open("wb") as stream:
        stream.write(b"Open Mind Lamp: periodic closed-profile shade mesh".ljust(80, b" "))
        stream.write(struct.pack("<I", len(triangles)))
        for a, b, c in triangles:
            u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
            n = [u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0]]
            length = math.sqrt(sum(t*t for t in n))
            n = [t / length for t in n]
            stream.write(struct.pack("<12fH", *n, *a, *b, *c, 0))


def mixing_baffle():
    # Flat disc is printed ON the bed; posts grow upward. In assembly flip it
    # over so the screen is above the LEDs and the pegs enter the deck holes.
    p = cylinder(34, 1.2)
    for x, y in [(27, 0), (-27, 0), (0, 31), (0, -31)]:
        p = p.fuse(box(3.0, 3.0, 18.0, x=x, y=y, z=1.2))
        # Shoulder stops the peg at the deck surface instead of falling through.
        p = p.fuse(box(5.0, 5.0, 1.2, x=x, y=y, z=15.0))
    return p.clean()


def display_panel():
    # Print visible front face on the bed. Local +Y points DOWN when installed;
    # the display PCB's USB-C edge therefore faces the lower connector bay.
    p = rounded_box(64, 62, 2.4, 3, y=7)
    p = p.cut(box(EDGE_APERTURE, EDGE_APERTURE, 14, z=-0.5))
    # A separate bezel holds the optional thin window. This avoids printing
    # a floating inward lip above a large front-side recess.
    parts = [p]
    for sign in (-1, 1):
        parts.append(box(2.4, 28, 7.4, x=sign * 14.2))
        parts.append(box(1.3, 25, 2.4, x=sign * 12.35, z=2.4))
        parts.append(box(9, 10, 7.4, x=sign * 19))
        parts.append(box(4.8, 1.6, 7.4, x=sign * 13.0, y=13.8))
    parts.append(box(30.8, 1.6, 7.4, y=-13.8))
    p = fuse_all(parts)
    for x in (-19, 19):
        p = p.cut(cylinder(1.35, 6.6, x=x, z=1.0))
    for x in (-28, 28):
        for y in (-18, 32):
            p = p.cut(cylinder(1.7, 4, x=x, y=y, z=-0.5))
    return p.clean()


def display_window(thickness=0.6):
    return rounded_box(32.0, 32.0, thickness, 1.4)


def display_bezel():
    p = rounded_box(38, 38, 2.4, 3)
    p = p.cut(rounded_box(31, 31, 3.4, 1.0, z=-0.5))
    p = p.cut(rounded_box(32.6, 32.6, 1.2, 1.6, z=1.4))
    return p.clean()


def foot():
    return rounded_box(12, 12, 3.2, 3)


def coupon_collar():
    # A short full ring checks circular fit, rather than a misleading flat slot.
    return cylinder(48, 1.2).cut(cylinder(42, 2, z=-0.2)).fuse(
        cylinder(COLLAR_R, 6, z=1.2).cut(cylinder(43, 7, z=0.8))).clean()


def usb_coupon():
    # Two 7.2mm cable slots; the taller open bay shows a 40 x 30 plan envelope.
    p = box(46, 36, 1.6)
    p = p.cut(box(40, 30, 3, z=-0.5))
    p = p.fuse(box(46, 2.4, 20, y=-16.8))
    for x in (-7.5, 7.5):
        p = p.cut(box(7.2, 4, 5.2, x=x, y=-16.8, z=16))
        c = cylinder(3.6, 4).rotate((0, 0, 0), (1, 0, 0), 90).translate((x, -14.8, 16))
        p = p.cut(c)
    return p.clean()


def transform(shape, entry):
    angle = entry.get("rx", 0)
    if angle:
        shape = shape.rotate((0, 0, 0), (1, 0, 0), angle)
    return shape.translate(tuple(entry.get("xyz", [0, 0, 0])))


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    parts = {}
    meta = {}

    def add(group, name, s, material, note):
        s = s.clean()
        assert s.isValid(), f"Invalid CAD: {name}"
        assert len(s.Solids()) == 1, f"Disconnected CAD: {name}"
        path = output / "stl" / group / f"{name}.stl"
        path.parent.mkdir(parents=True, exist_ok=True)
        assert s.exportStl(str(path), tolerance=0.035, angularTolerance=0.10,
                           ascii=False, relative=False), name
        if name.startswith("opal_shade_"):
            export_shade_mesh(path, wall=0.8 if "0p8" in name else 1.2)
        step = output / "step" / f"{name}.step"
        step.parent.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(s, str(step))
        # Use analytic extents, not a tessellation-expanded display box.
        b = Bnd_Box()
        BRepBndLib.AddOptimal_s(s.wrapped, b, False, False)
        xmin, ymin, zmin, xmax, ymax, zmax = b.Get()
        info = {"file": path.relative_to(output).as_posix(), "material": material,
                "note": note, "size_mm": [round(xmax-xmin, 3), round(ymax-ymin, 3), round(zmax-zmin, 3)],
                "cad_volume_mm3": round(s.Volume(), 2), "z_min_mm": round(zmin, 5),
                "valid_solid": True, "solids": len(s.Solids())}
        assert abs(zmin) < 0.001, (name, zmin)
        parts[name], meta[name] = s, info
        print(f"Exported {name}: {info['size_mm']}", flush=True)

    add("common", "lamp_board_carrier", carrier(), "opaque", "Small first-print PCB fit check; 26mm pocket; bare PCB only.")
    add("common", "board_keeper", keeper(), "opaque", "One per board. Narrow perimeter contact; do not force or bend PCB.")
    add("common", "opal_shade_1p2mm", shade(), "neutral_white", "Recommended shade. Open rim down; standard mode, not vase.")
    add("common", "opal_shade_0p8mm_alternative", shade(0.8), "neutral_white", "Alternative, not an extra part. Thinner optical shell, identical collar fit.")
    add("common", "mixing_baffle", mixing_baffle(), "neutral_white", "Print flat disc down; flip for assembly. Keeps a direct top view off LEDs.")
    add("common", "foot_pad_print_four", foot(), "opaque_or_TPU", "Four per enclosure, attached with double-sided tape; rubber feet also work.")
    add("solo", "solo_base", solo_body(), "opaque", "Open top up; floor down. Captive M3 nuts inserted from top/underside as documented.")
    add("solo", "solo_top_deck", deck(), "opaque", "Flat face down; shade collar up.")
    add("solo", "solo_usb_gate", rear_gate(SOLO_H), "opaque", "Print flat. Slide down into rear rails after routing cable.")
    add("duo", "duo_base", duo_body(), "opaque", "Open top up; two internal cable channels and lower display plug bay.")
    add("duo", "duo_top_deck", deck(True), "opaque", "Flat face down; shade collar up.")
    add("duo", "duo_usb_gate", rear_gate(DUO_H, True), "opaque", "Print flat; two cable-only openings, shared removable rear gate.")
    add("duo", "duo_lamp_shelf", lamp_shelf(), "opaque", "Carrier shelf at z43; open holes allow convection and cable access.")
    add("duo", "duo_display_panel", display_panel(), "opaque", "Front face down. USB on display board faces DOWN when installed.")
    add("duo", "duo_display_bezel", display_bezel(), "opaque", "Flat front face down; rear pocket up. Tape outer blank rim to panel, trapping window.")
    add("duo", "duo_display_window_0p6mm", display_window(), "neutral_white", "Optional; 0.6mm insert held behind separate bezel. No adhesive over lit pixels.")
    add("duo", "duo_display_window_0p4mm_alternative", display_window(0.4), "neutral_white", "Alternative window if 0.6mm is too dim or blurs pixels.")
    add("fit_tests", "shade_socket_test", coupon_collar(), "opaque", "Male collar fit test; pair with short shade ring.")
    add("fit_tests", "shade_ring_test", shade(short=True), "neutral_white", "Female ring at actual diameter, not a miniature.")
    add("fit_tests", "usb_route_test", usb_coupon(), "opaque", "40x30 bay footprint; 20mm wall; tests jacket slot, not universal plug fit.")
    for t in (0.8, 1.2, 1.6):
        add("fit_tests", f"diffusion_tile_{str(t).replace('.', 'p')}mm",
            rounded_box(30, 30, t, 2), "neutral_white", "Hold away from bare LEDs to compare filament diffusion.")

    def item(part, xyz=(0, 0, 0), rx=0):
        return {"part": part, "xyz": list(xyz), "rx": rx}

    def optical(h):
        return [item("opal_shade_1p2mm", (0, 0, h + DECK_T)),
                item("mixing_baffle", (0, 0, h + DECK_T + 16.2), 180)]

    solo = [item("solo_base"), item("solo_top_deck", (0, 0, SOLO_H)),
            item("lamp_board_carrier", (0, -5, FLOOR)),
            item("board_keeper", (0, -5, FLOOR + KEEPER_Z)),
            item("solo_usb_gate", (0, 54.7, FLOOR + 0.15), 90)] + optical(SOLO_H)
    duo = [item("duo_base"), item("duo_top_deck", (0, 0, DUO_H)),
           item("duo_lamp_shelf", (0, 0, 43)),
           item("lamp_board_carrier", (0, -5, 43 + FLOOR)),
           item("board_keeper", (0, -5, 43 + FLOOR + KEEPER_Z)),
           item("duo_usb_gate", (0, 60.7, FLOOR + 0.15), 90),
           item("duo_display_panel", (0, -64.4, 52), -90),
           item("board_keeper", (0, -57.0, 52), -90),
           item("duo_display_bezel", (0, -66.8, 52), -90),
           item("duo_display_window_0p6mm", (0, -65.4, 52), -90)] + optical(DUO_H)
    for assembly, xy in [(solo, 32), (duo, 45)]:
        for x in (-xy, xy):
            for y in (-xy, xy):
                assembly.append(item("foot_pad_print_four", (x, y, -3.2)))

    manifest = {"name": "Open Mind Lamp - Solo and Duo", "version": "1.0-fit-prototype",
                "units": "mm", "cadquery": cq.__version__, "parts": meta,
                "step_files": [f"step/{name}.step" for name in meta] +
                              ["step/solo_assembly.step", "step/duo_assembly.step"],
                "assemblies": {"solo": solo, "duo": duo},
                "variant_quantities": {label: {name: sum(e["part"] == name for e in entries)
                                      for name in meta if any(e["part"] == name for e in entries)}
                                       for label, entries in (("solo", solo), ("duo", duo))},
                "alternatives": {"shade": ["opal_shade_1p2mm", "opal_shade_0p8mm_alternative"],
                                 "duo_display_window": ["duo_display_window_0p6mm",
                                                        "duo_display_window_0p4mm_alternative"]},
                "board_reference": {"width_mm": 25, "depth_mm": 25, "corner_radius_mm": 1,
                    "reference_only_thickness_mm": 1.6, "thickness_is_assumed": True,
                    "mechanical_mounting_holes": False},
                "physical_validation_record": "See physical_status.json; maintained independently of CAD regeneration.",
                "slicer": {"units": "mm", "scale": "100%", "nozzle_mm": 0.4,
                           "body_layer_mm": 0.2, "shade_layer_mm": 0.16,
                           "supports": "off; inspect thin bridges in preview", "vase_mode": False}}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    assembly_reports = {}
    for label, entries in manifest["assemblies"].items():
        assy = cq.Assembly(name=label)
        placed = []
        for n, e in enumerate(entries):
            sh = transform(parts[e["part"]], e)
            assy.add(sh, name=f"{n:02d}_{e['part']}")
            placed.append((e["part"], sh))
        assy.export(str(output / "step" / f"{label}_assembly.step"))
        collisions = []
        for i, (na, sa) in enumerate(placed):
            for nb, sb in placed[i + 1:]:
                overlap = sa.intersect(sb).Volume()
                if overlap > 0.05:
                    collisions.append({"a": na, "b": nb, "overlap_mm3": round(overlap, 4)})
        assembly_reports[label] = {"part_count": len(entries), "unintended_overlaps": collisions}
    (output / "cad_validation.json").write_text(json.dumps(assembly_reports, indent=2) + "\n")
    print(json.dumps(assembly_reports, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1])
    run(parser.parse_args().output.resolve())
