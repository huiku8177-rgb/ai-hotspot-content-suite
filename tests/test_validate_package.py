import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
VALIDATOR = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts" / "validate_package.py"
SCRIPTS = VALIDATOR.parent
sys.path.insert(0, str(SCRIPTS))

from render_research import render_research
from image_contract import paragraph_sha256
from tests.image_package_factory import refresh_artifact, write_png
from tests.test_evidence_contract import valid_evidence
from validate_package import visible_length


def image_entry(
    package: Path,
    *,
    platform: str,
    kind: str,
    number: int,
    alt: str,
    anchor: dict[str, object] | None = None,
    ordinal: int | None = None,
) -> dict[str, object]:
    image_id = f"{platform}-{kind}-{number:02d}"
    relative = f"images/{platform}/{image_id}.png"
    is_xiaohongshu = platform == "xiaohongshu"
    write_png(
        package / relative,
        3 if is_xiaohongshu else 2,
        4 if is_xiaohongshu else 1,
    )
    entry: dict[str, object] = {
        "id": image_id,
        "platform": platform,
        "kind": kind,
        "file": relative,
        "role": f"{platform} {kind}",
        "alt": alt,
        "prompt": f"editorial illustration for {platform} {kind}",
        "targetSize": {
            "width": 900,
            "height": 1200 if is_xiaohongshu else 500,
        },
        "status": "verified",
    }
    if anchor is not None:
        entry["anchor"] = anchor
    if ordinal is not None:
        entry["ordinal"] = ordinal
    refresh_artifact(entry, package)
    return entry


def make_package(
    root: Path,
    *,
    toutiao_chars: int = 2700,
    headings: int = 4,
    images: int = 3,
    include_traces: bool = True,
) -> None:
    (root / "images").mkdir(parents=True)
    evidence = valid_evidence()
    (root / "evidence.json").write_text(
        json.dumps(evidence, ensure_ascii=False), encoding="utf-8"
    )
    (root / "research.md").write_text(render_research(evidence), encoding="utf-8")
    manifest: dict[str, object] = {
        "schemaVersion": 1,
        "topicSlug": "validation-test",
        "visualTheme": {
            "style": "editorial technology illustration",
            "palette": ["#111827", "#2563EB"],
            "avoid": ["logos", "watermarks"],
        },
        "generator": {
            "repository": "https://github.com/huiku8177-rgb/generic-image-provider-mcp",
            "version": "1.0.3",
            "commit": "a" * 40,
        },
        "images": [],
        "exceptions": [],
    }
    entries = manifest["images"]
    assert isinstance(entries, list)

    entries.append(image_entry(
        root, platform="wechat", kind="cover", number=1, alt="微信封面"
    ))
    wechat = ["# 微信标题", "", "微" * 3600]
    for index in range(2):
        paragraph = f"微信配图段落{index + 1}"
        section_id = f"wechat-section-{index + 1}"
        entry = image_entry(
            root,
            platform="wechat",
            kind="body",
            number=index + 1,
            alt=f"微信说明图{index + 1}",
            anchor={
                "sectionId": section_id,
                "afterParagraph": 1,
                "textSha256": paragraph_sha256(paragraph),
            },
        )
        entries.append(entry)
        wechat.extend([
            "",
            f"## 微信小节{index + 1} {{#{section_id}}}",
            "",
            paragraph,
            "",
            f"![{entry['alt']}]({entry['file']})",
        ])
    (root / "wechat.md").write_text("\n".join(wechat), encoding="utf-8")

    entries.append(image_entry(
        root, platform="toutiao", kind="cover", number=1, alt="头条封面"
    ))
    body = ["# 头条标题", "", "开场" + "头" * max(0, toutiao_chars - 20)]
    for index in range(headings):
        paragraph = f"事实与判断{index + 1}"
        section_id = f"toutiao-section-{index + 1}"
        body.extend(["", f"## 头条小节{index + 1} {{#{section_id}}}", "", paragraph])
        if include_traces:
            body.extend(["", "<!-- evidence: F001 -->"])
        if index < images:
            entry = image_entry(
                root,
                platform="toutiao",
                kind="body",
                number=index + 1,
                alt=f"头条说明图{index + 1}",
                anchor={
                    "sectionId": section_id,
                    "afterParagraph": 1,
                    "textSha256": paragraph_sha256(paragraph),
                },
            )
            entries.append(entry)
            body.extend(["", f"![{entry['alt']}]({entry['file']})"])
    (root / "toutiao.md").write_text("\n".join(body), encoding="utf-8")

    entries.append(image_entry(
        root, platform="xiaohongshu", kind="cover", number=1, alt="小红书封面"
    ))
    xiaohongshu = ["# 小红书标题", "", "正文与图片卡文案。"]
    for index in range(4):
        entry = image_entry(
            root,
            platform="xiaohongshu",
            kind="card",
            number=index + 1,
            alt=f"小红书卡片{index + 1}",
            ordinal=index + 1,
        )
        entries.append(entry)
        xiaohongshu.extend(["", f"![{entry['alt']}]({entry['file']})"])
    (root / "xiaohongshu.md").write_text("\n".join(xiaohongshu), encoding="utf-8")
    (root / "image-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    publication_evidence = {
        "schemaVersion": 1,
        "platforms": {
            platform: {
                "status": "not_requested",
                "contentId": None,
                "publicUrl": None,
                "publishedAt": None,
                "declaration": "个人观点，仅供参考" if platform == "toutiao" else None,
                "images": [],
            }
            for platform in ("wechat", "toutiao", "xiaohongshu")
        },
    }
    (root / "publication-evidence.json").write_text(
        json.dumps(publication_evidence, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (root / "publish-status.md").write_text(
        "# 发布状态\n\nnot_requested", encoding="utf-8"
    )


def replace_first_image_reference(package: Path, replacement: str) -> None:
    toutiao_path = package / "toutiao.md"
    toutiao = toutiao_path.read_text(encoding="utf-8")
    toutiao = re.sub(
        r"!\[头条说明图1\]\([^)]+\)",
        lambda _: f"![头条说明图1]({replacement})",
        toutiao,
        count=1,
    )
    toutiao_path.write_text(toutiao, encoding="utf-8")


class PackageValidationTests(unittest.TestCase):
    def run_validator(self, package: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(VALIDATOR), str(package)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    def test_accepts_valid_toutiao_structure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            result = self.run_validator(package)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_short_toutiao_body(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, toutiao_chars=1000)
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("1800", result.stdout)

    def test_rejects_missing_body_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, images=2)
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Toutiao requires 3 to 5 body images", result.stdout)

    def test_rejects_parent_traversal_image_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temporary = Path(tmp)
            package = temporary / "package"
            package.mkdir()
            make_package(package)
            (temporary / "outside.png").write_bytes(b"png")
            replace_first_image_reference(package, "../outside.png")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("undeclared Markdown image", result.stdout)

    def test_rejects_absolute_drive_and_unc_image_references(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temporary = Path(tmp)
            outside = temporary / "outside.png"
            outside.write_bytes(b"png")
            references = (outside.resolve().as_posix(), r"\\server\share\outside.png")

            for reference in references:
                with self.subTest(reference=reference):
                    package = temporary / f"package-{len(reference)}"
                    package.mkdir()
                    make_package(package)
                    replace_first_image_reference(package, reference)

                    result = self.run_validator(package)

                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("undeclared Markdown image", result.stdout)

    def test_rejects_symlink_image_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            temporary = Path(tmp)
            package = temporary / "package"
            package.mkdir()
            make_package(package)
            outside = temporary / "outside.png"
            outside.write_bytes(b"png")
            link = package / "images" / "escape.png"
            try:
                link.symlink_to(outside)
            except OSError as error:
                self.skipTest(f"symlinks unavailable: {error}")
            replace_first_image_reference(package, "images/escape.png")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("undeclared Markdown image", result.stdout)

    def test_rejects_wrong_heading_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, headings=3, images=3)
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("4—6", result.stdout)


    def test_rejects_missing_evidence_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            (package / "evidence.json").unlink()
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("evidence.json", result.stdout)

    def test_rejects_invalid_utf8_evidence_json_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            (package / "evidence.json").write_bytes(b"\xff\xfeinvalid")
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("FAIL evidence.json", result.stdout)
            self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_rejects_invalid_utf8_required_markdown_without_traceback(self) -> None:
        markdown_files = (
            "research.md",
            "wechat.md",
            "toutiao.md",
            "xiaohongshu.md",
            "publish-status.md",
        )
        for name in markdown_files:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                package = Path(tmp)
                make_package(package)
                (package / name).write_bytes(b"\xff\xfeinvalid")

                result = self.run_validator(package)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(f"FAIL {name}", result.stdout)
                self.assertNotIn("Traceback", result.stdout + result.stderr)

    def test_rejects_unknown_toutiao_evidence_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            toutiao = (package / "toutiao.md").read_text(encoding="utf-8")
            (package / "toutiao.md").write_text(
                toutiao.replace("F001", "F999", 1), encoding="utf-8"
            )
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("F999", result.stdout)

    def test_rejects_toutiao_section_without_evidence_trace(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, include_traces=False)
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("evidence", result.stdout)

    def test_rejects_evidence_trace_outside_a_toutiao_section(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            toutiao = (package / "toutiao.md").read_text(encoding="utf-8")
            (package / "toutiao.md").write_text(
                toutiao.replace("\n\n", "\n\n<!-- evidence: F001 -->\n\n", 1),
                encoding="utf-8",
            )
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("outside", result.stdout)

    def test_rejects_invalid_evidence_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            evidence = json.loads((package / "evidence.json").read_text(encoding="utf-8"))
            evidence["facts"][0]["primarySourceId"] = "S999"
            (package / "evidence.json").write_text(
                json.dumps(evidence, ensure_ascii=False), encoding="utf-8"
            )
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("evidence.json", result.stdout)

    def test_rejects_research_report_that_does_not_match_rendered_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            (package / "research.md").write_text("manually edited", encoding="utf-8")
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("research.md", result.stdout)

    def test_accepts_internal_trace_comments_without_counting_them_as_visible_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            toutiao = (package / "toutiao.md").read_text(encoding="utf-8")
            without_comments = re.sub(r"<!--[\s\S]*?-->", "", toutiao)
            self.assertEqual(visible_length(toutiao), visible_length(without_comments))
            result = self.run_validator(package)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_fenced_headings_comments_and_images_do_not_satisfy_contracts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, headings=3, images=2)
            fake_image = package / "images" / "fake.png"
            fake_image.write_bytes(b"png")
            toutiao_path = package / "toutiao.md"
            toutiao = toutiao_path.read_text(encoding="utf-8")
            toutiao += (
                "\n\n```markdown\n"
                "## 围栏内伪小节\n\n"
                "<!-- evidence: F001 -->\n\n"
                "![围栏内伪图片](images/fake.png)\n"
                "```\n"
            )
            toutiao_path.write_text(toutiao, encoding="utf-8")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("4—6", result.stdout)
            self.assertIn("Toutiao requires 3 to 5 body images", result.stdout)

    def test_rejects_package_with_only_a_fenced_h1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            toutiao_path = package / "toutiao.md"
            toutiao = toutiao_path.read_text(encoding="utf-8")
            toutiao = toutiao.replace(
                "# 头条标题",
                "```markdown\n# 围栏内伪标题\n```",
                1,
            )
            toutiao_path.write_text(toutiao, encoding="utf-8")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("缺少一级标题", result.stdout)

    def test_html_comment_image_does_not_satisfy_image_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, images=2)
            (package / "images" / "comment-only.png").write_bytes(b"png")
            toutiao_path = package / "toutiao.md"
            toutiao = toutiao_path.read_text(encoding="utf-8")
            toutiao += "\n\n<!-- ![注释内伪图片](images/comment-only.png) -->\n"
            toutiao_path.write_text(toutiao, encoding="utf-8")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Toutiao requires 3 to 5 body images", result.stdout)

    def test_list_nested_fenced_image_does_not_satisfy_image_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, images=2)
            (package / "images" / "list-fence-only.png").write_bytes(b"png")
            toutiao_path = package / "toutiao.md"
            toutiao = toutiao_path.read_text(encoding="utf-8")
            toutiao += (
                "\n\n- ```markdown\n"
                "  ![列表围栏内伪图片](images/list-fence-only.png)\n"
                "  ```\n"
            )
            toutiao_path.write_text(toutiao, encoding="utf-8")

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Toutiao requires 3 to 5 body images", result.stdout)

    def test_rejects_missing_image_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            (package / "image-manifest.json").unlink()

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("image-manifest.json", result.stdout)

    def test_rejects_missing_publication_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            (package / "publication-evidence.json").unlink()

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("publication-evidence.json", result.stdout)

    def test_rejects_manifest_markdown_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package)
            replace_first_image_reference(
                package, "images/toutiao/toutiao-body-02.png"
            )

            result = self.run_validator(package)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("image contract", result.stdout)
            self.assertIn("image order mismatch", result.stdout)


if __name__ == "__main__":
    unittest.main()
