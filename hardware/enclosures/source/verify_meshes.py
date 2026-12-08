#!/usr/bin/env python3
"""Validate the delivered binary STL meshes, independently of the CAD kernel.

Checks closed manifold edges, coherent winding, one connected shell, positive
volume, nonzero triangles, millimetre scale, bed placement and P1S envelope.
This is geometric validation; it does not certify physical fit or print quality.
"""

from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components


def verify_stl(path: Path) -> dict:
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    if len(data) != 84 + 50 * count:
        raise ValueError(f"Not a complete binary STL: {path}")
    dtype = np.dtype([("normal", "<f4", (3,)), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])
    raw = np.frombuffer(data, dtype=dtype, count=count, offset=84)
    triangles = raw["vertices"].astype(np.float64)
    coords, inverse = np.unique(np.round(triangles.reshape(-1, 3), 5), axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3)
    edges = np.concatenate((faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]))
    canonical, edge_index, uses = np.unique(np.sort(edges, axis=1), axis=0,
                                           return_inverse=True, return_counts=True)
    direction = np.where(edges[:, 0] < edges[:, 1], 1, -1)
    winding = np.bincount(edge_index, weights=direction, minlength=len(canonical))
    graph = coo_matrix((np.ones(len(canonical)), (canonical[:, 0], canonical[:, 1])),
                       shape=(len(coords), len(coords))).tocsr()
    components = int(connected_components(graph, directed=False, return_labels=False))
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    area2 = np.linalg.norm(cross, axis=1)
    volume = np.einsum("ij,ij->i", triangles[:, 0],
                        np.cross(triangles[:, 1], triangles[:, 2])).sum() / 6
    lo, hi = triangles.min(axis=(0, 1)), triangles.max(axis=(0, 1))
    dims = hi - lo
    checks = {
        "closed_manifold": bool(np.all(uses == 2)),
        "consistent_winding": bool(np.all(winding == 0)),
        "one_connected_shell": components == 1,
        "nondegenerate_triangles": bool(np.all(area2 > 1e-10)),
        "positive_volume": bool(volume > 0),
        "print_bed_z_zero": bool(abs(lo[2]) < 0.001),
        "fits_256mm_printer_envelope": bool(np.all(dims <= 256)),
    }
    return {"file": str(path), "triangles": count, "vertices": len(coords),
            "boundary_edges": int(np.count_nonzero(uses == 1)),
            "nonmanifold_edges": int(np.count_nonzero(uses > 2)),
            "connected_shells": components, "mesh_volume_mm3": round(float(volume), 3),
            "bounds_mm": [[round(float(v), 4) for v in lo], [round(float(v), 4) for v in hi]],
            "checks": checks, "pass": all(checks.values())}


def main(root: Path, output: Path | None = None):
    manifest = json.loads((root / "manifest.json").read_text())
    declared = {part["file"]: part for part in manifest.get("parts", {}).values()}
    if not declared:
        raise SystemExit("Manifest contains no expected parts")
    actual = {p.relative_to(root).as_posix() for p in (root / "stl").rglob("*.stl")}
    if actual != set(declared):
        raise SystemExit(f"STL inventory mismatch: missing={sorted(set(declared)-actual)}, unexpected={sorted(actual-set(declared))}")
    report = {"scope": "Digital mesh checks only; physical validation pending", "parts": []}
    for rel in sorted(declared):
        path = root / rel
        result = verify_stl(path)
        result["file"] = rel
        expected = declared[rel].get("size_mm")
        if not isinstance(expected, list) or len(expected) != 3:
            raise SystemExit(f"Missing manifest dimensions for {rel}")
        measured = [b - a for a, b in zip(result["bounds_mm"][0], result["bounds_mm"][1])]
        result["manifest_dimensions_mm"] = expected
        result["dimension_match_0p05mm"] = all(abs(a-b) <= 0.05 for a, b in zip(measured, expected))
        result["pass"] = result["pass"] and result["dimension_match_0p05mm"]
        report["parts"].append(result)
        print(f"{'PASS' if result['pass'] else 'FAIL'} {path.name}: {result['triangles']} triangles")
    report["all_pass"] = bool(report["parts"]) and all(p["pass"] for p in report["parts"])
    report["part_count"] = len(report["parts"])
    report["manifest_sha256"] = __import__("hashlib").sha256((root / "manifest.json").read_bytes()).hexdigest()
    report["asset_sha256"] = {rel: __import__("hashlib").sha256((root / rel).read_bytes()).hexdigest() for rel in sorted(declared)}
    (output or root / "mesh_validation.json").write_text(json.dumps(report, indent=2) + "\n")
    if not report["all_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    main(args.root.resolve(), args.output.resolve() if args.output else None)
