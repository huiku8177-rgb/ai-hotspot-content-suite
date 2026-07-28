import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPT = (
    REPOSITORY
    / "skills"
    / "publish-hotspot-content"
    / "scripts"
    / "prepare_publish_body.py"
)
sys.path.insert(0, str(SCRIPT.parent))

from prepare_publish_body import clean_publish_body


class PreparePublishBodyTests(unittest.TestCase):
    def test_preserves_manifest_bound_image_and_strips_section_marker(self) -> None:
        markdown = """# 标题

## 影响 {#impact}

这是锚定段落。

![解释竞争变化](images/toutiao/toutiao-body-01.png)

<!-- evidence: F001 -->
"""
        cleaned = clean_publish_body(markdown)
        self.assertIn("![解释竞争变化](images/toutiao/toutiao-body-01.png)", cleaned)
        self.assertIn("## 影响", cleaned)
        self.assertNotIn("{#impact}", cleaned)

    def test_removes_internal_metadata_and_preserves_public_markdown(self) -> None:
        markdown = """<!-- title-candidates: 人工智能改变世界 -->
# 人工智能

## 事实

根据公司公告，这项服务今天上线。[查看公告](https://example.com/notice)

#人工智能#

![配图](images/ai.png)

<!-- evidence: F001,Q001 -->

<!-- internal-sources:start -->
## 原始信源清单

- S001 https://internal.example/source
<!-- internal-sources:end -->
"""

        cleaned = clean_publish_body(markdown)

        self.assertNotIn("<!--", cleaned)
        self.assertNotRegex(cleaned, r"\b[FSQIU]\d{3}\b")
        self.assertNotIn("原始信源清单", cleaned)
        self.assertIn("根据公司公告", cleaned)
        self.assertIn("#人工智能#", cleaned)
        self.assertIn("## 事实", cleaned)
        self.assertIn("[查看公告](https://example.com/notice)", cleaned)
        self.assertIn("![配图](images/ai.png)", cleaned)

    def test_rejects_internal_id_that_remains_after_cleaning(self) -> None:
        with self.assertRaisesRegex(ValueError, r"S001"):
            clean_publish_body("# 标题\n\n正文误含 S001。")

    def test_rejects_internal_id_adjacent_to_chinese_characters(self) -> None:
        with self.assertRaisesRegex(ValueError, r"F001"):
            clean_publish_body("# 标题\n\n事实F001显示。")

    def test_rejects_unclosed_html_comment(self) -> None:
        with self.assertRaisesRegex(ValueError, r"HTML comment"):
            clean_publish_body("# 标题\n\n<!-- title-candidates: 内部候选")

    def test_rejects_orphan_html_comment_closing_marker(self) -> None:
        with self.assertRaisesRegex(ValueError, r"HTML comment"):
            clean_publish_body("# 标题\n\n公开正文 -->")

    def test_rejects_reversed_html_comment_markers(self) -> None:
        with self.assertRaisesRegex(ValueError, r"HTML comment"):
            clean_publish_body("# 标题\n\n-->公开正文<!--")

    def test_rejects_unmarked_internal_section_headings(self) -> None:
        for heading in ("原始信源清单", "证据账本", "研究底稿"):
            with self.subTest(heading=heading):
                with self.assertRaisesRegex(ValueError, heading):
                    clean_publish_body(f"# 标题\n\n## {heading}\n\n公开正文")

    def test_rejects_unbalanced_or_reversed_internal_source_markers(self) -> None:
        malformed_bodies = (
            "<!-- internal-sources:start -->\n\n公开正文",
            "公开正文\n\n<!-- internal-sources:end -->",
            "<!-- internal-sources:end -->\n\n公开正文\n\n<!-- internal-sources:start -->",
        )
        for markdown in malformed_bodies:
            with self.subTest(markdown=markdown):
                with self.assertRaisesRegex(ValueError, r"internal-sources"):
                    clean_publish_body(markdown)

    def test_rejects_pasted_evidence_ledger_json(self) -> None:
        markdown = '# 标题\n\n{"schemaVersion": 1, "sources": []}'

        with self.assertRaisesRegex(ValueError, r"evidence ledger JSON"):
            clean_publish_body(markdown)

    def test_preserves_three_blank_lines_and_collapses_four_or_more(self) -> None:
        cleaned = clean_publish_body("甲\n\n\n\n乙\n\n\n\n\n丙")

        self.assertIn("甲\n\n\n\n乙", cleaned)
        self.assertIn("乙\n\n\n丙", cleaned)
        self.assertNotIn("乙\n\n\n\n丙", cleaned)

    def test_cli_refuses_to_overwrite_source_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "toutiao.md"
            source.write_text("# 标题\n", encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(source), str(source)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("must differ", result.stderr)


if __name__ == "__main__":
    unittest.main()
