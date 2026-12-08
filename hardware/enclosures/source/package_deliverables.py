#!/usr/bin/env python3
"""Create allowlisted enclosure source and variant print packages."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import zipfile
from pathlib import Path, PurePosixPath


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_evidence(root: Path) -> set[str]:
    manifest = json.loads((root / "manifest.json").read_text())
    declared = {p["file"] for p in manifest["parts"].values()}
    step_declared = set(manifest.get("step_files", []))
    actual = {p.relative_to(root).as_posix() for p in (root / "stl").rglob("*.stl")}
    if not declared or declared != actual:
        raise RuntimeError(f"Manifest/STL mismatch: missing={sorted(declared-actual)}, unexpected={sorted(actual-declared)}")
    step_actual = {p.relative_to(root).as_posix() for p in (root / "step").rglob("*.step")}
    if not step_declared or step_actual != step_declared:
        raise RuntimeError(f"Manifest/STEP mismatch: missing={sorted(step_declared-step_actual)}, unexpected={sorted(step_actual-step_declared)}")
    part_names = set(manifest["parts"])
    if not {f"step/{name}.step" for name in part_names} <= step_declared:
        raise RuntimeError("A declared part has no corresponding editable STEP file")
    original_hashes = {}
    for line in (root / "imported_SHA256SUMS.txt").read_text().splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  ([^\\]+)", line)
        if not match or match.group(2) in original_hashes:
            raise RuntimeError("Malformed or duplicate original import checksum inventory")
        original_hashes[match.group(2)] = match.group(1)
    geometry = declared | step_declared
    if any(name not in original_hashes or digest(root / name) != original_hashes[name] for name in geometry):
        raise RuntimeError("An imported STL/STEP asset is missing or differs from its verified input hash")
    if manifest.get("units") != "mm" or any(item.get("part") not in part_names
            for entries in manifest.get("assemblies", {}).values() for item in entries):
        raise RuntimeError("Invalid units or unresolved assembly part reference")
    quantities = {label: {name: sum(item.get("part") == name for item in entries)
                          for name in part_names if any(item.get("part") == name for item in entries)}
                  for label, entries in manifest.get("assemblies", {}).items()}
    if quantities != manifest.get("variant_quantities"):
        raise RuntimeError("Declared variant quantities do not match assembly references")
    alternatives = manifest.get("alternatives", {})
    if not alternatives or any(len(options) < 2 or len(set(options)) != len(options) or
                               any(name not in part_names for name in options)
                               for options in alternatives.values()):
        raise RuntimeError("Invalid manifest alternatives")
    validation = json.loads((root / "mesh_validation.json").read_text())
    assets = validation.get("asset_sha256", {})
    if (not validation.get("all_pass") or validation.get("manifest_sha256") != digest(root / "manifest.json")
            or set(assets) != declared or any(digest(root / name) != value for name, value in assets.items())):
        raise RuntimeError("Mesh validation is missing, failed, stale, or does not match exact current STL assets/manifest")
    cad = json.loads((root / "cad_validation.json").read_text())
    if not {"solo", "duo"} <= set(cad) or any(cad[name].get("unintended_overlaps") != [] for name in ("solo", "duo")):
        raise RuntimeError("CAD assembly validation is missing or failed")
    cad_evidence = cad.get("validation_evidence", {})
    cad_assets = {p.relative_to(root).as_posix() for folder in ("stl", "step")
                  for p in (root / folder).rglob("*") if p.is_file()}
    if (cad_evidence.get("manifest_sha256") != digest(root / "manifest.json") or
            cad_evidence.get("builder_sha256") != digest(root / "source/build_enclosures.py") or
            set(cad_evidence.get("asset_sha256", {})) != cad_assets or
            any(digest(root / name) != value for name, value in cad_evidence["asset_sha256"].items())):
        raise RuntimeError("CAD validation is stale or does not match current manifest, builder, and STL/STEP assets")
    return declared


def inventory(root: Path) -> list[Path]:
    declared_stl = validate_evidence(root)
    manifest = json.loads((root / "manifest.json").read_text())
    allowed = ["LICENSE.txt", "manifest.json", "cad_validation.json", "mesh_validation.json",
               "import_provenance.json", "physical_status.json", "apparatus_manifest.json", "regeneration_validation.json", "imported_SHA256SUMS.txt", "README.md", "PRINT_ORDER.md",
               "BOM.md", "VALIDATION.md", "START_HERE.txt", "docs/README.md",
               "docs/PRINT_AND_ASSEMBLY.pdf", "previews/hero.png", "previews/exploded.png",
               "previews/routing.png", "previews/render_notes.txt"]
    allowed += ["source/build_enclosures.py", "source/render_previews.py", "source/make_guide.py",
                "source/verify_meshes.py", "source/package_deliverables.py",
                "source/test_package_deliverables.py", "source/requirements.txt",
                "source/requirements.lock.txt", "source/requirements-validation.lock.txt"]
    allowed += sorted(declared_stl) + sorted(manifest["step_files"])
    paths = [root / name for name in sorted(set(allowed))]
    missing = [p.relative_to(root).as_posix() for p in paths if not p.is_file()]
    if missing:
        raise RuntimeError(f"Required package file missing: {missing}")
    return paths


def write_package(path: Path, root: Path, selected: list[Path], top: str, note: str = "") -> None:
    members = {p.relative_to(root).as_posix(): p.read_bytes() for p in selected}
    if note:
        members["QUICK_START.md"] = note.encode()
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(members.items()))
    members["SHA256SUMS.txt"] = sums.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(members.items()):
            p = PurePosixPath(name)
            if p.is_absolute() or ".." in p.parts:
                raise RuntimeError(f"Unsafe package path: {name}")
            archive.writestr(f"{top}/{name}", data)
    with zipfile.ZipFile(path) as archive:
        if archive.testzip():
            raise RuntimeError(f"Archive CRC error in {path}")
        with tempfile.TemporaryDirectory() as temporary:
            archive.extractall(temporary)
            base = Path(temporary) / top
            checked = {}
            for line in (base / "SHA256SUMS.txt").read_text().splitlines():
                expected, name = line.split("  ", 1)
                p = (base / name).resolve()
                if not p.is_relative_to(base.resolve()) or not p.is_file() or digest(p) != expected:
                    raise RuntimeError(f"Round-trip checksum/inventory failure: {name}")
                checked[name] = expected
            if set(checked) != set(members) - {"SHA256SUMS.txt"}:
                raise RuntimeError("Round-trip package inventory mismatch")


def main(root: Path, output: Path) -> None:
    paths = inventory(root)
    output.mkdir(parents=True, exist_ok=True)
    version = json.loads((root / "manifest.json").read_text())["version"]
    write_package(output / f"Open_Mind_Lamp_Enclosures_{version}.zip", root, paths,
                  f"Open_Mind_Lamp_Enclosures_{version}")
    for variant in ("solo", "duo"):
        selected = [p for p in paths if (p.suffix == ".stl" and p.parent.name in ("common", "fit_tests", variant))
                    or p.relative_to(root).as_posix() in ("LICENSE.txt", "PRINT_ORDER.md", "BOM.md", "VALIDATION.md", "docs/README.md")]
        note = (f"# Open Mind Lamp {variant.title()} print pack — {version}\n\n"
                "Use mm and 100% scale. Follow PRINT_ORDER.md and the matching BOM column. "
                "Fit-test parts are optional; alternatives are not cumulative. Four feet are needed "
                "unless using adhesive feet. Full assembly and electrical/thermal/optical qualification remain pending.\n")
        write_package(output / f"Open_Mind_Lamp_{variant.title()}_{version}.zip", root, selected,
                      f"Open_Mind_Lamp_{variant.title()}_{version}", note)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[3] / "release/enclosures")
    args = parser.parse_args()
    main(args.root.resolve(), args.output.resolve())
