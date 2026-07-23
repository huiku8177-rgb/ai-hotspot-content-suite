import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evidence_contract import validate_evidence
from render_research import render_research
from tests.test_evidence_contract import valid_evidence


class RenderResearchTests(unittest.TestCase):
    def test_renders_a_complete_deterministic_research_report(self) -> None:
        evidence = valid_evidence()
        evidence["sources"] = list(reversed(evidence["sources"]))  # type: ignore[index]
        evidence["quotes"] = [{"id": "Q002", "text": "引用 | 内容", "sourceId": "S001"}]
        evidence["inferences"] = [{"id": "I002", "claim": "推断", "factIds": ["F001"]}]
        evidence["uncertainties"] = [{"id": "U002", "description": "待确认", "risk": "low", "status": "open"}]
        errors, warnings = validate_evidence(evidence)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

        markdown = render_research(evidence)

        self.assertIn("# 研究底稿", markdown)
        self.assertIn("信息截止时间：2026-07-23T09:00:00+08:00", markdown)
        self.assertIn("| F001 | 官方在指定时间发布事件 |", markdown)
        self.assertIn("S001", markdown)
        self.assertIn("## 引语", markdown)
        self.assertIn("## 推断与依据", markdown)
        self.assertIn("## 不确定信息和风险", markdown)
        self.assertIn("## 三平台改写方向", markdown)
        self.assertIn("引用 \\| 内容", markdown)
        source_directory = markdown.split("### 来源目录", 1)[1]
        self.assertLess(source_directory.index("S001"), source_directory.index("S002"))

    def test_cli_rejects_invalid_evidence_without_writing_output(self) -> None:
        evidence = copy.deepcopy(valid_evidence())
        evidence["facts"][0]["primarySourceId"] = "S999"  # type: ignore[index]
        with tempfile.TemporaryDirectory() as directory:
            temporary = Path(directory)
            source = temporary / "evidence.json"
            target = temporary / "research.md"
            source.write_text(__import__("json").dumps(evidence), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "render_research.py"), str(source), str(target)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stdout)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
