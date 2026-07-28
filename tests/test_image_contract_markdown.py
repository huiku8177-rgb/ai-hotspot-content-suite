import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import extract_public_images, paragraph_sha256, validate_documents


def body_entry(platform: str, number: int, text: str):
    return {
        "id": f"{platform}-body-{number:02d}",
        "platform": platform,
        "kind": "body",
        "file": f"images/{platform}/{platform}-body-{number:02d}.png",
        "alt": f"{platform} body {number}",
        "anchor": {"sectionId": "impact", "afterParagraph": number, "textSha256": paragraph_sha256(text)},
    }


class ImageMarkdownTests(unittest.TestCase):
    def test_fences_and_comments_are_not_public_images(self):
        markdown = """## 影响 {#impact}

第一段。

```markdown
![fake](images/toutiao/fake.png)
```
<!-- ![hidden](images/toutiao/hidden.png) -->
![real](images/toutiao/real.png)
"""
        images = extract_public_images(markdown)
        self.assertEqual([(image.alt, image.path) for image in images], [("real", "images/toutiao/real.png")])

    def test_list_nested_fence_is_not_a_public_image(self):
        markdown = """- ```markdown
  ![fake](images/toutiao/fake.png)
  ```
"""
        self.assertEqual(extract_public_images(markdown), [])

    def test_validates_anchor_alt_path_and_order(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            for platform in ("wechat", "xiaohongshu"):
                (package / f"{platform}.md").write_text("# title\n", encoding="utf-8")
            paragraphs = ("第一段。", "第二段。")
            entries = [body_entry("toutiao", index, text) for index, text in enumerate(paragraphs, 1)]
            markdown = (
                "## 影响 {#impact}\n\n第一段。\n\n"
                "![toutiao body 1](images/toutiao/toutiao-body-01.png)\n\n"
                "第二段。\n\n![toutiao body 2](images/toutiao/toutiao-body-02.png)\n"
            )
            (package / "toutiao.md").write_text(markdown, encoding="utf-8")
            manifest = {"images": entries}
            self.assertEqual(validate_documents(package, manifest), [])
            (package / "toutiao.md").write_text(markdown.replace("第一段。", "改过的第一段。"), encoding="utf-8")
            self.assertTrue(any("anchor mismatch" in error for error in validate_documents(package, manifest)))

    def test_rejects_remote_duplicate_and_reordered_images(self):
        with tempfile.TemporaryDirectory() as temporary:
            package = Path(temporary)
            for platform in ("wechat", "xiaohongshu"):
                (package / f"{platform}.md").write_text("# title\n", encoding="utf-8")
            entries = [body_entry("toutiao", 1, "第一段。"), body_entry("toutiao", 2, "第二段。")]
            (package / "toutiao.md").write_text(
                "## 影响 {#impact}\n\n第一段。\n\n"
                "![toutiao body 2](images/toutiao/toutiao-body-02.png)\n\n"
                "第二段。\n\n![toutiao body 1](images/toutiao/toutiao-body-01.png)\n"
                "![dup](images/toutiao/toutiao-body-01.png)\n"
                "![remote](https://example.com/a.png)\n",
                encoding="utf-8",
            )
            errors = validate_documents(package, {"images": entries})
            self.assertTrue(any("remote image" in error for error in errors))
            self.assertTrue(any("duplicate Markdown image" in error for error in errors))
            self.assertTrue(any("image order mismatch" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
