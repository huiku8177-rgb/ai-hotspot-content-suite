import tempfile
import sys
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import toutiao_body_range, validate_platform_rules


def entry(platform, kind, number, width=900, height=500):
    payload = {
        "id": f"{platform}-{kind}-{number:02d}",
        "platform": platform,
        "kind": kind,
        "targetSize": {"width": width, "height": height},
    }
    if kind == "card":
        payload["ordinal"] = number
    return payload


class PlatformRulesTests(unittest.TestCase):
    def test_toutiao_threshold_boundaries(self):
        self.assertEqual([toutiao_body_range(value) for value in (1199, 1200, 2499, 2500)], [(1, 2), (2, 3), (2, 3), (3, 5)])

    def test_accepts_valid_platform_counts_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            (package / "toutiao.md").write_text("中" * 2600, encoding="utf-8")
            images = [
                entry("wechat", "cover", 1), entry("toutiao", "cover", 1),
                entry("xiaohongshu", "cover", 1, 900, 1200),
                *[entry("wechat", "body", index) for index in range(1, 3)],
                *[entry("toutiao", "body", index) for index in range(1, 4)],
                *[entry("xiaohongshu", "card", index, 900, 1200) for index in range(1, 5)],
            ]
            manifest = {"images": images, "exceptions": []}
            self.assertEqual(validate_platform_rules(package, manifest), [])
            images.pop(next(index for index, value in enumerate(images) if value["id"] == "wechat-body-02"))
            images[-1]["ordinal"] = 6
            errors = validate_platform_rules(package, manifest)
            self.assertTrue(any("WeChat requires 2 to 4" in error for error in errors))
            self.assertTrue(any("ordinals must be contiguous" in error for error in errors))

    def test_toutiao_zero_images_requires_complete_human_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            (package / "toutiao.md").write_text("中" * 100, encoding="utf-8")
            images = [
                entry("wechat", "cover", 1), entry("toutiao", "cover", 1),
                entry("xiaohongshu", "cover", 1, 900, 1200),
                *[entry("wechat", "body", index) for index in range(1, 3)],
                *[entry("xiaohongshu", "card", index, 900, 1200) for index in range(1, 5)],
            ]
            exception = {"type": "toutiao-no-body-images", "humanReviewRequired": True, "approvedBy": "", "approvedAt": ""}
            manifest = {"images": images, "exceptions": [exception]}
            self.assertTrue(any("Toutiao requires" in error for error in validate_platform_rules(package, manifest)))
            exception.update(approvedBy="editor", approvedAt="2026-07-28T12:00:00+08:00")
            self.assertEqual(validate_platform_rules(package, manifest), [])


if __name__ == "__main__":
    unittest.main()
