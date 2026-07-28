#!/usr/bin/env python3
"""Validate a publish-hotspot-content package before delivery or publishing."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


REQUIRED_FILES = (
    "research.md",
    "wechat.md",
    "toutiao.md",
    "xiaohongshu.md",
    "publish-status.md",
)
PLACEHOLDERS = ("最终标题", "待填写", "<topic", "<title", "TODO", "{{")
TOPIC_STRATEGY_MARKER = "话题策略版本：dynamic-5-v1"
NATIVE_TOPIC_LINE = re.compile(
    r"^\s*原生话题：([^|\r\n]+)\|([0-9]+)\|([^|\r\n]+)\s*$",
    re.MULTILINE,
)


def visible_length(markdown: str) -> int:
    text = re.sub(r"<!--[\s\S]*?-->", "", markdown)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[`>*_~|\-]", "", text)
    return len(re.sub(r"\s+", "", text))


def validate_native_topic_plan(markdown: str) -> list[str]:
    errors: list[str] = []
    if TOPIC_STRATEGY_MARKER not in markdown:
        return ["toutiao.md 缺少动态 5 话题策略标记"]

    topics = [
        (name.strip(), topic_id.strip(), rationale.strip())
        for name, topic_id, rationale in NATIVE_TOPIC_LINE.findall(markdown)
    ]
    if len(topics) != 5:
        errors.append(f"头条原生话题为 {len(topics)} 个，要求恰好 5 个")
        return errors

    names = [name for name, _, _ in topics]
    topic_ids = [topic_id for _, topic_id, _ in topics]
    if len(set(names)) != 5:
        errors.append("头条原生话题名称必须唯一")
    if len(set(topic_ids)) != 5:
        errors.append("头条原生话题平台 ID 必须唯一")
    if any(not rationale for _, _, rationale in topics):
        errors.append("每个头条原生话题都必须记录平台热度依据")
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
        name: (package / name).read_text(encoding="utf-8") for name in REQUIRED_FILES
    }
    for name, content in contents.items():
        found = next((token for token in PLACEHOLDERS if token in content), None)
        if found:
            errors.append(f"{name} 仍含占位内容：{found}")

    toutiao = contents["toutiao.md"]
    errors.extend(validate_native_topic_plan(toutiao))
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
