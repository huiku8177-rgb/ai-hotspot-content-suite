import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]


class PlatformImageHandoffContractTests(unittest.TestCase):
    def test_toutiao_and_xiaohongshu_require_manifest_order_and_evidence(self) -> None:
        files = (
            REPOSITORY / "skills" / "toutiao-ops" / "SKILL.md",
            REPOSITORY / "skills" / "toutiao-ops" / "references" / "publishing.md",
            REPOSITORY / "skills" / "xiaohongshu-ops" / "SKILL.md",
            REPOSITORY / "skills" / "xiaohongshu-ops" / "references" / "publishing.md",
        )
        for path in files:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIn("image-manifest.json", text)
                self.assertIn("publication-evidence.json", text)
                self.assertIn("图片顺序", text)


if __name__ == "__main__":
    unittest.main()
