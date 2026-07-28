import hashlib
import struct
import zlib
from pathlib import Path


def write_png(path: Path, width: int = 1, height: int = 1) -> None:
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(kind: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(kind + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)

    rows = b"".join(b"\x00" + (b"\x20\x40\x80" * width) for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def refresh_artifact(entry: dict[str, object], package: Path) -> None:
    path = package / str(entry["file"])
    data = path.read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    entry.update(width=width, height=height, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def generated_manifest(relative: str = "images/wechat/wechat-cover-01.png") -> dict[str, object]:
    return {
        "schemaVersion": 1,
        "topicSlug": "artifact-test",
        "visualTheme": {"style": "editorial", "palette": ["#000000"], "avoid": []},
        "generator": {
            "repository": "https://github.com/huiku8177-rgb/generic-image-provider-mcp",
            "version": "1.0.3",
            "commit": "a" * 40,
        },
        "images": [{
            "id": "wechat-cover-01",
            "platform": "wechat",
            "kind": "cover",
            "file": relative,
            "role": "cover",
            "alt": "cover",
            "prompt": "editorial cover",
            "targetSize": {"width": 900, "height": 500},
            "status": "generated",
        }],
        "exceptions": [],
    }
