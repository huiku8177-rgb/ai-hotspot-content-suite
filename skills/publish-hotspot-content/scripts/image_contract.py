"""Canonical image-manifest validation shared by all publishing adapters."""
from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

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
