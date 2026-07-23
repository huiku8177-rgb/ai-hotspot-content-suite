#!/usr/bin/env python3
"""Derive a safe public Toutiao body from an auditable Markdown draft."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


INTERNAL_SOURCE_SECTION = re.compile(
    r"<!--\s*internal-sources:start\s*-->.*?<!--\s*internal-sources:end\s*-->",
    re.DOTALL,
)
HTML_COMMENT = re.compile(r"<!--[\s\S]*?-->")
INTERNAL_ID = re.compile(r"\b[FSQIU]\d{3}\b")


def clean_publish_body(markdown: str) -> str:
    """Remove package-only metadata while retaining visible public Markdown."""
    cleaned = INTERNAL_SOURCE_SECTION.sub("", markdown)
    cleaned = HTML_COMMENT.sub("", cleaned)
    cleaned = re.sub(r"\n{4,}", "\n\n\n", cleaned)

    leaked_identifier = INTERNAL_ID.search(cleaned)
    if leaked_identifier:
        raise ValueError(
            f"publishing body contains internal identifier: {leaked_identifier.group(0)}"
        )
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
