#!/usr/bin/env python3
"""Derive a safe public Toutiao body from an auditable Markdown draft."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from image_contract import extract_public_images

INTERNAL_SOURCE_SECTION = re.compile(
    r"<!--\s*internal-sources:start\s*-->.*?<!--\s*internal-sources:end\s*-->",
    re.DOTALL,
)
INTERNAL_SOURCE_MARKER = re.compile(r"<!--\s*internal-sources:(start|end)\s*-->")
HTML_COMMENT = re.compile(r"<!--[\s\S]*?-->")
INTERNAL_ID = re.compile(r"[FSQIU]\d{3}")
INTERNAL_SECTION_HEADING = re.compile(
    r"^#{1,6}\s+(原始信源清单|证据账本|研究底稿)\s*$", re.MULTILINE
)
EVIDENCE_LEDGER_JSON = (
    re.compile(r'"schemaVersion"\s*:'),
    re.compile(r'"sources"\s*:'),
)


def validate_internal_source_markers(markdown: str) -> None:
    """Reject source-section delimiters unless they form ordered pairs."""
    expecting_start = True
    for marker in INTERNAL_SOURCE_MARKER.finditer(markdown):
        kind = marker.group(1)
        if (kind == "start") != expecting_start:
            raise ValueError("malformed internal-sources markers")
        expecting_start = not expecting_start
    if not expecting_start:
        raise ValueError("unbalanced internal-sources markers")


def clean_publish_body(markdown: str) -> str:
    """Remove package-only metadata while retaining visible public Markdown."""
    before_images = [(image.alt, image.path) for image in extract_public_images(markdown)]
    validate_internal_source_markers(markdown)
    cleaned = INTERNAL_SOURCE_SECTION.sub("", markdown)
    cleaned = HTML_COMMENT.sub("", cleaned)
    cleaned = re.sub(
        r"^(#{1,6}\s+.*?)\s+\{#[a-z0-9-]+\}\s*$",
        r"\1",
        cleaned,
        flags=re.MULTILINE,
    )
    if "<!--" in cleaned or "-->" in cleaned:
        raise ValueError("publishing body contains malformed HTML comment marker")
    cleaned = re.sub(r"\n{5,}", "\n\n\n", cleaned)

    leaked_section = INTERNAL_SECTION_HEADING.search(cleaned)
    if leaked_section:
        raise ValueError(
            f"publishing body contains leaked internal section: {leaked_section.group(1)}"
        )
    if all(pattern.search(cleaned) for pattern in EVIDENCE_LEDGER_JSON):
        raise ValueError("publishing body contains leaked evidence ledger JSON")
    leaked_identifier = INTERNAL_ID.search(cleaned)
    if leaked_identifier:
        raise ValueError(
            f"publishing body contains internal identifier: {leaked_identifier.group(0)}"
        )
    after_images = [(image.alt, image.path) for image in extract_public_images(cleaned)]
    if before_images != after_images:
        raise ValueError("publishing body changed manifest-bound image placement")
    return cleaned


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="auditable toutiao.md source")
    parser.add_argument("output", type=Path, help="clean publishing body path")
    args = parser.parse_args()

    source = args.source.resolve()
    output = args.output.resolve()
    if source == output:
        print("source and output paths must differ", file=sys.stderr)
        return 1

    try:
        cleaned = clean_publish_body(source.read_text(encoding="utf-8"))
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(cleaned, encoding="utf-8")
    except (OSError, UnicodeDecodeError, ValueError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
