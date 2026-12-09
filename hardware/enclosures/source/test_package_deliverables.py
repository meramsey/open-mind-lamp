import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("package_deliverables.py")
spec = importlib.util.spec_from_file_location("package_deliverables", MODULE)
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


class PackageEvidenceTests(unittest.TestCase):
    def setup_root(self, root):
        (root / "stl/common").mkdir(parents=True)
        asset = root / "stl/common/part.stl"
        asset.write_bytes(b"fixture mesh")
        step = root / "step/part.step"
        step.parent.mkdir()
        step.write_bytes(b"fixture step")
        (root / "step/part2.step").write_bytes(b"fixture alternative step")
        manifest = {"units": "mm", "parts": {"part": {"file": "stl/common/part.stl"}},
                    "step_files": ["step/part.step", "step/part2.step"], "assemblies": {"solo": [{"part": "part"}]},
                    "variant_quantities": {"solo": {"part": 1}},
                    "alternatives": {"fixture": ["part", "part2"]}}
        manifest["parts"]["part2"] = {"file": "stl/common/part2.stl"}
        (root / "stl/common/part2.stl").write_bytes(b"fixture alternative")
        (root / "manifest.json").write_text(json.dumps(manifest))
        import hashlib
        members = [asset, root / "stl/common/part2.stl", step, root / "step/part2.step"]
        (root / "imported_SHA256SUMS.txt").write_text("".join(
            f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n" for p in members))
        (root / "source").mkdir()
        builder = root / "source/build_enclosures.py"
        builder.write_text("fixture builder")
        geometry = members
        (root / "cad_validation.json").write_text(json.dumps({
            "solo": {"unintended_overlaps": []}, "duo": {"unintended_overlaps": []},
            "validation_evidence": {
                "manifest_sha256": package.digest(root / "manifest.json"),
                "builder_sha256": package.digest(builder),
                "asset_sha256": {p.relative_to(root).as_posix(): package.digest(p) for p in geometry}}}))
        (root / "mesh_validation.json").write_text(json.dumps({
            "all_pass": True,
            "manifest_sha256": package.digest(root / "manifest.json"),
            "asset_sha256": {"stl/common/part.stl": package.digest(asset),
                             "stl/common/part2.stl": package.digest(root / "stl/common/part2.stl")}}))

    def test_empty_manifest_is_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); (root / "stl").mkdir(); (root / "step").mkdir()
            (root / "manifest.json").write_text('{"units":"mm","parts":{},"step_files":[],"assemblies":{}}')
            with self.assertRaisesRegex(RuntimeError, "mismatch"):
                package.validate_evidence(root)

    def test_missing_and_unexpected_inventory_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.setup_root(root)
            (root / "stl/common/extra.stl").write_bytes(b"unexpected")
            with self.assertRaisesRegex(RuntimeError, "mismatch"):
                package.validate_evidence(root)

    def test_stale_asset_validation_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.setup_root(root)
            report = json.loads((root / "mesh_validation.json").read_text())
            report["asset_sha256"]["stl/common/part.stl"] = "0" * 64
            (root / "mesh_validation.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(RuntimeError, "stale"):
                package.validate_evidence(root)

    def test_current_manifest_and_asset_hashes_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.setup_root(root)
            self.assertEqual(package.validate_evidence(root), {"stl/common/part.stl", "stl/common/part2.stl"})

    def test_package_round_trip_checksums(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); self.setup_root(root)
            archive = root / "candidate.zip"
            selected = [root / "stl/common/part.stl", root / "step/part.step"]
            package.write_package(archive, root, selected, "RoundTrip", "quick start")
            self.assertTrue(archive.is_file())


if __name__ == "__main__":
    unittest.main()
