import hashlib
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
PUBLISH_SKILL = REPOSITORY / "skills" / "publish-hotspot-content"
HUMANIZER_SKILL = REPOSITORY / "skills" / "humanizer" / "SKILL.md"
EXPECTED_HUMANIZER_BLOB = "0a402758572f7e016130f9554578c7bbb64f58b0"


def read_or_empty(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def git_blob_sha(content: bytes) -> str:
    header = f"blob {len(content)}\0".encode("ascii")
    return hashlib.sha1(header + content).hexdigest()


class HumanizerWorkflowContractTests(unittest.TestCase):
    def test_creates_validated_evidence_before_rendering_research(self) -> None:
        workflow = read_or_empty(PUBLISH_SKILL / "SKILL.md")
        output_contract = read_or_empty(
            PUBLISH_SKILL / "references" / "output-contract.md"
        )
        required_steps = (
            "先创建并验证规范 `evidence.json`",
            "再从该账本渲染 `research.md`",
        )

        for document in (workflow, output_contract):
            with self.subTest(document=document[:20]):
                for step in required_steps:
                    self.assertIn(step, document)
                offsets = [document.index(step) for step in required_steps]
                self.assertEqual(offsets, sorted(offsets))
                self.assertNotIn("`research.md` 是唯一事实底稿", document)
                self.assertNotIn("固化唯一事实底稿", document)

    def test_routes_only_toutiao_between_native_drafting_and_images(self) -> None:
        workflow = read_or_empty(PUBLISH_SKILL / "SKILL.md")

        self.assertIn("REQUIRED SUB-SKILL", workflow)
        self.assertIn("$humanizer", workflow)
        self.assertLess(workflow.index("原生改写三平台稿"), workflow.index("$humanizer"))
        self.assertLess(workflow.index("$humanizer"), workflow.index("生成并嵌入图片"))
        self.assertIn("### 5. 今日头条人味润色与事实复检", workflow)
        self.assertIn("[头条人味适配](references/toutiao-humanization.md)", workflow)

        wechat_line = next(
            line for line in workflow.splitlines() if line.startswith("- 微信：")
        )
        xiaohongshu_line = next(
            line for line in workflow.splitlines() if line.startswith("- 小红书：")
        )
        self.assertNotIn("$humanizer", wechat_line)
        self.assertNotIn("$humanizer", xiaohongshu_line)

    def test_adapter_preserves_evidence_and_platform_contracts(self) -> None:
        adapter = read_or_empty(
            PUBLISH_SKILL / "references" / "toutiao-humanization.md"
        )
        required_order = [
            "快照标题、二级标题、链接、证据追踪注释和允许使用的事实",
            "以 Embedded 模式调用 `$humanizer`",
            "审计改写后仍然明显的 AI 模式",
            "逐项对照 Fxxx/Qxxx 复核每个事实主张",
            "恢复受保护的元数据",
            "重新运行内容包验证",
        ]

        self.assertIn(
            "事实底稿 > 今日头条平台契约 > 用户文风 > Humanizer", adapter
        )
        self.assertIn("Embedded", adapter)
        self.assertIn("微信和小红书不调用", adapter)
        self.assertIn("不得修改 `evidence.json` 或 `research.md`", adapter)
        self.assertIn("信息型列表", adapter)
        self.assertIn("4—6 个二级标题", adapter)
        self.assertIn("原生话题候选", adapter)
        self.assertIn("必要的短强调", adapter)
        self.assertIn("用户文风", adapter)
        self.assertIn("不得编造第一人称经历", adapter)
        self.assertIn("任何新增事实都视为改写失败", adapter)

        offsets = [adapter.index(item) for item in required_order]
        self.assertEqual(offsets, sorted(offsets))

    def test_toutiao_writing_delegates_humanization_to_adapter(self) -> None:
        writing = read_or_empty(PUBLISH_SKILL / "references" / "toutiao-writing.md")

        self.assertIn("[头条人味适配](toutiao-humanization.md)", writing)
        self.assertIn("结构有效且证据追踪完整", writing)
        self.assertIn("不得直接改写事实底稿", writing)

    def test_vendored_humanizer_matches_verified_upstream_blob(self) -> None:
        humanizer_bytes = (
            HUMANIZER_SKILL.read_bytes() if HUMANIZER_SKILL.exists() else b""
        )
        humanizer = humanizer_bytes.decode("utf-8")
        canonical_bytes = humanizer_bytes.replace(b"\r\n", b"\n")

        self.assertIn('version: "2.9.1"', humanizer)
        self.assertIn("license: MIT", humanizer)
        self.assertEqual(git_blob_sha(canonical_bytes), EXPECTED_HUMANIZER_BLOB)


if __name__ == "__main__":
    unittest.main()
