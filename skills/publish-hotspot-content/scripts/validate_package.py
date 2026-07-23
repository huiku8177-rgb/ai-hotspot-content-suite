#!/usr/bin/env python3
"""Validate a publish-hotspot-content package before delivery or publishing."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from evidence_contract import load_evidence, validate_evidence
from render_research import render_research

REQUIRED_FILES = (
    "evidence.json",
    "research.md",
    "wechat.md",
    "toutiao.md",
    "xiaohongshu.md",
    "publish-status.md",
)
PLACEHOLDERS = ("最终标题", "待填写", "<topic", "<title", "TODO", "{{")
EVIDENCE_COMMENT = re.compile(r"<!--\s*evidence\s*:\s*(.*?)\s*-->", re.DOTALL)


def visible_length(markdown: str) -> int:
    text = re.sub(r"<!--[\s\S]*?-->", "", markdown)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[`>*_~|\-]", "", text)
    return len(re.sub(r"\s+", "", text))


def validate_toutiao_traces(toutiao: str, evidence: dict[str, object]) -> list[str]:
    """Ensure each Toutiao H2 section carries one traceable evidence comment."""
    errors: list[str] = []
    headings = list(re.finditer(r"^##\s+\S.*$", toutiao, flags=re.MULTILINE))
    traces_by_section: list[list[re.Match[str]]] = [[] for _ in headings]
    known_ids = {
        record["id"]
        for collection in ("facts", "quotes")
        for record in evidence[collection]  # type: ignore[index]
        if isinstance(record, dict) and isinstance(record.get("id"), str)
    }

    for trace in EVIDENCE_COMMENT.finditer(toutiao):
        section_index = next(
            (
                index
                for index, heading in enumerate(headings)
                if heading.start() <= trace.start()
                < (headings[index + 1].start() if index + 1 < len(headings) else len(toutiao))
            ),
            None,
        )
        if section_index is None:
            errors.append("evidence trace is outside a Toutiao H2 section")
            continue
        traces_by_section[section_index].append(trace)
        identifiers = [identifier.strip() for identifier in trace.group(1).split(",")]
        if not identifiers or any(not identifier for identifier in identifiers):
            errors.append("Toutiao evidence trace must list at least one ID")
            continue
        for identifier in identifiers:
            if identifier not in known_ids:
                errors.append(f"Toutiao evidence trace references unknown ID: {identifier}")

    for index, heading in enumerate(headings):
        trace_count = len(traces_by_section[index])
        if trace_count == 0:
            errors.append(f"Toutiao H2 section lacks an evidence trace: {heading.group(0)}")
        elif trace_count > 1:
            errors.append(
                f"Toutiao H2 section has {trace_count} evidence traces; exactly one is required: {heading.group(0)}"
            )
    return errors


def validate(package: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    for name in REQUIRED_FILES:
        if not (package / name).is_file():
            errors.append(f"缺少必需文件：{name}")
    if errors:
        return errors, warnings

    contents = {
        name: (package / name).read_text(encoding="utf-8")
        for name in REQUIRED_FILES
        if name != "evidence.json"
    }
    for name, content in contents.items():
        found = next((token for token in PLACEHOLDERS if token in content), None)
        if found:
            errors.append(f"{name} 仍含占位内容：{found}")

    try:
        evidence = load_evidence(package / "evidence.json")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        errors.append(f"evidence.json is invalid: {error}")
    else:
        evidence_errors, evidence_warnings = validate_evidence(evidence)
        errors.extend(f"evidence.json is invalid: {error}" for error in evidence_errors)
        warnings.extend(f"evidence.json: {warning}" for warning in evidence_warnings)
        if not evidence_errors:
            if contents["research.md"] != render_research(evidence):
                errors.append("research.md does not match rendered evidence.json")
            errors.extend(validate_toutiao_traces(contents["toutiao.md"], evidence))

    toutiao = contents["toutiao.md"]
    title = re.search(r"^#\s+(.+)$", toutiao, flags=re.MULTILINE)
    if not title or not title.group(1).strip():
        errors.append("toutiao.md 缺少一级标题")

    body_length = visible_length(toutiao)
    if body_length < 1800 or body_length > 4500:
        errors.append(f"头条正文可见字符数为 {body_length}，硬范围应为 1800—4500")
    elif body_length < 2500 or body_length > 4000:
        warnings.append(f"头条正文可见字符数为 {body_length}，常规目标为 2500—4000")

    heading_count = len(re.findall(r"^##\s+\S", toutiao, flags=re.MULTILINE))
    if not 4 <= heading_count <= 6:
        errors.append(f"头条正文二级标题为 {heading_count} 个，要求 4—6 个")

    image_refs = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", toutiao)
    if not 3 <= len(image_refs) <= 5:
        errors.append(f"头条正文图片引用为 {len(image_refs)} 张，要求 3—5 张，封面不计入")
    for ref in image_refs:
        clean_ref = ref.strip().split()[0].strip("<>")
        if re.match(r"^[a-z]+://", clean_ref, flags=re.IGNORECASE):
            errors.append(f"头条正文图片必须使用内容包内相对路径：{clean_ref}")
        elif not (package / clean_ref).is_file():
            errors.append(f"头条正文图片不存在：{clean_ref}")

    wechat_length = visible_length(contents["wechat.md"])
    if wechat_length > 0:
        ratio = body_length / wechat_length
        if ratio < 0.70 or ratio > 0.85:
            warnings.append(f"头条/微信篇幅比为 {ratio:.0%}，常规目标为 70%—85%")

    return errors, warnings


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path, help="内容包目录")
    args = parser.parse_args()

    package = args.package.resolve()
    errors, warnings = validate(package)
    for message in warnings:
        print(f"WARN {message}")
    for message in errors:
        print(f"FAIL {message}")
    if errors:
        print(f"validation_failed={len(errors)}")
        return 1
    print("PASS 内容包结构与头条图文质量门槛通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
