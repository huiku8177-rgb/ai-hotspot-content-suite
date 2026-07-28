"""Canonical image-manifest validation shared by all publishing adapters."""
from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any
from urllib.parse import urlsplit

IMAGE_ID = re.compile(r"^(wechat|toutiao|xiaohongshu)-(cover|body|card)-\d{2}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
TOPIC_SLUG = re.compile(r"^[a-z0-9-]{3,80}$")
STATES = ("planned", "generated", "embedded", "verified", "published")
STATE_INDEX = {state: index for index, state in enumerate(STATES)}
PLATFORMS = ("wechat", "toutiao", "xiaohongshu")
KINDS = ("cover", "body", "card")
ARTIFACT_FIELDS = ("width", "height", "bytes", "sha256")
TOP_LEVEL_KEYS = {"schemaVersion", "topicSlug", "visualTheme", "generator", "images", "exceptions"}
IMAGE_KEYS = {
    "id", "platform", "kind", "file", "anchor", "ordinal", "role", "alt",
    "prompt", "targetSize", "status", *ARTIFACT_FIELDS,
}


class ImageContractError(ValueError):
    """A stable, user-facing image contract failure."""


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
    if not isinstance(value, str) or "\\" in value or "://" in value:
        return False
    posix = PurePosixPath(value)
    windows = PureWindowsPath(value)
    return (
        not posix.is_absolute()
        and not windows.is_absolute()
        and not windows.drive
        and ".." not in posix.parts
        and len(posix.parts) >= 3
        and posix.parts[:2] == ("images", platform)
        and posix.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )


def _nonempty(value: object, maximum: int) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= maximum


def _validate_theme(value: object, errors: list[str]) -> None:
    if not isinstance(value, dict) or set(value) != {"style", "palette", "avoid"}:
        errors.append("visualTheme must contain exactly style, palette, and avoid")
        return
    if not _nonempty(value["style"], 300):
        errors.append("visualTheme.style is invalid")
    if not isinstance(value["palette"], list) or not 1 <= len(value["palette"]) <= 8:
        errors.append("visualTheme.palette must contain 1 to 8 values")
    if not isinstance(value["avoid"], list) or len(value["avoid"]) > 20:
        errors.append("visualTheme.avoid must contain at most 20 values")


def _validate_generator(value: object, required: bool, errors: list[str]) -> None:
    if value is None:
        if required:
            errors.append("generator is required after image generation")
        return
    if not isinstance(value, dict) or set(value) != {"repository", "version", "commit"}:
        errors.append("generator must contain exactly repository, version, and commit")
        return
    if value["repository"] != "https://github.com/huiku8177-rgb/generic-image-provider-mcp":
        errors.append("generator repository is invalid")
    if not isinstance(value["version"], str) or not re.fullmatch(r"1\.0\.\d+", value["version"]):
        errors.append("generator version must be 1.0.x")
    if not isinstance(value["commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", value["commit"]):
        errors.append("generator commit must be a 40-character lowercase hash")


def _validate_anchor(anchor: object, image_id: str, errors: list[str]) -> None:
    if not isinstance(anchor, dict) or set(anchor) != {"sectionId", "afterParagraph", "textSha256"}:
        errors.append(f"{image_id}: anchor has invalid fields")
        return
    if not re.fullmatch(r"[a-z0-9-]{1,80}", str(anchor.get("sectionId", ""))):
        errors.append(f"{image_id}: anchor sectionId is invalid")
    if not isinstance(anchor.get("afterParagraph"), int) or anchor["afterParagraph"] < 1:
        errors.append(f"{image_id}: anchor paragraph is invalid")
    if not isinstance(anchor.get("textSha256"), str) or not SHA256.fullmatch(anchor["textSha256"]):
        errors.append(f"{image_id}: anchor hash is invalid")


def validate_schema(manifest: dict[str, object]) -> list[str]:
    errors: list[str] = []
    if set(manifest) != TOP_LEVEL_KEYS:
        errors.append("manifest top-level fields are invalid")
    if manifest.get("schemaVersion") != 1:
        errors.append("schemaVersion must be 1")
    topic = manifest.get("topicSlug")
    if not isinstance(topic, str) or not TOPIC_SLUG.fullmatch(topic):
        errors.append("topicSlug is invalid")
    _validate_theme(manifest.get("visualTheme"), errors)
    images = manifest.get("images")
    if not isinstance(images, list):
        errors.append("images must be an array")
        images = []
    exceptions = manifest.get("exceptions")
    if not isinstance(exceptions, list):
        errors.append("exceptions must be an array")

    seen_ids: set[str] = set()
    seen_files: set[str] = set()
    requires_generator = False
    for index, image in enumerate(images):
        if not isinstance(image, dict):
            errors.append(f"image {index + 1}: entry must be an object")
            continue
        image_id = str(image.get("id", f"image {index + 1}"))
        unknown = set(image) - IMAGE_KEYS
        if unknown:
            errors.append(f"{image_id}: unknown fields: {', '.join(sorted(unknown))}")
        match = IMAGE_ID.fullmatch(image_id)
        platform, kind = image.get("platform"), image.get("kind")
        if not match or platform not in PLATFORMS or kind not in KINDS:
            errors.append(f"{image_id}: id, platform, or kind is invalid")
        elif match.groups() != (platform, kind):
            errors.append(f"{image_id}: id does not agree with platform and kind")
        if image_id in seen_ids:
            errors.append(f"duplicate image id: {image_id}")
        seen_ids.add(image_id)
        file_value = image.get("file")
        if not _safe_relative_image_path(file_value, str(platform)):
            errors.append(f"{image_id}: file must be a package-relative platform image path")
        elif file_value in seen_files:
            errors.append(f"duplicate image file: {file_value}")
        seen_files.add(str(file_value))
        for field, limit in (("role", 500), ("alt", 300), ("prompt", 8000)):
            if not _nonempty(image.get(field), limit):
                errors.append(f"{image_id}: {field} is invalid")
        size = image.get("targetSize")
        if (
            not isinstance(size, dict) or set(size) != {"width", "height"}
            or any(not isinstance(size.get(axis), int) or not 256 <= size[axis] <= 4096 for axis in ("width", "height"))
        ):
            errors.append(f"{image_id}: targetSize is invalid")
        status = image.get("status")
        if status not in STATES:
            errors.append(f"{image_id}: lifecycle status is invalid")
            continue
        requires_generator |= STATE_INDEX[status] >= STATE_INDEX["generated"]
        if kind == "body":
            _validate_anchor(image.get("anchor"), image_id, errors)
            if "ordinal" in image:
                errors.append(f"{image_id}: body image cannot have ordinal")
        elif kind == "card":
            if not isinstance(image.get("ordinal"), int) or image["ordinal"] < 1:
                errors.append(f"{image_id}: card ordinal is invalid")
            if "anchor" in image:
                errors.append(f"{image_id}: card cannot have anchor")
        elif "anchor" in image or "ordinal" in image:
            errors.append(f"{image_id}: cover cannot have anchor or ordinal")
        has_artifact = [field in image for field in ARTIFACT_FIELDS]
        if STATE_INDEX[status] >= STATE_INDEX["generated"] and not all(has_artifact):
            errors.append(f"{image_id}: generated image requires artifact metadata")
        if status == "planned" and any(has_artifact):
            errors.append(f"{image_id}: planned image cannot contain artifact metadata")
        if "sha256" in image and (not isinstance(image["sha256"], str) or not SHA256.fullmatch(image["sha256"])):
            errors.append(f"{image_id}: sha256 is invalid")
    _validate_generator(manifest.get("generator"), requires_generator, errors)
    return errors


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
        if STATE_INDEX[current] < STATE_INDEX["embedded"] or any(field not in entry for field in ARTIFACT_FIELDS):
            raise ImageContractError(f"cannot reset image from {current} to generated")
        entry["status"] = "generated"
        return
    for field in ARTIFACT_FIELDS:
        entry.pop(field, None)
    entry["status"] = "planned"


@dataclass(frozen=True)
class ImageArtifact:
    mime_type: str
    width: int
    height: int
    bytes: int
    sha256: str


def _png_dimensions(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 33:
        return None
    if data[12:16] != b"IHDR" or struct.unpack(">I", data[8:12])[0] != 13:
        raise ImageContractError("invalid PNG header")
    return struct.unpack(">II", data[16:24])


def _jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    if not data.startswith(b"\xff\xd8"):
        return None
    offset = 2
    while offset < len(data):
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            break
        marker = data[offset]
        offset += 1
        if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            raise ImageContractError("truncated JPEG segment")
        length = struct.unpack(">H", data[offset : offset + 2])[0]
        if length < 2 or offset + length > len(data):
            raise ImageContractError("truncated JPEG segment")
        if marker in {0xC0, 0xC1, 0xC2}:
            if length < 8:
                raise ImageContractError("invalid JPEG frame")
            height, width = struct.unpack(">HH", data[offset + 3 : offset + 7])
            return width, height
        if marker == 0xDA:
            break
        offset += length
    raise ImageContractError("JPEG dimensions are missing")


def _webp_dimensions(data: bytes) -> tuple[int, int] | None:
    if not (len(data) >= 30 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        return None
    declared = struct.unpack("<I", data[4:8])[0] + 8
    if declared > len(data):
        raise ImageContractError("truncated WebP file")
    kind, payload = data[12:16], data[20:]
    if kind == b"VP8X" and len(payload) >= 10:
        return int.from_bytes(payload[4:7], "little") + 1, int.from_bytes(payload[7:10], "little") + 1
    if kind == b"VP8L" and len(payload) >= 5 and payload[0] == 0x2F:
        bits = int.from_bytes(payload[1:5], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if kind == b"VP8 " and len(payload) >= 10 and payload[3:6] == b"\x9d\x01\x2a":
        width, height = struct.unpack("<HH", payload[6:10])
        return width & 0x3FFF, height & 0x3FFF
    raise ImageContractError("unsupported WebP frame")


def inspect_image(path: Path) -> ImageArtifact:
    data = path.read_bytes()
    dimensions = _png_dimensions(data)
    mime_type = "image/png"
    if dimensions is None:
        dimensions = _jpeg_dimensions(data)
        mime_type = "image/jpeg"
    if dimensions is None:
        dimensions = _webp_dimensions(data)
        mime_type = "image/webp"
    if dimensions is None:
        raise ImageContractError("unsupported image signature")
    width, height = dimensions
    if width < 1 or height < 1 or width > 4096 or height > 4096:
        raise ImageContractError("image dimensions must be from 1 to 4096")
    return ImageArtifact(
        mime_type=mime_type,
        width=width,
        height=height,
        bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )


def validate_artifacts(package: Path, manifest: dict[str, object]) -> list[str]:
    errors: list[str] = []
    package_root = package.resolve()
    for entry in manifest.get("images", []):
        if not isinstance(entry, dict) or entry.get("status") not in STATES[1:]:
            continue
        image_id = str(entry.get("id", "unknown image"))
        relative = entry.get("file")
        if not isinstance(relative, str):
            errors.append(f"{image_id}: image path is invalid")
            continue
        candidate = package / Path(PurePosixPath(relative))
        try:
            resolved = candidate.resolve(strict=True)
        except FileNotFoundError:
            errors.append(f"{image_id}: image file is missing")
            continue
        try:
            resolved.relative_to(package_root)
        except ValueError:
            errors.append(f"{image_id}: image path escapes package")
            continue
        if not resolved.is_file() or candidate.is_symlink():
            errors.append(f"{image_id}: image must be a regular in-package file")
            continue
        try:
            artifact = inspect_image(resolved)
        except (OSError, ImageContractError) as error:
            errors.append(f"{image_id}: {error}")
            continue
        if entry.get("bytes") != artifact.bytes:
            errors.append(f"{image_id}: byte count mismatch")
        if entry.get("sha256") != artifact.sha256:
            errors.append(f"{image_id}: sha256 mismatch")
        if (entry.get("width"), entry.get("height")) != (artifact.width, artifact.height):
            errors.append(f"{image_id}: dimension mismatch")
    return errors


FENCE_LINE = re.compile(
    r"^(?:(?:[ \t]{0,3}>[ \t]?)|"
    r"(?:[ \t]{0,3}(?:[-+*]|\d{1,9}[.)])[ \t]+))*"
    r"[ \t]{0,3}"
    r"(?P<fence>`{3,}|~{3,})(?P<rest>[^\r\n]*)(?:\r?\n)?$"
)
MARKDOWN_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")


def _blank(text: str) -> str:
    return re.sub(r"[^\r\n]", " ", text)


def _mask_markdown_regions(markdown: str, *, mask_comments: bool) -> str:
    output: list[str] = []
    fence_character: str | None = None
    fence_length = 0
    comment_open = False
    for line in markdown.splitlines(keepends=True):
        fence = FENCE_LINE.match(line)
        if fence_character is not None:
            output.append(_blank(line))
            marker = fence.group("fence") if fence else ""
            if marker.startswith(fence_character) and len(marker) >= fence_length and not fence.group("rest").strip():
                fence_character = None
            continue
        if not comment_open and fence:
            fence_character, fence_length = fence.group("fence")[0], len(fence.group("fence"))
            output.append(_blank(line))
            continue
        cursor, pieces = 0, []
        while cursor < len(line):
            if comment_open:
                closing = line.find("-->", cursor)
                end = len(line) if closing < 0 else closing + 3
                pieces.append(_blank(line[cursor:end]) if mask_comments else line[cursor:end])
                cursor = end
                if closing < 0:
                    break
                comment_open = False
            else:
                opening = line.find("<!--", cursor)
                if opening < 0:
                    pieces.append(line[cursor:])
                    break
                pieces.append(line[cursor:opening])
                cursor, comment_open = opening, True
        output.append("".join(pieces))
    return "".join(output)


def mask_fenced_code_blocks(markdown: str) -> str:
    return _mask_markdown_regions(markdown, mask_comments=False)


def structural_view(markdown: str) -> str:
    return _mask_markdown_regions(markdown, mask_comments=True)


@dataclass(frozen=True)
class MarkdownImage:
    alt: str
    path: str
    offset: int
    section_id: str | None
    after_paragraph: int | None
    text_sha256: str | None


def extract_public_images(markdown: str) -> list[MarkdownImage]:
    visible = structural_view(markdown)
    headings = list(re.finditer(r"^##\s+.*?\{#([a-z0-9-]+)\}\s*$", visible, re.MULTILINE))
    result: list[MarkdownImage] = []
    for match in MARKDOWN_IMAGE.finditer(visible):
        heading = next((item for item in reversed(headings) if item.start() < match.start()), None)
        section_end = next((item.start() for item in headings if item.start() > match.start()), len(visible))
        section_id = heading.group(1) if heading and match.start() < section_end else None
        start = heading.end() if heading else 0
        prefix = visible[start:match.start()]
        blocks = [
            normalize_paragraph(block)
            for block in re.split(r"\n[ \t]*\n", prefix)
            if normalize_paragraph(block)
            and not normalize_paragraph(block).startswith("#")
            and not MARKDOWN_IMAGE.fullmatch(normalize_paragraph(block))
        ]
        result.append(MarkdownImage(
            alt=match.group(1),
            path=match.group(2),
            offset=match.start(),
            section_id=section_id,
            after_paragraph=len(blocks) if section_id else None,
            text_sha256=paragraph_sha256(blocks[-1]) if blocks and section_id else None,
        ))
    return result


def visible_cjk_count(markdown: str) -> int:
    visible = structural_view(markdown)
    visible = MARKDOWN_IMAGE.sub("", visible)
    visible = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", visible)
    visible = re.sub(r"^#{1,6}\s+.*$", "", visible, flags=re.MULTILINE)
    return len(re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff]", visible))


def validate_documents(package: Path, manifest: dict[str, object]) -> list[str]:
    errors: list[str] = []
    all_images = [entry for entry in manifest.get("images", []) if isinstance(entry, dict)]
    for platform in PLATFORMS:
        document = package / f"{platform}.md"
        try:
            markdown = document.read_text(encoding="utf-8")
        except OSError:
            errors.append(f"{platform}.md is missing")
            continue
        found = extract_public_images(markdown)
        paths = [image.path for image in found]
        if any(path.startswith(("http://", "https://")) for path in paths):
            errors.append(f"{platform}: remote image is forbidden")
        if len(paths) != len(set(paths)):
            errors.append(f"{platform}: duplicate Markdown image")
        expected = [
            entry for entry in all_images
            if entry.get("platform") == platform and entry.get("kind") != "cover"
        ]
        expected_paths = [str(entry.get("file")) for entry in expected]
        local_found = [image for image in found if not image.path.startswith(("http://", "https://"))]
        found_paths = [image.path for image in local_found]
        for path in expected_paths:
            if path not in found_paths:
                errors.append(f"{platform}: missing Markdown image: {path}")
        for path in found_paths:
            if path not in expected_paths:
                errors.append(f"{platform}: undeclared Markdown image: {path}")
        if found_paths != expected_paths:
            errors.append(f"{platform}: image order mismatch")
        for entry, image in zip(expected, local_found):
            if entry.get("alt") != image.alt:
                errors.append(f"{entry.get('id')}: alt mismatch")
            if entry.get("kind") == "body":
                anchor = entry.get("anchor", {})
                if (
                    not isinstance(anchor, dict)
                    or anchor.get("sectionId") != image.section_id
                    or anchor.get("afterParagraph") != image.after_paragraph
                    or anchor.get("textSha256") != image.text_sha256
                ):
                    errors.append(f"{entry.get('id')}: anchor mismatch")
            if entry.get("kind") == "card" and entry.get("ordinal") != local_found.index(image) + 1:
                errors.append(f"{entry.get('id')}: card ordinal mismatch")
    return errors


def toutiao_body_range(cjk_count: int) -> tuple[int, int]:
    if cjk_count < 1200:
        return 1, 2
    if cjk_count < 2500:
        return 2, 3
    return 3, 5


def validate_platform_rules(package: Path, manifest: dict[str, object]) -> list[str]:
    errors: list[str] = []
    images = [entry for entry in manifest.get("images", []) if isinstance(entry, dict)]
    for platform in PLATFORMS:
        covers = [entry for entry in images if entry.get("platform") == platform and entry.get("kind") == "cover"]
        if len(covers) != 1:
            errors.append(f"{platform} requires exactly one cover")
    wechat = [entry for entry in images if entry.get("platform") == "wechat" and entry.get("kind") == "body"]
    if not 2 <= len(wechat) <= 4:
        errors.append("WeChat requires 2 to 4 body images")
    try:
        cjk = visible_cjk_count((package / "toutiao.md").read_text(encoding="utf-8"))
    except OSError:
        cjk = 0
    minimum, maximum = toutiao_body_range(cjk)
    toutiao = [entry for entry in images if entry.get("platform") == "toutiao" and entry.get("kind") == "body"]
    approved = any(
        isinstance(item, dict)
        and item.get("type") == "toutiao-no-body-images"
        and item.get("humanReviewRequired") is True
        and bool(item.get("approvedBy")) and bool(item.get("approvedAt"))
        for item in manifest.get("exceptions", [])
    )
    if not (approved and not toutiao) and not minimum <= len(toutiao) <= maximum:
        errors.append(f"Toutiao requires {minimum} to {maximum} body images")
    cards = [entry for entry in images if entry.get("platform") == "xiaohongshu" and entry.get("kind") == "card"]
    if not 4 <= len(cards) <= 7:
        errors.append("Xiaohongshu requires 4 to 7 cards")
    if [entry.get("ordinal") for entry in cards] != list(range(1, len(cards) + 1)):
        errors.append("Xiaohongshu card ordinals must be contiguous")
    for entry in [item for item in images if item.get("platform") == "xiaohongshu"]:
        size = entry.get("targetSize", {})
        width = entry.get("width", size.get("width") if isinstance(size, dict) else None)
        height = entry.get("height", size.get("height") if isinstance(size, dict) else None)
        if not isinstance(width, int) or not isinstance(height, int) or width * 4 != height * 3:
            errors.append(f"{entry.get('id')}: Xiaohongshu images must use 3:4")
    return errors


PUBLICATION_RECORD_FIELDS = {
    "status",
    "contentId",
    "publicUrl",
    "publishedAt",
    "declaration",
    "images",
}
PUBLICATION_IMAGE_FIELDS = {
    "imageId",
    "expectedOrdinal",
    "observedOrdinal",
    "platformAssetId",
    "publicUrl",
    "verified",
    "diagnostic",
}
SECRET_FIELD = re.compile(
    r"(?:cookie|authorization|token|password|secret|api[_-]?key)",
    re.IGNORECASE,
)


def load_publication_evidence(path: Path) -> dict[str, object]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ImageContractError(
            "publication-evidence.json must contain one JSON object"
        )
    return payload


def _find_secret_fields(value: object, prefix: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, nested in value.items():
            location = f"{prefix}.{key}" if prefix else str(key)
            if SECRET_FIELD.search(str(key)):
                found.append(location)
            found.extend(_find_secret_fields(nested, location))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            found.extend(_find_secret_fields(nested, f"{prefix}[{index}]"))
    return found


def _is_sanitized_http_url(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    parsed = urlsplit(value)
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
        and parsed.username is None
        and parsed.password is None
        and not parsed.query
        and not parsed.fragment
    )


def validate_publication_evidence(
    manifest: dict[str, object],
    evidence: dict[str, object],
    platform: str,
) -> list[str]:
    errors: list[str] = []
    if platform not in PLATFORMS:
        return [f"unknown publication platform: {platform}"]
    if evidence.get("schemaVersion") != 1:
        errors.append("publication evidence schemaVersion must be 1")
    secret_fields = _find_secret_fields(evidence)
    errors.extend(f"secret field is forbidden: {field}" for field in secret_fields)
    platforms = evidence.get("platforms")
    if not isinstance(platforms, dict):
        return errors + ["publication evidence platforms must be an object"]
    unknown_platforms = set(platforms) - set(PLATFORMS)
    if unknown_platforms:
        errors.append(
            "unknown publication platform key: " + ", ".join(sorted(unknown_platforms))
        )
    record = platforms.get(platform)
    if not isinstance(record, dict):
        return errors + [f"missing publication platform: {platform}"]
    if set(record) != PUBLICATION_RECORD_FIELDS:
        errors.append(f"{platform}: publication record fields are invalid")
    status = record.get("status")
    if status != "published":
        errors.append(f"{platform}: publication status must be published")
    if not isinstance(record.get("contentId"), str) or not record.get("contentId"):
        errors.append(f"{platform}: published contentId is required")
    record_url = record.get("publicUrl")
    if record_url is not None and not _is_sanitized_http_url(record_url):
        errors.append(f"{platform}: publicUrl is not sanitized")
    published_at = record.get("publishedAt")
    if not isinstance(published_at, str) or "T" not in published_at:
        errors.append(f"{platform}: publishedAt must be an ISO timestamp")
    images = record.get("images")
    if not isinstance(images, list):
        return errors + [f"{platform}: publication images must be an array"]

    expected = [
        image
        for image in manifest.get("images", [])
        if isinstance(image, dict) and image.get("platform") == platform
    ]
    expected_ids = [str(image.get("id")) for image in expected]
    evidence_by_id: dict[str, dict[str, object]] = {}
    for item in images:
        if not isinstance(item, dict):
            errors.append(f"{platform}: publication image must be an object")
            continue
        if set(item) != PUBLICATION_IMAGE_FIELDS:
            errors.append(
                f"{platform}: publication image fields are invalid: "
                f"{item.get('imageId', '<unknown>')}"
            )
        image_id = str(item.get("imageId", ""))
        if image_id in evidence_by_id:
            errors.append(f"{platform}: duplicate publication image: {image_id}")
        evidence_by_id[image_id] = item

    for image_id in expected_ids:
        if image_id not in evidence_by_id:
            errors.append(f"{platform}: missing publication image: {image_id}")
    for image_id in evidence_by_id:
        if image_id not in expected_ids:
            errors.append(f"{platform}: unexpected publication image: {image_id}")

    for ordinal, image_id in enumerate(expected_ids, start=1):
        item = evidence_by_id.get(image_id)
        if item is None:
            continue
        if item.get("expectedOrdinal") != ordinal:
            errors.append(f"{image_id}: expected ordinal mismatch")
        if item.get("observedOrdinal") != ordinal:
            errors.append(f"{image_id}: observed order mismatch")
        if item.get("verified") is not True:
            errors.append(f"{image_id}: publication image is not verified")
        asset_id = item.get("platformAssetId")
        public_url = item.get("publicUrl")
        has_asset = isinstance(asset_id, str) and bool(asset_id)
        has_url = public_url is not None and _is_sanitized_http_url(public_url)
        if not has_asset and not has_url:
            errors.append(f"{image_id}: platform asset evidence is required")
        if public_url is not None and not has_url:
            errors.append(f"{image_id}: image publicUrl is not sanitized")
        diagnostic = item.get("diagnostic")
        if not isinstance(diagnostic, str) or len(diagnostic) > 500:
            errors.append(f"{image_id}: diagnostic must be at most 500 characters")
    return errors


def _markdown_cell(value: object) -> str:
    return (
        ""
        if value is None
        else str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")
    )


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
            isinstance(item, dict)
            and item.get("verified") is True
            and item.get("expectedOrdinal") == item.get("observedOrdinal")
            for item in images
        )
        image_status = "图片顺序已验证" if verified else "not_checked"
        diagnostic = "; ".join(
            str(item["diagnostic"])
            for item in images
            if isinstance(item, dict) and item.get("diagnostic")
        )
        values = (
            label,
            record.get("status", "not_requested")
            if isinstance(record, dict)
            else "not_requested",
            record.get("contentId") if isinstance(record, dict) else None,
            record.get("publicUrl") if isinstance(record, dict) else None,
            record.get("publishedAt") if isinstance(record, dict) else None,
            image_status,
            record.get("declaration") if isinstance(record, dict) else None,
            diagnostic,
        )
        rows.append("| " + " | ".join(_markdown_cell(value) for value in values) + " |")
    return "\n".join(rows) + "\n"
