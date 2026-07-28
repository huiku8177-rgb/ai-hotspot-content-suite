import sys
import unittest
from copy import deepcopy
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import load_manifest, paragraph_sha256, validate_schema


def valid_manifest():
    return {
        "schemaVersion": 1,
        "topicSlug": "openai-model-release",
        "visualTheme": {
            "style": "editorial technology illustration",
            "palette": ["#111827", "#2563EB", "#F9FAFB"],
            "avoid": ["provider logos", "fake interface text", "watermarks"],
        },
        "generator": None,
        "images": [
            {
                "id": "wechat-cover-01",
                "platform": "wechat",
                "kind": "cover",
                "file": "images/wechat/wechat-cover-01.png",
                "role": "Introduce the topic",
                "alt": "AI model release cover",
                "prompt": "Editorial technology cover",
                "targetSize": {"width": 900, "height": 500},
                "status": "planned",
            },
            {
                "id": "wechat-body-01",
                "platform": "wechat",
                "kind": "body",
                "file": "images/wechat/wechat-body-01.png",
                "anchor": {
                    "sectionId": "impact",
                    "afterParagraph": 1,
                    "textSha256": "0" * 64,
                },
                "role": "Explain the impact",
                "alt": "AI release impact",
                "prompt": "Editorial diagram of the release impact",
                "targetSize": {"width": 900, "height": 500},
                "status": "planned",
            },
        ],
        "exceptions": [],
    }


class ImageContractSchemaTests(unittest.TestCase):
    def test_loads_checked_in_template(self):
        path = REPOSITORY / "skills" / "publish-hotspot-content" / "assets" / "article-package-template" / "image-manifest.json"
        manifest = load_manifest(path)
        self.assertEqual(manifest["images"], [])
        self.assertEqual(validate_schema(manifest), [])

    def test_rejects_duplicate_ids_and_remote_paths(self):
        manifest = valid_manifest()
        manifest["images"][1]["id"] = manifest["images"][0]["id"]
        manifest["images"][1]["file"] = "https://example.com/card.png"
        errors = validate_schema(manifest)
        self.assertTrue(any("duplicate image id" in error for error in errors))
        self.assertTrue(any("package-relative" in error for error in errors))

    def test_paragraph_hash_normalizes_whitespace(self):
        self.assertEqual(
            paragraph_sha256("  AI\t模型\r\n今天  发布。 "),
            paragraph_sha256("AI 模型 今天 发布。"),
        )

    def test_generated_state_requires_generator_and_artifact(self):
        manifest = deepcopy(valid_manifest())
        manifest["images"][0]["status"] = "generated"
        errors = validate_schema(manifest)
        self.assertTrue(any("artifact metadata" in error for error in errors))
        self.assertTrue(any("generator is required" in error for error in errors))

    def test_body_card_and_cover_fields_are_conditional(self):
        manifest = deepcopy(valid_manifest())
        manifest["images"][0]["ordinal"] = 1
        manifest["images"][1].pop("anchor")
        errors = validate_schema(manifest)
        self.assertTrue(any("cover cannot" in error for error in errors))
        self.assertTrue(any("anchor has invalid" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
