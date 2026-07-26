# Cross-platform Image Manifest Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade `ai-hotspot-content-suite` to v0.3.0 so WeChat, Toutiao, and Xiaohongshu images are planned, generated, embedded, validated, and publication-verified through one canonical `image-manifest.json`.

**Architecture:** A new standard-library-only `image_contract.py` module owns manifest schema, lifecycle, local artifact, platform-rule, Markdown-placement, and publication-evidence checks. `validate_package.py` delegates all image decisions to that module, while the workflow skill and platform handoff consume its validated order. The suite calls `generic-image-provider-mcp` v1.0.0 but contains no provider credentials or provider-specific request logic.

**Tech Stack:** Python 3.11+ standard library, `unittest`, JSON Schema as a checked-in contract document, Markdown files, Codex Skills

## Global Constraints

- Target `ai-hotspot-content-suite` v0.3.0 and require `generic-image-provider-mcp` v1.0.0.
- `image-manifest.json` is canonical; Markdown comments are readable derivatives only.
- Store only forward-slash package-relative image paths below `images/<platform>/`.
- Use lifecycle `planned → generated → embedded → verified → published` without skipped states.
- Require exactly one cover for each platform.
- Require two to four WeChat body images.
- Require Toutiao body images by visible CJK prose: under 1200 gives one to two, 1200–2499 gives two to three, and 2500 or more gives three to five.
- An image-free Toutiao exception requires a factual reason, `humanReviewRequired: true`, `approvedBy`, and `approvedAt`; otherwise automatic publication fails.
- Require one 3:4 Xiaohongshu cover and four to seven ordered 3:4 cards.
- Bind body images to paragraph number plus normalized-text SHA-256; bind Xiaohongshu cards to contiguous one-based ordinals.
- Reject missing, extra, duplicate, remote, absolute, traversal, reordered, dimension-drifted, byte-drifted, hash-drifted, or misplaced images.
- Ignore fenced-code and HTML-comment image syntax as public content.
- Humanizer must not modify research records, manifest fields, prompts, alt text, image paths, topic tags, or publication evidence.
- Publishing adapters may consume only a package that passes the shared validator.
- Tests must not call the image MCP, browsers, or live publishing platforms.

---

## File map

| File | Responsibility |
|---|---|
| `skills/publish-hotspot-content/assets/article-package-template/image-manifest.json` | Empty canonical manifest template |
| `skills/publish-hotspot-content/assets/article-package-template/publication-evidence.json` | Empty machine-readable publication result |
| `skills/publish-hotspot-content/references/image-manifest.schema.json` | Published schema for editors and external tools |
| `skills/publish-hotspot-content/scripts/image_contract.py` | Single executable image-contract implementation |
| `skills/publish-hotspot-content/scripts/validate_package.py` | Existing whole-package validator and image-contract entry point |
| `skills/publish-hotspot-content/scripts/prepare_publish_body.py` | Remove internal metadata without moving or deleting bound images |
| `skills/publish-hotspot-content/SKILL.md` | Manifest-first generation and publication workflow |
| `skills/publish-hotspot-content/references/image-strategy.md` | Platform visual planning rules |
| `skills/publish-hotspot-content/references/output-contract.md` | Required package files and state rules |
| `skills/publish-hotspot-content/references/platform-handoff.md` | Pre-publish validation and post-publish evidence |
| `tests/image_package_factory.py` | Reusable valid image package fixture builder |
| `tests/test_image_contract_schema.py` | Schema, IDs, paths, and lifecycle tests |
| `tests/test_image_contract_artifacts.py` | File signature, dimensions, bytes, and hash tests |
| `tests/test_image_contract_markdown.py` | Anchor, ordinal, mapping, code-fence, and ordering tests |
| `tests/test_image_contract_platforms.py` | WeChat, Toutiao, and Xiaohongshu count/aspect rules |
| `tests/test_publication_evidence.py` | Publication order and completion tests |
| `tests/test_validate_package.py` | Whole-package integration regression tests |
| `tests/test_prepare_publish_body.py` | Protected image preservation tests |
| `upstreams.json` | Audited generic MCP version and commit |
| `README.md` | v0.3.0 workflow and installation expectations |

### Task 1: Canonical schema, templates, and manifest loader

**Files:**

- Create: `skills/publish-hotspot-content/references/image-manifest.schema.json`
- Create: `skills/publish-hotspot-content/assets/article-package-template/image-manifest.json`
- Create: `skills/publish-hotspot-content/assets/article-package-template/publication-evidence.json`
- Create: `skills/publish-hotspot-content/scripts/image_contract.py`
- Create: `tests/image_package_factory.py`
- Create: `tests/test_image_contract_schema.py`

**Interfaces:**

- Produces: `ImageContractError(ValueError)`
- Produces: `load_manifest(path: Path) -> dict[str, object]`
- Produces: `validate_schema(manifest: dict[str, object]) -> list[str]`
- Produces: `normalize_paragraph(text: str) -> str`
- Produces: `paragraph_sha256(text: str) -> str`
- Produces: `make_valid_package(root: Path, platform_lengths: dict[str, int] | None = None) -> Path` for tests

- [ ] **Step 1: Add failing schema and template tests**

```python
# tests/test_image_contract_schema.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from image_contract import load_manifest, paragraph_sha256, validate_schema


def valid_manifest() -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "topicSlug": "openai-model-release",
        "visualTheme": {
            "style": "editorial technology illustration",
            "palette": ["#111827", "#2563EB", "#F9FAFB"],
            "avoid": ["provider logos", "fake interface text", "watermarks"],
        },
        "generator": None,
        "images": [
            {
                "id": "wechat-cover-01",
                "platform": "wechat",
                "kind": "cover",
                "file": "images/wechat/wechat-cover-01.png",
                "role": "Introduce the topic",
                "alt": "AI model release cover",
                "prompt": "Editorial technology cover",
                "targetSize": {"width": 900, "height": 500},
                "status": "planned",
            },
            {
                "id": "wechat-body-01",
                "platform": "wechat",
                "kind": "body",
                "file": "images/wechat/wechat-body-01.png",
                "anchor": {
                    "sectionId": "impact",
                    "afterParagraph": 1,
                    "textSha256": "0" * 64,
                },
                "role": "Explain the impact",
                "alt": "AI release impact",
                "prompt": "Editorial diagram of the release impact",
                "targetSize": {"width": 900, "height": 500},
                "status": "planned",
            },
        ],
        "exceptions": [],
    }


class ImageContractSchemaTests(unittest.TestCase):
    def test_loads_the_checked_in_template(self) -> None:
        path = REPOSITORY / "skills" / "publish-hotspot-content" / "assets" / "article-package-template" / "image-manifest.json"
        manifest = load_manifest(path)
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertEqual(manifest["images"], [])
        self.assertEqual(validate_schema(manifest), [])

    def test_rejects_duplicate_ids_and_remote_paths(self) -> None:
        manifest = valid_manifest()
        manifest["images"][1]["id"] = manifest["images"][0]["id"]
        manifest["images"][1]["file"] = "https://example.com/card.png"
        errors = validate_schema(manifest)
        self.assertTrue(any("duplicate image id" in error for error in errors))
        self.assertTrue(any("package-relative" in error for error in errors))

    def test_paragraph_hash_has_exact_normalization(self) -> None:
        self.assertEqual(
            paragraph_sha256("  AI\t模型\r\n今天  发布。  "),
            paragraph_sha256("AI 模型 今天 发布。"),
        )
```

- [ ] **Step 2: Run the test and verify the contract module is missing**

Run: `python -m unittest tests.test_image_contract_schema -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'image_contract'`.

- [ ] **Step 3: Add exact templates**

```json
{
  "schemaVersion": 1,
  "topicSlug": "new-topic",
  "visualTheme": {
    "style": "editorial technology illustration",
    "palette": ["#111827", "#2563EB", "#F9FAFB"],
    "avoid": ["provider logos", "fake interface text", "watermarks"]
  },
  "generator": null,
  "images": [],
  "exceptions": []
}
```

```json
{
  "schemaVersion": 1,
  "platforms": {
    "wechat": {
      "status": "not_requested",
      "contentId": null,
      "publicUrl": null,
      "publishedAt": null,
      "declaration": null,
      "images": []
    },
    "toutiao": {
      "status": "not_requested",
      "contentId": null,
      "publicUrl": null,
      "publishedAt": null,
      "declaration": "个人观点，仅供参考",
      "images": []
    },
    "xiaohongshu": {
      "status": "not_requested",
      "contentId": null,
      "publicUrl": null,
      "publishedAt": null,
      "declaration": null,
      "images": []
    }
  }
}
```

The article-package creation step must replace `new-topic`; whole-package validation treats that exact value as an unfilled template marker even though it is schema-valid.

- [ ] **Step 4: Publish a machine-readable schema**

The JSON Schema must use draft 2020-12, disallow unknown fields at the top level and image-entry level, define all five lifecycle values, and express:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://github.com/huiku8177-rgb/ai-hotspot-content-suite/blob/main/skills/publish-hotspot-content/references/image-manifest.schema.json",
  "title": "AI Hotspot Content Image Manifest",
  "type": "object",
  "required": ["schemaVersion", "topicSlug", "visualTheme", "generator", "images", "exceptions"],
  "properties": {
    "schemaVersion": { "const": 1 },
    "topicSlug": { "type": "string", "pattern": "^[a-z0-9-]{3,80}$" },
    "generator": {
      "oneOf": [
        { "type": "null" },
        {
          "type": "object",
          "required": ["repository", "version", "commit"],
          "properties": {
            "repository": { "const": "https://github.com/huiku8177-rgb/generic-image-provider-mcp" },
            "version": { "pattern": "^1\\.0\\.[0-9]+$" },
            "commit": { "pattern": "^[0-9a-f]{40}$" }
          },
          "additionalProperties": false
        }
      ]
    }
  },
  "additionalProperties": false
}
```

Complete `$defs.image`, `$defs.anchor`, `$defs.targetSize`, `$defs.visualTheme`, and `$defs.exception` with the field names and bounds from the design spec. Use conditional `if/then` clauses so body entries require `anchor`, card entries require `ordinal`, and cover entries permit neither.

- [ ] **Step 5: Implement the standard-library loader and manual validation**

```python
# skills/publish-hotspot-content/scripts/image_contract.py
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Literal

IMAGE_ID = re.compile(r"^(wechat|toutiao|xiaohongshu)-(cover|body|card)-\d{2}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
STATES = ("planned", "generated", "embedded", "verified", "published")
PLATFORMS = ("wechat", "toutiao", "xiaohongshu")
KINDS = ("cover", "body", "card")


class ImageContractError(ValueError):
    pass


def normalize_paragraph(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\r\n", "\n").strip())


def paragraph_sha256(text: str) -> str:
    return hashlib.sha256(normalize_paragraph(text).encode("utf-8")).hexdigest()


def load_manifest(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ImageContractError("image-manifest.json must contain one JSON object")
    return payload


def _safe_relative_image_path(value: object, platform: str) -> bool:
    if not isinstance(value, str):
        return False
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    return (
        "\\" not in value
        and not posix.is_absolute()
        and not windows.is_absolute()
        and not windows.drive
        and ".." not in posix.parts
        and posix.parts[:2] == ("images", platform)
        and posix.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
```

Implement `validate_schema` as an error accumulator. Check exact top-level keys, unique IDs/files, enum values, ID/platform/kind agreement, safe paths, field bounds, conditional anchor/ordinal rules, generator requirements by state, and artifact fields required from `generated` onward.

- [ ] **Step 6: Create the valid-package test builder**

`tests/image_package_factory.py` exposes:

- `write_png(path: Path, width: int = 1, height: int = 1) -> None`
- `image_entry(platform: str, kind: str, number: int, *, status: str = "planned") -> dict[str, object]`
- `make_valid_package(root: Path, *, toutiao_cjk: int = 2700) -> Path`
- `refresh_artifact(entry: dict[str, object], package: Path) -> None`

Construct PNG bytes with standard-library `struct` and `zlib`:

```python
def write_png(path: Path, width: int = 1, height: int = 1) -> None:
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(kind: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(kind + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)

    rows = b"".join(b"\x00" + (b"\x20\x40\x80" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
```

`image_entry` assigns the exact ID/path pattern, a 900×500 target for WeChat/Toutiao, a 900×1200 target for Xiaohongshu, an anchor for body entries, and an ordinal for card entries. `make_valid_package` creates one cover per platform, two WeChat body entries, three Toutiao body entries, and four Xiaohongshu cards; writes every PNG; inserts every non-cover entry once into its platform Markdown; refreshes bytes/hash/dimensions; sets each entry to `verified`; and records the generic MCP repository, version `1.0.0`, and a fixed 40-character test commit. It also creates valid `evidence.json`, rendered `research.md`, `publish-status.md`, and empty `publication-evidence.json` using existing repository helpers.

- [ ] **Step 7: Run the schema tests**

Run: `python -m unittest tests.test_image_contract_schema -v`

Expected: PASS for the template, duplicate/path rejection, normalization, lifecycle-field, and conditional-field cases.

- [ ] **Step 8: Commit**

```powershell
git add skills/publish-hotspot-content/references/image-manifest.schema.json skills/publish-hotspot-content/assets/article-package-template/image-manifest.json skills/publish-hotspot-content/assets/article-package-template/publication-evidence.json skills/publish-hotspot-content/scripts/image_contract.py tests/image_package_factory.py tests/test_image_contract_schema.py
git commit -m "feat: define canonical image manifest"
```

### Task 2: Local artifact verification and lifecycle transitions

**Files:**

- Modify: `skills/publish-hotspot-content/scripts/image_contract.py`
- Create: `tests/test_image_contract_artifacts.py`

**Interfaces:**

- Consumes: schema-valid manifest entries and package root
- Produces: `inspect_image(path: Path) -> ImageArtifact`
- `ImageArtifact`: frozen dataclass with `mime_type: str`, `width: int`, `height: int`, `bytes: int`, `sha256: str`
- Produces: `validate_artifacts(package: Path, manifest: dict[str, object]) -> list[str]`
- Produces: `advance_status(entry: dict[str, object], target: str) -> None`
- Produces: `reset_status(entry: dict[str, object], target: Literal["planned", "generated"]) -> None`

- [ ] **Step 1: Write failing artifact-drift and state tests**

```python
# tests/test_image_contract_artifacts.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from tests.image_package_factory import make_valid_package, refresh_artifact
from image_contract import (
    advance_status,
    load_manifest,
    reset_status,
    validate_artifacts,
)


class ImageArtifactTests(unittest.TestCase):
    def test_rejects_missing_hash_and_dimension_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            manifest["images"][0]["sha256"] = "0" * 64
            manifest["images"][1]["width"] += 1
            errors = validate_artifacts(package, manifest)
            self.assertTrue(any("sha256 mismatch" in error for error in errors))
            self.assertTrue(any("dimension mismatch" in error for error in errors))

    def test_rejects_a_symlink_escape(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            package = make_valid_package(root / "package")
            outside = root / "outside.png"
            outside.write_bytes((package / "images" / "wechat" / "wechat-cover-01.png").read_bytes())
            linked = package / "images" / "wechat" / "linked.png"
            try:
                linked.symlink_to(outside)
            except OSError as error:
                self.skipTest(str(error))
            manifest = load_manifest(package / "image-manifest.json")
            manifest["images"][0]["file"] = "images/wechat/linked.png"
            refresh_artifact(manifest["images"][0], package)
            self.assertTrue(any("escapes package" in error for error in validate_artifacts(package, manifest)))

    def test_state_transitions_cannot_skip(self) -> None:
        entry = {"status": "planned"}
        with self.assertRaisesRegex(ValueError, "planned to embedded"):
            advance_status(entry, "embedded")
        advance_status(entry, "generated")
        self.assertEqual(entry["status"], "generated")

    def test_reset_to_generated_preserves_artifact_and_reset_to_planned_clears_it(self) -> None:
        entry = {
            "status": "verified",
            "width": 900,
            "height": 500,
            "bytes": 42,
            "sha256": "a" * 64,
        }
        reset_status(entry, "generated")
        self.assertEqual(entry["status"], "generated")
        self.assertEqual(entry["sha256"], "a" * 64)
        reset_status(entry, "planned")
        self.assertEqual(entry, {"status": "planned"})
```

- [ ] **Step 2: Run the focused test and verify missing interfaces**

Run: `python -m unittest tests.test_image_contract_artifacts -v`

Expected: FAIL because `validate_artifacts` and `advance_status` are not defined.

- [ ] **Step 3: Implement image probing and artifact comparison**

Use a frozen dataclass:

```python
@dataclass(frozen=True)
class ImageArtifact:
    mime_type: str
    width: int
    height: int
    bytes: int
    sha256: str
```

`inspect_image` must parse:

- PNG signature and `IHDR` width/height;
- JPEG SOF0/SOF1/SOF2 segment dimensions;
- WebP `VP8X`, `VP8L`, or `VP8 ` dimensions.

Reject truncated, zero-sized, unsupported, or over-4096-dimension files. `validate_artifacts` resolves both package root and image path, calls `relative_to(package_root)` after resolution, requires a regular file, and compares all four recorded artifact fields.

- [ ] **Step 4: Implement exact lifecycle transitions**

```python
STATE_INDEX = {state: index for index, state in enumerate(STATES)}


def advance_status(entry: dict[str, object], target: str) -> None:
    current = entry.get("status")
    if current not in STATE_INDEX or target not in STATE_INDEX:
        raise ImageContractError("unknown image lifecycle state")
    if STATE_INDEX[target] != STATE_INDEX[current] + 1:
        raise ImageContractError(f"cannot advance image from {current} to {target}")
    entry["status"] = target


def reset_status(entry: dict[str, object], target: str) -> None:
    current = entry.get("status")
    if current not in STATE_INDEX or target not in {"planned", "generated"}:
        raise ImageContractError("invalid lifecycle reset")
    if target == "generated":
        if STATE_INDEX[current] < STATE_INDEX["embedded"]:
            raise ImageContractError(f"cannot reset image from {current} to generated")
        if any(field not in entry for field in ("width", "height", "bytes", "sha256")):
            raise ImageContractError("generated reset requires artifact metadata")
        entry["status"] = "generated"
        return
    for field in ("width", "height", "bytes", "sha256"):
        entry.pop(field, None)
    entry["status"] = "planned"
```

When an anchored paragraph changes, the Markdown validator reports a stale anchor and the workflow deliberately returns that entry to `generated`. When file bytes change, regeneration metadata must be recomputed before leaving `planned`.

- [ ] **Step 5: Add non-image, byte-count, missing-file, JPEG, WebP, and oversized-dimension cases**

Use table-driven subtests and assert the exact fragments:

```python
(
    ("missing", "image file is missing"),
    ("non-image", "unsupported image signature"),
    ("bytes", "byte count mismatch"),
    ("hash", "sha256 mismatch"),
    ("dimensions", "dimension mismatch"),
)
```

- [ ] **Step 6: Run artifact tests**

Run: `python -m unittest tests.test_image_contract_artifacts -v`

Expected: PASS; symlink test may skip only when the operating system denies link creation.

- [ ] **Step 7: Commit**

```powershell
git add skills/publish-hotspot-content/scripts/image_contract.py tests/test_image_contract_artifacts.py tests/image_package_factory.py
git commit -m "feat: verify local image artifacts"
```

### Task 3: Markdown placement and three-platform rules

**Files:**

- Modify: `skills/publish-hotspot-content/scripts/image_contract.py`
- Create: `tests/test_image_contract_markdown.py`
- Create: `tests/test_image_contract_platforms.py`

**Interfaces:**

- Produces: `extract_public_images(markdown: str) -> list[MarkdownImage]`
- `MarkdownImage`: frozen dataclass with `alt: str`, `path: str`, `offset: int`, `section_id: str | None`, `after_paragraph: int | None`
- Produces: `visible_cjk_count(markdown: str) -> int`
- Produces: `validate_documents(package: Path, manifest: dict[str, object]) -> list[str]`
- Produces: `validate_platform_rules(package: Path, manifest: dict[str, object]) -> list[str]`

- [ ] **Step 1: Write failing false-positive regression tests**

```python
# tests/test_image_contract_markdown.py
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from tests.image_package_factory import make_valid_package
from image_contract import load_manifest, validate_documents


class ImageMarkdownTests(unittest.TestCase):
    def test_rejects_images_collected_at_the_top(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            path = package / "toutiao.md"
            lines = path.read_text(encoding="utf-8").splitlines()
            images = [line for line in lines if line.startswith("![")]
            path.write_text("\n".join(images + [line for line in lines if not line.startswith("!["))), encoding="utf-8")
            manifest = load_manifest(package / "image-manifest.json")
            self.assertTrue(any("anchor mismatch" in error for error in validate_documents(package, manifest)))

    def test_fenced_and_commented_images_do_not_satisfy_entries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            path = package / "toutiao.md"
            body = path.read_text(encoding="utf-8")
            body = body.replace("![", "```markdown\n![", 1).replace(")\n", ")\n```\n", 1)
            body += "\n<!-- ![fake](images/toutiao/toutiao-body-01.png) -->\n"
            path.write_text(body, encoding="utf-8")
            manifest = load_manifest(package / "image-manifest.json")
            self.assertTrue(any("missing Markdown image" in error for error in validate_documents(package, manifest)))

    def test_rejects_extra_remote_and_duplicate_images(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            path = package / "wechat.md"
            path.write_text(
                path.read_text(encoding="utf-8")
                + "\n![remote](https://example.com/a.png)"
                + "\n![duplicate](images/wechat/wechat-body-01.png)\n",
                encoding="utf-8",
            )
            manifest = load_manifest(package / "image-manifest.json")
            errors = validate_documents(package, manifest)
            self.assertTrue(any("remote image" in error for error in errors))
            self.assertTrue(any("duplicate Markdown image" in error for error in errors))
```

- [ ] **Step 2: Write failing platform boundary tests**

```python
# tests/test_image_contract_platforms.py
import copy
import tempfile
import sys
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from tests.image_package_factory import make_valid_package
from image_contract import (
    load_manifest,
    validate_platform_rules,
)


class PlatformImageRuleTests(unittest.TestCase):
    def test_toutiao_adaptive_thresholds(self) -> None:
        cases = ((1199, 1, 2), (1200, 2, 3), (2499, 2, 3), (2500, 3, 5))
        for cjk_count, minimum, maximum in cases:
            with self.subTest(cjk_count=cjk_count), tempfile.TemporaryDirectory() as temporary:
                package = make_valid_package(Path(temporary), toutiao_cjk=cjk_count)
                manifest = load_manifest(package / "image-manifest.json")
                body = [image for image in manifest["images"] if image["platform"] == "toutiao" and image["kind"] == "body"]
                manifest["images"] = [image for image in manifest["images"] if image not in body] + body[:minimum]
                self.assertEqual(validate_platform_rules(package, manifest), [])
                manifest["images"] = [image for image in manifest["images"] if image not in body] + body[: max(0, minimum - 1)]
                self.assertTrue(any(f"{minimum} to {maximum}" in error for error in validate_platform_rules(package, manifest)))

                too_many = []
                for index in range(maximum + 1):
                    entry = copy.deepcopy(body[index % len(body)])
                    entry["id"] = f"toutiao-body-{index + 1:02d}"
                    entry["file"] = f"images/toutiao/toutiao-body-{index + 1:02d}.png"
                    too_many.append(entry)
                manifest["images"] = [image for image in manifest["images"] if image not in body] + too_many
                self.assertTrue(any(f"{minimum} to {maximum}" in error for error in validate_platform_rules(package, manifest)))

    def test_unapproved_toutiao_image_free_exception_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            manifest["images"] = [image for image in manifest["images"] if not (image["platform"] == "toutiao" and image["kind"] == "body")]
            manifest["exceptions"] = [{
                "type": "toutiao-no-body-images",
                "reason": "The article is a short text-only announcement.",
                "humanReviewRequired": True,
                "approvedBy": "",
                "approvedAt": ""
            }]
            self.assertTrue(any("human approval" in error for error in validate_platform_rules(package, manifest)))

    def test_wechat_minimum_and_xiaohongshu_aspect_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            wechat_body = [image for image in manifest["images"] if image["platform"] == "wechat" and image["kind"] == "body"]
            manifest["images"].remove(wechat_body[-1])
            self.assertTrue(any("WeChat requires 2 to 4 body images" in error for error in validate_platform_rules(package, manifest)))
            xhs_cover = next(image for image in manifest["images"] if image["platform"] == "xiaohongshu" and image["kind"] == "cover")
            xhs_cover["width"] = 901
            self.assertTrue(any("3:4" in error for error in validate_platform_rules(package, manifest)))
```

- [ ] **Step 3: Verify both test modules fail**

Run: `python -m unittest tests.test_image_contract_markdown tests.test_image_contract_platforms -v`

Expected: FAIL because the document and platform validation interfaces are absent.

- [ ] **Step 4: Implement public Markdown masking and image extraction**

Reuse the existing CommonMark fence and HTML-comment masking behavior by moving `_mask_markdown_regions`, `mask_fenced_code_blocks`, and `structural_view` from `validate_package.py` into `image_contract.py`; `validate_package.py` imports them in Task 4.

Parse headings containing an internal section marker:

```markdown
## 这次变化真正影响谁 {#impact}
```

Strip `{#impact}` from the public publish body in Task 4, but retain it during validation. Count non-empty prose paragraphs inside the section, hash the normalized target paragraph, and require the image tag immediately after it.

Xiaohongshu cards are read in Markdown order and matched to `ordinal`; covers are excluded from body parsing and are bound by publication handoff.

- [ ] **Step 5: Implement exact platform counts**

```python
def toutiao_body_range(cjk_count: int) -> tuple[int, int]:
    if cjk_count < 1200:
        return 1, 2
    if cjk_count < 2500:
        return 2, 3
    return 3, 5


def visible_cjk_count(markdown: str) -> int:
    visible = structural_view(markdown)
    visible = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", visible)
    visible = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", visible)
    visible = re.sub(r"^#{1,6}\s+.*$", "", visible, flags=re.MULTILINE)
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", visible))
```

Enforce:

- WeChat: one cover and two to four body images.
- Toutiao: one cover and the adaptive range unless a fully approved exception is present.
- Xiaohongshu: one cover and four to seven cards.
- Xiaohongshu cover and cards: `width * 4 == height * 3`.
- Card ordinals: exactly `1..N`.

- [ ] **Step 6: Add alt/path/order/hash drift tests**

For each mutation below, build a fresh package and assert a hard error:

```python
(
    ("changed alt", "alt mismatch"),
    ("changed path", "undeclared Markdown image"),
    ("swapped order", "image order mismatch"),
    ("edited anchor prose", "anchor mismatch"),
    ("card ordinal gap", "card ordinals must be contiguous"),
)
```

- [ ] **Step 7: Run the focused tests**

Run: `python -m unittest tests.test_image_contract_markdown tests.test_image_contract_platforms -v`

Expected: PASS, including the four Toutiao boundary values and all known false-positive regressions.

- [ ] **Step 8: Commit**

```powershell
git add skills/publish-hotspot-content/scripts/image_contract.py tests/test_image_contract_markdown.py tests/test_image_contract_platforms.py tests/image_package_factory.py
git commit -m "feat: validate platform image placement"
```

### Task 4: Integrate the contract with package and publish-body validation

**Files:**

- Modify: `skills/publish-hotspot-content/scripts/validate_package.py:15`
- Modify: `skills/publish-hotspot-content/scripts/validate_package.py:110`
- Modify: `skills/publish-hotspot-content/scripts/validate_package.py:172`
- Modify: `skills/publish-hotspot-content/scripts/prepare_publish_body.py:40`
- Modify: `tests/test_validate_package.py`
- Modify: `tests/test_prepare_publish_body.py`

**Interfaces:**

- Consumes: `validate_schema`, `validate_artifacts`, `validate_documents`, `validate_platform_rules`
- Produces: existing `validate(package: Path) -> tuple[list[str], list[str]]` with image failures included
- Produces: `clean_publish_body(markdown: str) -> str` that preserves body/card image tags and removes section-ID markers

- [ ] **Step 1: Write failing whole-package integration tests**

```python
def test_requires_manifest_and_publication_evidence(self) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        package = make_valid_package(Path(temporary))
        (package / "image-manifest.json").unlink()
        (package / "publication-evidence.json").unlink()
        result = self.run_validator(package)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("image-manifest.json", result.stdout)
        self.assertIn("publication-evidence.json", result.stdout)


def test_rejects_manifest_markdown_drift_before_publish(self) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        package = make_valid_package(Path(temporary))
        toutiao = package / "toutiao.md"
        toutiao.write_text(toutiao.read_text(encoding="utf-8").replace("toutiao-body-01.png", "missing.png"), encoding="utf-8")
        result = self.run_validator(package)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("image contract", result.stdout)
```

Import `make_valid_package` and migrate the existing local-path tests to use valid PNG fixtures instead of `b"png"`.

- [ ] **Step 2: Write a failing protected-image publish-body test**

```python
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
```

- [ ] **Step 3: Verify both tests fail**

Run: `python -m unittest tests.test_validate_package tests.test_prepare_publish_body -v`

Expected: FAIL because the required-file tuple and image contract are not integrated.

- [ ] **Step 4: Delegate all image checks to `image_contract.py`**

Add `image-manifest.json` and `publication-evidence.json` to `REQUIRED_FILES`. Remove the old Toutiao-only `image_refs` count/path block. After evidence and prose structure validation:

```python
try:
    manifest = load_manifest(package / "image-manifest.json")
except (OSError, UnicodeDecodeError, json.JSONDecodeError, ImageContractError) as error:
    errors.append(f"image-manifest.json is invalid: {error}")
else:
    image_errors = [
        *validate_schema(manifest),
        *validate_artifacts(package, manifest),
        *validate_documents(package, manifest),
        *validate_platform_rules(package, manifest),
    ]
    errors.extend(f"image contract: {error}" for error in image_errors)
```

Import `structural_view` from the shared module instead of retaining duplicate fence/comment logic. Keep the existing general prose-length function in `validate_package.py`; only the CJK-specific image threshold lives in `image_contract.py`.

- [ ] **Step 5: Protect image placement during publish-body cleanup**

Before removing internal comments, capture ordered public image pairs:

```python
before_images = [(image.alt, image.path) for image in extract_public_images(markdown)]
```

Remove `{#section-id}` only from ATX heading lines, run existing internal-source and ID checks, then capture `after_images`. Raise `ValueError("publishing body changed manifest-bound image placement")` unless the ordered pairs match.

- [ ] **Step 6: Run integration tests**

Run: `python -m unittest tests.test_validate_package tests.test_prepare_publish_body -v`

Expected: PASS with missing manifests, remote paths, symlink escapes, fenced images, anchor drift, and protected-image preservation covered.

- [ ] **Step 7: Run the existing evidence and Humanizer regressions**

Run:

```powershell
python -m unittest tests.test_evidence_contract tests.test_render_research tests.test_humanizer_workflow_contract tests.test_toutiao_content_policy tests.test_toutiao_topic_contract -v
```

Expected: PASS; no image-contract change alters evidence rendering or Humanizer scope.

- [ ] **Step 8: Commit**

```powershell
git add skills/publish-hotspot-content/scripts/validate_package.py skills/publish-hotspot-content/scripts/prepare_publish_body.py tests/test_validate_package.py tests/test_prepare_publish_body.py
git commit -m "feat: enforce image contract before publishing"
```

### Task 5: Publication evidence and verified image order

**Files:**

- Modify: `skills/publish-hotspot-content/scripts/image_contract.py`
- Create: `tests/test_publication_evidence.py`
- Create: `tests/test_platform_image_handoff_contract.py`
- Modify: `skills/publish-hotspot-content/assets/article-package-template/publish-status.md`
- Modify: `skills/publish-hotspot-content/references/platform-handoff.md:14`
- Modify: `skills/publish-hotspot-content/references/platform-handoff.md:29`
- Modify: `skills/toutiao-ops/SKILL.md`
- Modify: `skills/toutiao-ops/references/publishing.md`
- Modify: `skills/xiaohongshu-ops/SKILL.md`
- Modify: `skills/xiaohongshu-ops/references/publishing.md`

**Interfaces:**

- Produces: `load_publication_evidence(path: Path) -> dict[str, object]`
- Produces: `validate_publication_evidence(manifest: dict[str, object], evidence: dict[str, object], platform: str) -> list[str]`
- Produces: `render_publish_status(evidence: dict[str, object]) -> str`
- Evidence item: `{ imageId: str; expectedOrdinal: int; observedOrdinal: int; platformAssetId: str | null; publicUrl: str | null; verified: bool; diagnostic: str }`

- [ ] **Step 1: Write failing publication-order tests**

```python
# tests/test_publication_evidence.py
import tempfile
import sys
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from tests.image_package_factory import make_valid_package
from image_contract import (
    load_manifest,
    render_publish_status,
    validate_publication_evidence,
)


def publication_evidence_for(manifest: dict[str, object], platform: str) -> dict[str, object]:
    expected = [image for image in manifest["images"] if image["platform"] == platform]
    return {
        "schemaVersion": 1,
        "platforms": {
            platform: {
                "status": "published",
                "contentId": "content-123",
                "publicUrl": "https://example.com/content-123",
                "publishedAt": "2026-07-26T12:00:00+08:00",
                "declaration": "个人观点，仅供参考" if platform == "toutiao" else None,
                "images": [
                    {
                        "imageId": image["id"],
                        "expectedOrdinal": index,
                        "observedOrdinal": index,
                        "platformAssetId": f"asset-{index}",
                        "publicUrl": None,
                        "verified": True,
                        "diagnostic": "",
                    }
                    for index, image in enumerate(expected, start=1)
                ],
            }
        },
    }


class PublicationEvidenceTests(unittest.TestCase):
    def test_accepts_exact_observed_order(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            evidence = publication_evidence_for(manifest, "toutiao")
            self.assertEqual(validate_publication_evidence(manifest, evidence, "toutiao"), [])

    def test_rejects_reordered_and_unverified_images(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            evidence = publication_evidence_for(manifest, "toutiao")
            evidence["platforms"]["toutiao"]["images"][0]["observedOrdinal"] = 2
            evidence["platforms"]["toutiao"]["images"][1]["verified"] = False
            errors = validate_publication_evidence(manifest, evidence, "toutiao")
            self.assertTrue(any("observed order mismatch" in error for error in errors))
            self.assertTrue(any("not verified" in error for error in errors))

    def test_renders_a_readable_status_from_machine_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            evidence = publication_evidence_for(manifest, "toutiao")
            status = render_publish_status(evidence)
            self.assertIn("content-123", status)
            self.assertIn("图片顺序已验证", status)
            self.assertNotIn("asset-1", status)

    def test_rejects_missing_extra_and_secret_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            package = make_valid_package(Path(temporary))
            manifest = load_manifest(package / "image-manifest.json")
            evidence = publication_evidence_for(manifest, "toutiao")
            evidence["platforms"]["toutiao"]["images"].pop()
            evidence["platforms"]["toutiao"]["images"].append({
                "imageId": "toutiao-body-99",
                "expectedOrdinal": 99,
                "observedOrdinal": 99,
                "platformAssetId": "asset-99",
                "publicUrl": None,
                "verified": True,
                "diagnostic": "",
                "authorizationToken": "must-not-be-recorded",
            })
            errors = validate_publication_evidence(manifest, evidence, "toutiao")
            self.assertTrue(any("missing publication image" in error for error in errors))
            self.assertTrue(any("unexpected publication image" in error for error in errors))
            self.assertTrue(any("secret field" in error for error in errors))
```

- [ ] **Step 2: Run the test and verify failure**

Run: `python -m unittest tests.test_publication_evidence -v`

Expected: FAIL because `validate_publication_evidence` is absent.

- [ ] **Step 3: Implement publication evidence validation**

Require:

- exact platform key;
- platform object fields `status`, `contentId`, `publicUrl`, `publishedAt`, `declaration`, and `images`;
- one evidence item for every expected cover/body/card;
- no extra image IDs;
- expected ordinal equal to manifest order;
- observed ordinal equal to expected ordinal;
- `verified is True`;
- one of `platformAssetId` or sanitized HTTP(S) `publicUrl` when the adapter exposes either;
- diagnostic no longer than 500 characters;
- no keys matching `cookie`, `authorization`, `token`, `password`, `secret`, or `apiKey`, recursively and case-insensitively.

Advance manifest entries to `published` only after this validation returns no errors. `render_publish_status` creates the fixed Markdown table from platform-level fields and emits `图片顺序已验证` only when every expected image has matching ordinals and `verified: true`; it never renders `platformAssetId` values.

```python
def load_publication_evidence(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ImageContractError("publication-evidence.json must contain one JSON object")
    return payload


def _markdown_cell(value: object) -> str:
    return "" if value is None else str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def render_publish_status(evidence: dict[str, object]) -> str:
    labels = {
        "wechat": "微信公众号",
        "toutiao": "今日头条",
        "xiaohongshu": "小红书",
    }
    rows = [
        "# 发布状态",
        "",
        "| 平台 | 状态 | 内容 ID | 公开 URL | 时间 | 图片顺序验证 | 作品声明 | 备注 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    platforms = evidence.get("platforms", {})
    for platform, label in labels.items():
        record = platforms.get(platform, {}) if isinstance(platforms, dict) else {}
        images = record.get("images", []) if isinstance(record, dict) else []
        verified = bool(images) and all(
            item.get("verified") is True
            and item.get("expectedOrdinal") == item.get("observedOrdinal")
            for item in images
            if isinstance(item, dict)
        )
        image_status = "图片顺序已验证" if verified else "not_checked"
        diagnostic = "; ".join(
            str(item["diagnostic"])
            for item in images
            if isinstance(item, dict) and item.get("diagnostic")
        )
        values = (
            label,
            record.get("status", "not_requested"),
            record.get("contentId"),
            record.get("publicUrl"),
            record.get("publishedAt"),
            image_status,
            record.get("declaration"),
            diagnostic,
        )
        rows.append("| " + " | ".join(_markdown_cell(value) for value in values) + " |")
    return "\n".join(rows) + "\n"
```

- [ ] **Step 4: Update the readable publication summary**

Add image verification columns to `publish-status.md`:

```markdown
| 平台 | 状态 | 内容 ID | 公开 URL | 时间 | 图片顺序验证 | 作品声明 | 备注 |
|---|---|---|---|---|---|---|---|
| 微信公众号 | not_requested |  |  |  | not_checked |  |  |
| 今日头条 | not_requested |  |  |  | not_checked | 个人观点，仅供参考 |  |
| 小红书 | not_requested |  |  |  | not_checked |  |  |
```

- [ ] **Step 5: Update platform handoff**

Before calling any adapter:

1. run the package validator;
2. pass only the selected platform Markdown, ordered manifest entries, and cover slot;
3. preserve image order;
4. record platform IDs and observed order in `publication-evidence.json`;
5. validate evidence;
6. derive the readable `publish-status.md`;
7. report incomplete visual verification honestly instead of marking the package complete.

- [ ] **Step 6: Add adapter contract tests and update platform Skills**

```python
# tests/test_platform_image_handoff_contract.py
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]


class PlatformImageHandoffContractTests(unittest.TestCase):
    def test_toutiao_and_xiaohongshu_require_manifest_order_and_evidence(self) -> None:
        files = (
            REPOSITORY / "skills" / "toutiao-ops" / "SKILL.md",
            REPOSITORY / "skills" / "toutiao-ops" / "references" / "publishing.md",
            REPOSITORY / "skills" / "xiaohongshu-ops" / "SKILL.md",
            REPOSITORY / "skills" / "xiaohongshu-ops" / "references" / "publishing.md",
        )
        for path in files:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertIn("image-manifest.json", text)
                self.assertIn("publication-evidence.json", text)
                self.assertIn("图片顺序", text)
```

Update both platform Skills so they:

- accept only the platform's ordered manifest entries and validated Markdown;
- treat the manifest cover as the cover slot, not as an arbitrary body image;
- preserve body/card order during upload;
- inspect the published result before reporting completion;
- record observed image ordinals in `publication-evidence.json`;
- never place cookies, authorization headers, private upload URLs, or tokens in evidence.

- [ ] **Step 7: Run publication and adapter tests**

Run: `python -m unittest tests.test_publication_evidence tests.test_platform_image_handoff_contract -v`

Expected: PASS for exact order, missing entry, extra entry, reorder, unverified item, and secret-field rejection.

- [ ] **Step 8: Commit**

```powershell
git add skills/publish-hotspot-content/scripts/image_contract.py tests/test_publication_evidence.py tests/test_platform_image_handoff_contract.py skills/publish-hotspot-content/assets/article-package-template/publish-status.md skills/publish-hotspot-content/references/platform-handoff.md skills/toutiao-ops/SKILL.md skills/toutiao-ops/references/publishing.md skills/xiaohongshu-ops/SKILL.md skills/xiaohongshu-ops/references/publishing.md
git commit -m "feat: verify published image order"
```

### Task 6: Workflow instructions, dependency pin, regression gate, and v0.3.0

**Files:**

- Modify: `skills/publish-hotspot-content/SKILL.md:61`
- Modify: `skills/publish-hotspot-content/SKILL.md:67`
- Modify: `skills/publish-hotspot-content/references/image-strategy.md:1`
- Modify: `skills/publish-hotspot-content/references/output-contract.md:1`
- Modify: `README.md:1`
- Modify: `README.md:16`
- Modify: `upstreams.json:1`
- Modify: `tests/test_upstream_attribution.py`

**Interfaces:**

- Consumes: MCP `provider_status` and generation result from v1.0.x
- Produces: manifest-first Skill instructions and auditable dependency record
- Produces: public release tag `v0.3.0`

- [ ] **Step 1: Write a failing dependency-attribution test**

```python
def test_records_generic_image_provider_mcp(self) -> None:
    payload = json.loads((REPOSITORY / "upstreams.json").read_text(encoding="utf-8"))
    mcp = payload["tools"]["generic-image-provider-mcp"]
    self.assertEqual(mcp["repository"], "https://github.com/huiku8177-rgb/generic-image-provider-mcp")
    self.assertRegex(mcp["version"], r"^1\.0\.\d+$")
    self.assertRegex(mcp["upstreamCommit"], r"^[0-9a-f]{40}$")
    self.assertEqual(mcp["license"], "MIT")
```

- [ ] **Step 2: Run the attribution test and verify failure**

Run: `python -m unittest tests.test_upstream_attribution -v`

Expected: FAIL with missing `tools`.

- [ ] **Step 3: Record the tested MCP release**

Resolve and verify the release commit:

```powershell
$mcpCommit = gh api repos/huiku8177-rgb/generic-image-provider-mcp/commits/v1.0.0 --jq '.sha'
if ($mcpCommit -notmatch '^[0-9a-f]{40}$') {
    throw 'The MCP release did not resolve to one commit.'
}
$mcpCommit
```

Add a top-level `tools.generic-image-provider-mcp` object without changing existing `skills` records. Set:

- `type` to `external-runtime`;
- `repository` to `https://github.com/huiku8177-rgb/generic-image-provider-mcp`;
- `version` to `1.0.0`;
- `upstreamCommit` to the 40-character value printed above;
- `license` to `MIT`;
- `purpose` to `Safely generate validated local image artifacts; contains no platform writing or publishing logic.`

Do not commit until `upstreamCommit` also matches `git rev-parse v1.0.0^{commit}` in the MCP checkout.

- [ ] **Step 4: Rewrite the image workflow around the manifest**

In `SKILL.md`, replace direct “generate then insert” instructions with:

1. plan the shared visual theme after platform outlines;
2. write and validate all `planned` entries;
3. check `provider_status.version`;
4. call the generic MCP using an allowlisted absolute `output_dir`;
5. copy local metadata and hash into the manifest;
6. embed package-relative paths at body anchors or card ordinals;
7. run package validation;
8. stop on partial generation or any hard failure;
9. publish only after explicit authorization and publication-readiness validation.

State explicitly that Humanizer never receives manifest fields or image metadata.

- [ ] **Step 5: Update image and output references**

`image-strategy.md` must document:

- one coherent package theme;
- WeChat, Toutiao, and Xiaohongshu counts and ratios;
- body-anchor and card-ordinal rules;
- prompt, alt, role, and avoid-list responsibilities;
- image-free Toutiao approval object;
- remote URLs are never final assets.

`output-contract.md` must list:

```text
evidence.json
research.md
image-manifest.json
wechat.md
toutiao.md
xiaohongshu.md
publish-status.md
publication-evidence.json
images/wechat/
images/toutiao/
images/xiaohongshu/
```

It must state that historical packages without a manifest are readable but cannot auto-publish under v0.3.0.

- [ ] **Step 6: Update README**

Document the new flow:

```text
outline → image-manifest.json → generic MCP → local files → Markdown → validation → publication evidence
```

Link the generic MCP repository, explain that it is installed separately, and state that this repository contains no API keys, provider configuration, generated images, platform cookies, or live-account logs.

- [ ] **Step 7: Run all tests**

Run:

```powershell
$env:PYTHONUTF8 = '1'
python -m unittest discover -s tests -v
```

Expected: every existing and new test passes; live MCP and platform access are not required.

- [ ] **Step 8: Run contract and repository hygiene checks**

Run:

```powershell
python skills/publish-hotspot-content/scripts/validate_package.py skills/publish-hotspot-content/assets/article-package-template
git diff --check
rg -n "https?://.*\\.(png|jpg|jpeg|webp)|gho_|sk-proj-|Cookie:|Authorization:" skills tests README.md upstreams.json
```

Expected: the template fails only for its deliberate topic placeholder when validated before package creation; no credential or remote final-image reference is tracked.

- [ ] **Step 9: Commit**

```powershell
git add skills/publish-hotspot-content/SKILL.md skills/publish-hotspot-content/references/image-strategy.md skills/publish-hotspot-content/references/output-contract.md README.md upstreams.json tests/test_upstream_attribution.py
git commit -m "docs: ship manifest-first image workflow"
```

- [ ] **Step 10: Open a release PR and tag after merge**

Run:

```powershell
git push -u origin agent/image-manifest-v030
gh pr create --base main --head agent/image-manifest-v030 --title "Add manifest-first image pipeline" --body "Implements the v0.3.0 cross-platform image contract, local artifact validation, publication evidence, and generic MCP dependency pin."
```

After required checks pass and the PR is merged:

```powershell
git switch main
git pull --ff-only
git tag -a v0.3.0 -m "ai-hotspot-content-suite v0.3.0"
git push origin v0.3.0
gh release create v0.3.0 --generate-notes
```
