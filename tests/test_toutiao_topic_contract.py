import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPOSITORY / "skills" / "publish-hotspot-content"


class ToutiaoTopicContractTests(unittest.TestCase):
    def test_native_topics_are_identified_and_web_links_are_distinguished(self) -> None:
        handoff = (SKILL_ROOT / "references" / "platform-handoff.md").read_text(
            encoding="utf-8"
        )
        writing = (SKILL_ROOT / "references" / "toutiao-writing.md").read_text(
            encoding="utf-8"
        )
        operations = (
            REPOSITORY / "skills" / "toutiao-ops" / "references" / "publishing.md"
        ).read_text(encoding="utf-8")

        combined = handoff + "\n" + writing
        self.assertIn("原生话题", combined)
        self.assertIn("纯文本标签", combined)
        self.assertIn("data-concern-id", combined)
        self.assertIn("App 深链", combined)
        self.assertIn("网页端", combined)
        self.assertIn("href", combined)
        self.assertIn("验收失败", combined)
        self.assertIn("data-concern-id", operations)
        self.assertIn("sslocal://concern", operations)
        self.assertIn("不能重复新发一篇", operations)


if __name__ == "__main__":
    unittest.main()
