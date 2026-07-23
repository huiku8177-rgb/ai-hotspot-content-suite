"""Render the validated evidence ledger as a deterministic research report."""

from __future__ import annotations

import sys
from pathlib import Path

from evidence_contract import load_evidence, validate_evidence


def _identifier_key(record: object) -> tuple[str, int]:
    identifier = record if isinstance(record, str) else record.get("id", "") if isinstance(record, dict) else ""
    if not isinstance(identifier, str):
        return "", 0
    return identifier[:1], int(identifier[1:]) if identifier[1:].isdigit() else 0


def _markdown(value: object) -> str:
    normalized = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return normalized.replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")


def _source_ids(value: object) -> str:
    return ", ".join(str(item) for item in sorted(value, key=_identifier_key)) if isinstance(value, list) else ""


def _timeline_key(event: object) -> tuple[str, str, tuple[tuple[str, int], ...]]:
    if not isinstance(event, dict):
        return "", "", ()
    fact_ids = event.get("factIds", [])
    identifiers = tuple(_identifier_key(item) for item in sorted(fact_ids, key=_identifier_key)) if isinstance(fact_ids, list) else ()
    return str(event.get("occurredAt", "")), str(event.get("event", "")), identifiers


def _table(headers: tuple[str, ...], rows: list[tuple[object, ...]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
        *("| " + " | ".join(_markdown(cell) for cell in row) + " |" for row in rows),
    ]


def render_research(evidence: dict[str, object]) -> str:
    """Return the fixed-layout Markdown derivative of a validated evidence ledger."""
    topic = evidence["topic"]
    collection = evidence["collection"]
    briefs = evidence["platformBriefs"]
    assert isinstance(topic, dict) and isinstance(collection, dict) and isinstance(briefs, dict)
    sources = sorted(evidence["sources"], key=_identifier_key)  # type: ignore[arg-type]
    facts = sorted(evidence["facts"], key=_identifier_key)  # type: ignore[arg-type]
    quotes = sorted(evidence["quotes"], key=_identifier_key)  # type: ignore[arg-type]
    inferences = sorted(evidence["inferences"], key=_identifier_key)  # type: ignore[arg-type]
    uncertainties = sorted(evidence["uncertainties"], key=_identifier_key)  # type: ignore[arg-type]
    timeline = sorted(evidence["timeline"], key=_timeline_key)  # type: ignore[arg-type]

    lines = [
        "# 研究底稿", "", "## 选题元数据", "",
        f"- 选题：{_markdown(topic['title'])}",
        f"- 核心角度：{_markdown(topic['angle'])}",
        f"- 基础分：{_markdown(topic['baseScore'])}",
        f"- AI 优先分：{_markdown(topic['aiPriorityScore'])}",
        f"- 选择理由：{_markdown(topic['selectionReason'])}",
        f"- 抓取开始时间：{_markdown(collection['startedAt'])}",
        f"- 信息截止时间：{_markdown(collection['cutoffAt'])}", "",
        "## 候选池与去重", "",
        f"- AI HOT 候选数：{_markdown(collection['aihotCandidates'])}",
        f"- 综合渠道候选数：{_markdown(collection['generalCandidates'])}",
        f"- 去重说明：{_markdown(collection['deduplication'])}", "",
        "## 时间线", "",
    ]
    lines.extend(_table(("发生时间", "事件", "事实 ID"), [
        (event["occurredAt"], event["event"], _source_ids(event["factIds"])) for event in timeline
    ]))
    lines.extend(["", "## 已核验事实与来源", ""])
    lines.extend(_table(("ID", "事实", "原始信源", "交叉来源"), [
        (fact["id"], fact["claim"], fact["primarySourceId"], _source_ids(fact["corroboratingSourceIds"]))
        for fact in facts
    ]))
    lines.extend(["", "### 来源目录", ""])
    lines.extend(_table(("ID", "标题", "发布方", "发布时间", "链接", "证据摘录"), [
        (source["id"], source["title"], source["publisher"], source["publishedAt"], source["url"], source["evidenceExcerpt"])
        for source in sources
    ]))
    lines.extend(["", "## 引语", ""])
    lines.extend(_table(("ID", "引语", "来源 ID"), [
        (quote["id"], quote["text"], quote["sourceId"]) for quote in quotes
    ]))
    lines.extend(["", "## 推断与依据", ""])
    lines.extend(_table(("ID", "推断", "依据事实 ID"), [
        (inference["id"], inference["claim"], _source_ids(inference["factIds"])) for inference in inferences
    ]))
    lines.extend(["", "## 不确定信息和风险", ""])
    lines.extend(_table(("ID", "说明", "风险", "状态"), [
        (uncertainty["id"], uncertainty["description"], uncertainty["risk"], uncertainty["status"])
        for uncertainty in uncertainties
    ]))
    lines.extend(["", "## 三平台改写方向", ""])
    lines.extend(_table(("平台", "读者任务", "核心承诺", "改写方向"), [
        (platform, briefs[platform]["readerTask"], briefs[platform]["promise"], briefs[platform]["direction"])
        for platform in ("wechat", "toutiao", "xiaohongshu")
    ]))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    arguments = argv if argv is not None else sys.argv[1:]
    if len(arguments) != 2:
        print("Usage: python render_research.py evidence.json research.md")
        return 2
    try:
        evidence = load_evidence(Path(arguments[0]))
    except (OSError, ValueError) as error:
        print(f"FAIL {error}")
        return 1
    errors, warnings = validate_evidence(evidence)
    for warning in warnings:
        print(f"WARN {warning}")
    for error in errors:
        print(f"FAIL {error}")
    if errors:
        return 1
    Path(arguments[1]).write_text(render_research(evidence), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
