import json
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
UPSTREAM_COMMIT = "523374dee72d67c7b2b5f858ea0094ffda49c3ac"


class UpstreamAttributionTests(unittest.TestCase):
    def test_humanizer_upstream_record_is_complete(self) -> None:
        upstreams = json.loads((REPOSITORY / "upstreams.json").read_text(encoding="utf-8"))

        humanizer = upstreams["skills"]["humanizer"]
        self.assertEqual(humanizer["type"], "vendored-unmodified")
        self.assertEqual(humanizer["license"], "MIT")
        self.assertEqual(humanizer["upstreamCommit"], UPSTREAM_COMMIT)
        self.assertEqual(humanizer["path"], "SKILL.md")
        self.assertEqual(humanizer["version"], "2.9.1")
        self.assertEqual(humanizer["vendoredPath"], "skills/humanizer")
        self.assertEqual(humanizer["upstreamBlob"], "0a402758572f7e016130f9554578c7bbb64f58b0")

    def test_humanizer_notice_reproduces_mit_attribution(self) -> None:
        notices = (REPOSITORY / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")

        self.assertIn("https://github.com/blader/humanizer", notices)
        self.assertIn("Copyright (c) 2025 Siqi Chen", notices)
        self.assertIn(
            "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
            "of this software and associated documentation files (the \"Software\"), to deal\n"
            "in the Software without restriction, including without limitation the rights\n"
            "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell\n"
            "copies of the Software, and to permit persons to whom the Software is\n"
            "furnished to do so, subject to the following conditions:",
            notices,
        )

    def test_readme_acknowledges_humanizer_as_sixth_skill(self) -> None:
        readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")

        self.assertIn("80%，综合热点占 20%", readme)
        self.assertIn("- `humanizer`：", readme)
        self.assertIn("Humanizer", readme)
        self.assertIn("`evidence.json`", readme)
        self.assertIn("干净正文", readme)

    def test_plugin_releases_humanizer_workflow_as_v020(self) -> None:
        plugin = json.loads(
            (REPOSITORY / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8")
        )

        self.assertEqual(plugin["version"], "0.2.0")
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
