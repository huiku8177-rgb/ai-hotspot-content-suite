import json
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
UPSTREAM_COMMIT = "523374dee72d67c7b2b5f858ea0094ffda49c3ac"
HUMANIZER_MIT_LICENSE = """MIT License

Copyright (c) 2025 Siqi Chen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""


class UpstreamAttributionTests(unittest.TestCase):
    def test_records_generic_image_provider_mcp(self) -> None:
        payload = json.loads(
            (REPOSITORY / "upstreams.json").read_text(encoding="utf-8")
        )
        mcp = payload["tools"]["generic-image-provider-mcp"]
        self.assertEqual(
            mcp["repository"],
            "https://github.com/huiku8177-rgb/generic-image-provider-mcp",
        )
        self.assertEqual(mcp["version"], "1.0.3")
        self.assertRegex(mcp["upstreamCommit"], r"^[0-9a-f]{40}$")
        self.assertEqual(mcp["license"], "MIT")

    def test_humanizer_upstream_record_is_complete(self) -> None:
        upstreams = json.loads((REPOSITORY / "upstreams.json").read_text(encoding="utf-8"))

        humanizer = upstreams["skills"]["humanizer"]
        self.assertEqual(humanizer["type"], "vendored-unmodified")
        self.assertEqual(
            humanizer["repository"], "https://github.com/blader/humanizer.git"
        )
        self.assertEqual(humanizer["license"], "MIT")
        self.assertEqual(humanizer["upstreamCommit"], UPSTREAM_COMMIT)
        self.assertEqual(humanizer["path"], "SKILL.md")
        self.assertEqual(humanizer["version"], "2.9.1")
        self.assertEqual(humanizer["vendoredPath"], "skills/humanizer")
        self.assertEqual(humanizer["upstreamBlob"], "0a402758572f7e016130f9554578c7bbb64f58b0")

    def test_aihot_upstream_record_tracks_80_percent_discovery_allocation(self) -> None:
        upstreams = json.loads((REPOSITORY / "upstreams.json").read_text(encoding="utf-8"))

        self.assertEqual(
            upstreams["skills"]["aihot"]["localChanges"],
            "Used as the 80% AI-first discovery channel and independently fact-checked before publication.",
        )

    def test_humanizer_notice_reproduces_mit_attribution(self) -> None:
        notices = (REPOSITORY / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")

        self.assertIn("https://github.com/blader/humanizer", notices)
        self.assertIn(HUMANIZER_MIT_LICENSE, notices)

    def test_readme_acknowledges_humanizer_as_sixth_skill(self) -> None:
        readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
        skills_section = readme.split("## 包含的 Skills", 1)[1].split("## 工作流", 1)[0]
        skills = [line for line in skills_section.splitlines() if line.startswith("- `")]

        self.assertIn("80%，综合热点占 20%", readme)
        self.assertEqual(len(skills), 6)
        self.assertTrue(skills[5].startswith("- `humanizer`："))
        self.assertIn(
            "生成机器可读的唯一事实账本 `evidence.json`，并渲染人类可读研究报告 `research.md`。",
            readme,
        )
        self.assertIn("Humanizer 只润色今日头条稿。", readme)
        self.assertIn(
            "发布适配器只从 `toutiao.md` 派生干净正文，移除内部事实 ID、HTML 注释和原始链接清单，不上传 `evidence.json` 或 `research.md`。",
            readme,
        )

    def test_plugin_releases_manifest_workflow_as_v030(self) -> None:
        plugin = json.loads(
            (REPOSITORY / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
        )

        self.assertEqual(plugin["version"], "0.3.0")
        self.assertIn("humanizer", plugin["keywords"])
        self.assertIn("fact-checking", plugin["keywords"])

    def test_design_keeps_evidence_canonical_and_publish_output_clean(self) -> None:
        design = (
            REPOSITORY
            / "docs"
            / "superpowers"
            / "specs"
            / "2026-07-23-toutiao-humanizer-integration-design.md"
        ).read_text(encoding="utf-8")

        self.assertIn("`evidence.json` 是机器可读的唯一事实账本", design)
        self.assertIn("不是独立的机器可读事实来源", design)
        self.assertIn("Humanizer 只处理 `toutiao.md`", design)
        self.assertIn("从 `toutiao.md` 派生干净正文", design)


if __name__ == "__main__":
    unittest.main()
