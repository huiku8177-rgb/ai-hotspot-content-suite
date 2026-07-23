import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
PUBLISH_SKILL = REPOSITORY / "skills" / "publish-hotspot-content"
TOUTIAO_SKILL = REPOSITORY / "skills" / "toutiao-ops"


class ToutiaoContentPolicyTests(unittest.TestCase):
    def test_aihot_is_primary_material_pool(self) -> None:
        workflow = (PUBLISH_SKILL / "SKILL.md").read_text(encoding="utf-8")
        selection = (PUBLISH_SKILL / "references" / "topic-selection.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("AI HOT 为默认主素材池", workflow)
        self.assertIn("AI HOT 80%", workflow)
        self.assertIn("8 个来自 `$aihot`", selection)
        self.assertIn("摘要只用于发现与理解", selection)

    def test_toutiao_writing_uses_evidence_backed_high_reach_patterns(self) -> None:
        package_writing = (
            PUBLISH_SKILL / "references" / "toutiao-writing.md"
        ).read_text(encoding="utf-8")
        operations_writing = (
            TOUTIAO_SKILL / "references" / "writing.md"
        ).read_text(encoding="utf-8")

        for content in (package_writing, operations_writing):
            self.assertIn("高传播样本", content)
            self.assertIn("结构指纹", content)
            self.assertIn("不复制原句", content)
            self.assertIn("爆款格式", content)

    def test_toutiao_defaults_to_personal_opinion_declaration(self) -> None:
        handoff = (
            PUBLISH_SKILL / "references" / "platform-handoff.md"
        ).read_text(encoding="utf-8")
        publishing = (
            TOUTIAO_SKILL / "references" / "publishing.md"
        ).read_text(encoding="utf-8")

        self.assertIn("个人观点，仅供参考", handoff)
        self.assertIn("不要默认选择“引用AI”", handoff)
        self.assertIn("个人观点，仅供参考", publishing)
        self.assertIn("不要选择“引用AI”", publishing)
        self.assertIn("平台实时规则明确要求", publishing)


if __name__ == "__main__":
    unittest.main()
