import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
VALIDATOR = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts" / "validate_package.py"


def make_package(root: Path, *, toutiao_chars: int = 2700, headings: int = 4, images: int = 3) -> None:
    (root / "images").mkdir(parents=True)
    (root / "research.md").write_text("# 研究底稿\n\n已核验事实。", encoding="utf-8")
    (root / "wechat.md").write_text("# 微信标题\n\n" + "微" * 3600, encoding="utf-8")
    body = ["# 头条标题", "", "开场" + "头" * max(0, toutiao_chars - 20)]
    for index in range(headings):
        body.extend(["", f"## 小节{index + 1}", "", "事实与判断。"])
        if index < images:
            image_name = f"toutiao-body-{index + 1:02d}.png"
            body.extend(["", f"![说明图{index + 1}](images/{image_name})"])
            (root / "images" / image_name).write_bytes(b"png")
    (root / "toutiao.md").write_text("\n".join(body), encoding="utf-8")
    (root / "xiaohongshu.md").write_text("# 小红书标题\n\n正文与图片卡文案。", encoding="utf-8")
    (root / "publish-status.md").write_text("# 发布状态\n\nnot_requested", encoding="utf-8")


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
            self.assertIn("3—5", result.stdout)

    def test_rejects_wrong_heading_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            make_package(package, headings=3, images=3)
            result = self.run_validator(package)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("4—6", result.stdout)


if __name__ == "__main__":
    unittest.main()
