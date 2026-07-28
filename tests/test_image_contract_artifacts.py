import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import advance_status, inspect_image, reset_status, validate_artifacts
from tests.image_package_factory import generated_manifest, refresh_artifact, write_png


class ImageArtifactTests(unittest.TestCase):
    def test_accepts_exact_local_artifact_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            manifest = generated_manifest()
            write_png(package / manifest["images"][0]["file"], 2, 3)
            refresh_artifact(manifest["images"][0], package)
            self.assertEqual(validate_artifacts(package, manifest), [])
            manifest["images"][0]["sha256"] = "0" * 64
            manifest["images"][0]["width"] += 1
            errors = validate_artifacts(package, manifest)
            self.assertTrue(any("sha256 mismatch" in error for error in errors))
            self.assertTrue(any("dimension mismatch" in error for error in errors))

    def test_rejects_missing_non_image_and_oversized_dimensions(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            manifest = generated_manifest()
            self.assertTrue(any("image file is missing" in error for error in validate_artifacts(package, manifest)))
            path = package / manifest["images"][0]["file"]
            path.parent.mkdir(parents=True)
            path.write_bytes(b"not an image")
            manifest["images"][0].update(width=1, height=1, bytes=12, sha256="0" * 64)
            self.assertTrue(any("unsupported image signature" in error for error in validate_artifacts(package, manifest)))
            write_png(path, 4097, 1)
            with self.assertRaisesRegex(ValueError, "1 to 4096"):
                inspect_image(path)

    def test_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = root / "package"
            manifest = generated_manifest("images/wechat/linked.png")
            outside = root / "outside.png"
            write_png(outside)
            linked = package / manifest["images"][0]["file"]
            linked.parent.mkdir(parents=True)
            try:
                linked.symlink_to(outside)
            except OSError as error:
                self.skipTest(str(error))
            refresh_artifact(manifest["images"][0], package)
            self.assertTrue(any("escapes package" in error for error in validate_artifacts(package, manifest)))

    def test_lifecycle_transitions_and_resets(self):
        entry = {"status": "planned"}
        with self.assertRaisesRegex(ValueError, "planned to embedded"):
            advance_status(entry, "embedded")
        advance_status(entry, "generated")
        entry.update(width=1, height=1, bytes=1, sha256="a" * 64)
        advance_status(entry, "embedded")
        advance_status(entry, "verified")
        reset_status(entry, "generated")
        self.assertEqual(entry["sha256"], "a" * 64)
        reset_status(entry, "planned")
        self.assertEqual(entry, {"status": "planned"})


if __name__ == "__main__":
    unittest.main()
