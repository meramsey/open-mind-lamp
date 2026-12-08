#!/usr/bin/env python3
"""Render the actual Open Mind Lamp enclosure STL assemblies in Blender.

Run: blender --background --python source/render_previews.py -- --view all
Requires Blender 4.3 or newer. No add-ons or external assets are needed.
The PCB, LEDs and USB cable bodies are schematic reference objects only.
The opal appearance and gentle glow illustrate intent, not measured optics.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[1]
SCALE = 0.001
OUTPUT = ROOT / "previews"
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def material(name, rgb, roughness=0.45, emission=0.0, alpha=1.0, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    p = nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Emission Color"].default_value = (*rgb, 1)
    p.inputs["Emission Strength"].default_value = emission
    if alpha < 1:
        out = nodes.get("Material Output")
        transparent = nodes.new("ShaderNodeBsdfTransparent")
        mix = nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = alpha
        mat.node_tree.links.new(transparent.outputs[0], mix.inputs[1])
        mat.node_tree.links.new(p.outputs[0], mix.inputs[2])
        mat.node_tree.links.new(mix.outputs[0], out.inputs["Surface"])
    return mat


def reset():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    # Some distribution builds omit OpenImageDenoise; do not require it.
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.035
    scene.cycles.max_bounces = 6
    scene.cycles.transparent_max_bounces = 16
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 1400
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world.color = (0.35, 0.35, 0.35)
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.84, 0.89, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    return {
        "base": material("Graphite matte polymer", (0.028, 0.046, 0.058), 0.48),
        "inner": material("Interior dark polymer", (0.075, 0.10, 0.12), 0.65),
        "ghost": material("Cutaway housing - illustrative", (0.30, 0.48, 0.56), 0.55, alpha=0.14),
        "opal_solo": material("Opal polymer - illustrative teal", (0.48, 0.82, 0.79), 0.58, emission=0.20),
        "opal_duo": material("Opal polymer - illustrative lavender", (0.70, 0.68, 0.93), 0.58, emission=0.18),
        "white": material("Neutral white polymer", (0.86, 0.88, 0.87), 0.65),
        "veil": material("Display veil - illustrative", (0.55, 0.86, 0.88), 0.65, alpha=0.24),
        "pcb": material("Schematic PCB", (0.023, 0.035, 0.040), 0.45),
        "metal": material("Schematic USB metal", (0.45, 0.48, 0.52), 0.24, metallic=0.8),
        "lamp_usb": material("Lamp USB cord", (0.60, 0.045, 0.085), 0.36),
        "display_usb": material("Display USB cord", (0.02, 0.30, 0.42), 0.40),
        "led": material("Schematic illuminated LED", (0.12, 0.64, 0.74), 0.38, emission=1.2),
        "led_off": material("Schematic unlit LED", (0.23, 0.28, 0.29), 0.45),
        "floor": material("Warm studio backdrop", (0.83, 0.825, 0.80), 0.78),
    }


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def smooth_mesh(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if hasattr(obj.data, "set_sharp_from_angle"):
        obj.data.set_sharp_from_angle(angle=math.radians(38))
    modifier = obj.modifiers.new("Preserve flat CAD surfaces", "WEIGHTED_NORMAL")
    modifier.keep_sharp = True
    modifier.weight = 50


def import_part(entry, offset, mat, extra=(0, 0, 0)):
    file = ROOT / MANIFEST["parts"][entry["part"]]["file"]
    bpy.ops.wm.stl_import(filepath=str(file))
    obj = bpy.context.object
    obj.name = entry["part"]
    obj.scale = (SCALE,) * 3
    obj.rotation_euler.x = math.radians(entry.get("rx", 0))
    obj.location = Vector(tuple((entry["xyz"][i] + offset[i] + extra[i]) * SCALE for i in range(3)))
    assign(obj, mat)
    smooth_mesh(obj)
    return obj


def cube(name, size_mm, xyz_mm, mat, bevel_mm=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=tuple(c * SCALE for c in xyz_mm))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = Vector(tuple(c * SCALE for c in size_mm))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    assign(obj, mat)
    if bevel_mm:
        bevel = obj.modifiers.new("Schematic rounded corners", "BEVEL")
        bevel.width = bevel_mm * SCALE
        bevel.segments = 3
        obj.modifiers.new("Schematic weighted normals", "WEIGHTED_NORMAL")
    return obj


def cable(name, pts, mat, radius_mm=2.2):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 24
    curve.bevel_depth = radius_mm * SCALE
    curve.bevel_resolution = 5
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(pts) - 1)
    for p, xyz in zip(spline.bezier_points, pts):
        p.co = Vector(tuple(c * SCALE for c in xyz))
        p.handle_left_type = "AUTO"
        p.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(obj)
    curve.materials.append(mat)
    return obj


def board(name, xyz, materials, display=False):
    # This PCB proxy intentionally avoids pretending to be an official STEP.
    # LED pitch is illustrative, not a dimension used by the printable parts.
    x, y, z = xyz
    if not display:
        cube(name + " PCB proxy", (25, 25, 1.6), (x, y, z + 0.8), materials["pcb"], 0.6)
        for row in range(8):
            for col in range(8):
                cube(name + " LED proxy", (2.0, 2.0, 0.8),
                     (x + (col - 3.5) * 2.65, y + (row - 3.5) * 2.65, z + 2.0), materials["led"], 0.12)
    else:
        cube(name + " PCB proxy", (25, 1.6, 25), (x, y + 0.8, z), materials["pcb"], 0.6)
        icon = ["00000000", "00111100", "00000110", "00000110", "00011100", "00110000", "00111110", "00000000"]
        for row in range(8):
            for col in range(8):
                cube(name + " LED proxy", (2.0, 0.8, 2.0),
                     (x + (col - 3.5) * 2.65, y - 0.4, z + (3.5 - row) * 2.65),
                     materials["led"] if icon[row][col] == "1" else materials["led_off"], 0.12)


def reference_cables(label, off, materials):
    x0, y0, z0 = off
    def shift(p):
        return (p[0] + x0, p[1] + y0, p[2] + z0)
    if label == "solo":
        cube("Schematic right-angle USB overmold", (27, 10, 7), shift((0, 18, 11)), materials["lamp_usb"], 2)
        cube("Schematic USB metal", (9, 8, 3), shift((0, 10, 12.5)), materials["metal"], 0.5)
        pts = [(13, 18, 11), (24, 22, 11), (20, 34, 10), (0, 44, 8.5), (0, 66, 8.5), (9, 95, 1.5)]
        cable("Solo USB routing - illustrative", [shift(p) for p in pts], materials["lamp_usb"])
    else:
        carrier = next(e for e in MANIFEST["assemblies"][label] if e["part"] == "lamp_board_carrier")
        dy = carrier["xyz"][1] - 10
        cube("Schematic lamp USB overmold", (27, 10, 7), shift((0, 33 + dy, 54)), materials["lamp_usb"], 2)
        cube("Schematic lamp USB metal", (9, 8, 3), shift((0, 25 + dy, 55.5)), materials["metal"], 0.5)
        pts = [(13, 33 + dy, 54), (27, 36 + dy, 54), (27, 51, 48),
               (18, 54, 28), (7.5, 54, 10), (7.5, 63, 8.5), (14, 96, 1.5)]
        cable("Duo lamp USB routing - illustrative", [shift(p) for p in pts], materials["lamp_usb"])
        cube("Schematic display USB overmold", (25, 7, 11), shift((0, -55, 27)), materials["display_usb"], 2)
        cube("Schematic display USB metal", (9, 3, 8), shift((0, -55.5, 36)), materials["metal"], 0.5)
        pts = [(-12, -55, 27), (-26, -46, 22), (-29, -21, 10), (-29, 22, 8.5), (-7.5, 48, 8.5), (-7.5, 64, 8.5), (-11, 95, 1.5)]
        cable("Duo display USB routing - illustrative", [shift(p) for p in pts], materials["display_usb"])


def assembly(label, off, materials, view):
    entries = MANIFEST["assemblies"][label]
    for entry in entries:
        name = entry["part"]
        if view == "routing" and ("shade" in name or "baffle" in name or "top_deck" in name):
            continue
        if "shade" in name:
            mat = materials["opal_" + label]
        elif "baffle" in name:
            mat = materials["white"]
        elif "window" in name:
            mat = materials["veil"]
        elif view == "routing" and (name.endswith("base") or name.endswith("display_panel")):
            mat = materials["ghost"]
        elif "carrier" in name or "keeper" in name or "shelf" in name:
            mat = materials["inner"]
        else:
            mat = materials["base"]
        extra = [0, 0, 0]
        if view == "exploded":
            if name.endswith("base") or "foot" in name:
                pass
            elif "shade" in name:
                extra[2] = 185 if label == "solo" else 205
            elif "baffle" in name:
                extra[2] = 140 if label == "solo" else 155
            elif "top_deck" in name:
                extra[2] = 105 if label == "solo" else 110
            elif "shelf" in name:
                extra[2] = 35
            elif "display_panel" in name or "window" in name or "display_bezel" in name or ("keeper" in name and entry.get("rx", 0) == -90):
                extra[1] = -50
            elif "carrier" in name:
                extra[2] = 43 if label == "solo" else 63
            elif "keeper" in name:
                extra[2] = 67 if label == "solo" else 87
            elif "usb_gate" in name:
                extra[1] = 24
        import_part(entry, off, mat, extra)
    carrier = next(e for e in entries if e["part"] == "lamp_board_carrier")
    board_lift = (58 if label == "solo" else 78) if view == "exploded" else 0
    board_xyz = tuple(off[i] + carrier["xyz"][i] + (10 + board_lift if i == 2 else 0) for i in range(3))
    board(label.title() + " lamp", board_xyz, materials)
    if label == "duo":
        board("Duo details", (off[0], off[1] - 59.6 - (50 if view == "exploded" else 0), off[2] + 52), materials, display=True)
    if view != "exploded":
        reference_cables(label, off, materials)


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio(materials, view):
    cube("Studio floor", (10000, 10000, 4), (0, 0, -5.3), materials["floor"])
    for name, xyz, power, size in [
        ("Large softbox left", (-0.35, -0.38, 0.6), 6, 0.45),
        ("Soft fill right", (0.4, -0.1, 0.35), 2.5, 0.38),
        ("Rim softbox", (0.0, 0.45, 0.65), 7, 0.4),
    ]:
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size = power, "DISK", size
        obj = bpy.data.objects.new(name, data)
        bpy.context.collection.objects.link(obj)
        obj.location = xyz
        point_at(obj, (0, 0, 0.1))
    data = bpy.data.cameras.new("Presentation camera")
    camera = bpy.data.objects.new("Presentation camera", data)
    bpy.context.collection.objects.link(camera)
    data.type = "ORTHO"
    data.lens = 50
    if view == "hero":
        camera.location = (0.33, -0.66, 0.35)
        target, scale = (0, 0, 0.082), 0.405
    elif view == "routing":
        camera.location = (0.34, 0.56, 0.58)
        target, scale = (0, 0.012, 0.025), 0.405
    else:
        camera.location = (0.40, -0.75, 0.46)
        target, scale = (0, 0, 0.187), 0.68
    point_at(camera, target)
    data.ortho_scale = scale
    bpy.context.scene.camera = camera


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=["all", "hero", "routing", "exploded"], default="all")
    parser.add_argument("--draft", action="store_true", help="Faster 1000px lighting/framing review")
    opts = parser.parse_args(args)
    OUTPUT.mkdir(exist_ok=True)
    views = ["hero", "routing", "exploded"] if opts.view == "all" else [opts.view]
    for view in views:
        materials = reset()
        offset = (-86 if view == "routing" else 86) if view != "exploded" else 100
        assembly("solo", (-offset, 0, 0), materials, view)
        assembly("duo", (offset, 0, 0), materials, view)
        studio(materials, view)
        if opts.draft:
            bpy.context.scene.cycles.samples = 24
            bpy.context.scene.render.resolution_percentage = 50
        bpy.context.scene.render.filepath = str(OUTPUT / f"{view}.png")
        bpy.ops.render.render(write_still=True)
        print(f"Rendered {view}: {OUTPUT / (view + '.png')}", flush=True)
    (OUTPUT / "render_notes.txt").write_text(
        "Geometry: actual supplied printable STL meshes, using manifest assembly transforms.\n"
        "Hero: illustrative opal appearance and light, not a measured optical prediction.\n"
        "Routing: transparent housing for explanation; actual base prints opaque.\n"
        "Layout: Solo on the left; Duo on the right in every view.\n"
        "Cable legend: red = lamp board, blue = details-display board.\n"
        "Display connection proxy uses a down-facing right-angle USB plug and sideways cord exit.\n"
        "PCBs, LEDs, USB bodies and cable curves are schematic references, not printable parts.\n"
        "Cable curves indicate routes; fit and bend radius must be checked with actual cords.\n"
        "Exploded preview is an assembly illustration; print separate STL files only.\n")


if __name__ == "__main__":
    main()
