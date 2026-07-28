import json
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import (
    ImageContractError,
    load_publication_evidence,
    render_publish_status,
    validate_publication_evidence,
)


def manifest_for(platform: str = "toutiao") -> dict[str, object]:
    kinds = ("cover", "body", "body", "body")
    return {
        "images": [
            {
                "id": f"{platform}-{kind}-{index:02d}",
                "platform": platform,
                "kind": kind,
            }
            for index, kind in enumerate(kinds, start=1)
        ]
    }


def publication_evidence_for(
    manifest: dict[str, object], platform: str
) -> dict[str, object]:
    expected = [
        image
        for image in manifest["images"]
        if isinstance(image, dict) and image["platform"] == platform
    ]
    return {
        "schemaVersion": 1,
        "platforms": {
            platform: {
                "status": "published",
                "contentId": "content-123",
                "publicUrl": "https://example.com/content-123",
                "publishedAt": "2026-07-26T12:00:00+08:00",
                "declaration": "个人观点，仅供参考"
                if platform == "toutiao"
                else None,
                "images": [
                    {
                        "imageId": image["id"],
                        "expectedOrdinal": index,
                        "observedOrdinal": index,
                        "platformAssetId": f"asset-{index}",
                        "publicUrl": None,
                        "verified": True,
                        "diagnostic": "",
                    }
                    for index, image in enumerate(expected, start=1)
                ],
            }
        },
    }


class PublicationEvidenceTests(unittest.TestCase):
    def test_loads_only_a_json_object(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "publication-evidence.json"
            path.write_text('{"schemaVersion": 1}', encoding="utf-8")
            self.assertEqual(load_publication_evidence(path)["schemaVersion"], 1)
            path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(
                ImageContractError, "must contain one JSON object"
            ):
                load_publication_evidence(path)

    def test_accepts_exact_observed_order(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        self.assertEqual(
            validate_publication_evidence(manifest, evidence, "toutiao"), []
        )

    def test_accepts_published_content_without_a_public_url(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        evidence["platforms"]["toutiao"]["publicUrl"] = None
        self.assertEqual(
            validate_publication_evidence(manifest, evidence, "toutiao"), []
        )

    def test_rejects_reordered_and_unverified_images(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        images = evidence["platforms"]["toutiao"]["images"]
        images[0]["observedOrdinal"] = 2
        images[1]["verified"] = False
        errors = validate_publication_evidence(manifest, evidence, "toutiao")
        self.assertTrue(any("observed order mismatch" in error for error in errors))
        self.assertTrue(any("not verified" in error for error in errors))

    def test_renders_a_readable_status_without_private_asset_ids(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        status = render_publish_status(evidence)
        self.assertIn("content-123", status)
        self.assertIn("图片顺序已验证", status)
        self.assertNotIn("asset-1", status)

    def test_rejects_missing_extra_and_recursive_secret_fields(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        images = evidence["platforms"]["toutiao"]["images"]
        images.pop()
        images.append({
            "imageId": "toutiao-body-99",
            "expectedOrdinal": 99,
            "observedOrdinal": 99,
            "platformAssetId": "asset-99",
            "publicUrl": None,
            "verified": True,
            "diagnostic": "",
            "metadata": {"authorizationToken": "must-not-be-recorded"},
        })
        errors = validate_publication_evidence(manifest, evidence, "toutiao")
        self.assertTrue(any("missing publication image" in error for error in errors))
        self.assertTrue(any("unexpected publication image" in error for error in errors))
        self.assertTrue(any("secret field" in error for error in errors))

    def test_rejects_unsanitized_image_url_and_long_diagnostic(self) -> None:
        manifest = manifest_for()
        evidence = publication_evidence_for(manifest, "toutiao")
        item = evidence["platforms"]["toutiao"]["images"][0]
        item["platformAssetId"] = None
        item["publicUrl"] = "https://example.com/image.png?token=private"
        item["diagnostic"] = "x" * 501
        errors = validate_publication_evidence(manifest, evidence, "toutiao")
        self.assertTrue(any("not sanitized" in error for error in errors))
        self.assertTrue(any("500" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
