"""Machine-readable evidence-ledger validation for article packages."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse


REQUIRED_TOP_LEVEL_KEYS = (
    "schemaVersion", "topic", "collection", "sources", "timeline", "facts",
    "quotes", "inferences", "uncertainties", "platformBriefs",
)
ID_PATTERNS = {
    "sources": re.compile(r"S\d{3}\Z"), "facts": re.compile(r"F\d{3}\Z"),
    "quotes": re.compile(r"Q\d{3}\Z"), "inferences": re.compile(r"I\d{3}\Z"),
    "uncertainties": re.compile(r"U\d{3}\Z"),
}


def load_evidence(path: Path) -> dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    if not isinstance(document, dict):
        raise ValueError("evidence.json \u9876\u5c42\u5fc5\u987b\u662f\u5bf9\u8c61")
    return document


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_iso_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _is_valid_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.netloc)
        and parsed.hostname is not None
        and not parsed.hostname.endswith(".invalid")
    )


def _require(record: dict[str, object], label: str, fields: tuple[str, ...], errors: list[str]) -> None:
    for field in fields:
        value = record.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"{label} {field} \u7f3a\u5931")


def _strings(record: dict[str, object], label: str, fields: tuple[str, ...], errors: list[str]) -> None:
    for field in fields:
        if not isinstance(record.get(field), str):
            errors.append(f"{label} {field} \u5fc5\u987b\u662f\u5b57\u7b26\u4e32")


def _integers(record: dict[str, object], label: str, fields: tuple[str, ...], errors: list[str]) -> None:
    for field in fields:
        if not _is_integer(record.get(field)):
            errors.append(f"{label} {field} \u5fc5\u987b\u662f\u6574\u6570")


def _choice(record: dict[str, object], label: str, field: str, allowed: set[str], errors: list[str]) -> None:
    if record.get(field) not in allowed:
        errors.append(f"{label} {field} \u53d6\u503c\u65e0\u6548")


def _indexes(document: dict[str, object], errors: list[str]) -> dict[str, dict[str, dict[str, object]]]:
    result: dict[str, dict[str, dict[str, object]]] = {}
    for collection, pattern in ID_PATTERNS.items():
        records = document.get(collection)
        index: dict[str, dict[str, object]] = {}
        if not isinstance(records, list):
            errors.append(f"{collection} \u5fc5\u987b\u662f\u6570\u7ec4")
        else:
            for position, record in enumerate(records):
                if not isinstance(record, dict):
                    errors.append(f"{collection}[{position}] \u5fc5\u987b\u662f\u5bf9\u8c61")
                    continue
                identifier = record.get("id")
                if not isinstance(identifier, str) or not pattern.fullmatch(identifier):
                    errors.append(f"{collection}[{position}] id \u683c\u5f0f\u65e0\u6548")
                elif identifier in index:
                    errors.append(f"{identifier} id \u91cd\u590d")
                else:
                    index[identifier] = record
        result[collection] = index
    return result


def validate_evidence(document: object) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(document, dict):
        return ["evidence.json \u9876\u5c42\u5fc5\u987b\u662f\u5bf9\u8c61"], warnings
    for key in REQUIRED_TOP_LEVEL_KEYS:
        if key not in document:
            errors.append(f"evidence.json \u7f3a\u5c11\u9876\u5c42\u5b57\u6bb5 {key}")
    if errors:
        return errors, warnings
    if not _is_integer(document["schemaVersion"]) or document["schemaVersion"] != 1:
        errors.append("schemaVersion \u5fc5\u987b\u662f\u6574\u6570 1")
    for key in ("topic", "collection", "platformBriefs"):
        if not isinstance(document[key], dict):
            errors.append(f"{key} \u5fc5\u987b\u662f\u5bf9\u8c61")
    indexes = _indexes(document, errors)

    topic = document["topic"]
    if isinstance(topic, dict):
        _require(topic, "topic", ("title", "angle", "baseScore", "aiPriorityScore", "selectionReason"), errors)
        _strings(topic, "topic", ("title", "angle", "selectionReason"), errors)
        _integers(topic, "topic", ("baseScore", "aiPriorityScore"), errors)
    collection = document["collection"]
    if isinstance(collection, dict):
        _require(collection, "collection", ("startedAt", "cutoffAt", "aihotCandidates", "generalCandidates", "deduplication"), errors)
        _strings(collection, "collection", ("startedAt", "cutoffAt", "deduplication"), errors)
        _integers(collection, "collection", ("aihotCandidates", "generalCandidates"), errors)
        for field in ("startedAt", "cutoffAt"):
            if not _is_iso_timestamp(collection.get(field)):
                errors.append(f"collection {field} \u5fc5\u987b\u662f ISO-8601 \u65f6\u95f4")
    briefs = document["platformBriefs"]
    if isinstance(briefs, dict):
        for platform in ("wechat", "toutiao", "xiaohongshu"):
            label = f"platformBriefs {platform}"
            brief = briefs.get(platform)
            if not isinstance(brief, dict):
                errors.append(f"{label} \u5fc5\u987b\u662f\u5bf9\u8c61")
            else:
                _require(brief, label, ("readerTask", "promise", "direction"), errors)
                _strings(brief, label, ("readerTask", "promise", "direction"), errors)

    sources = indexes["sources"]
    for identifier, source in sources.items():
        fields = ("title", "publisher", "url", "publishedAt", "retrievedAt", "kind", "independenceGroup", "evidenceExcerpt")
        _require(source, identifier, fields, errors)
        _strings(source, identifier, fields, errors)
        _choice(source, identifier, "kind", {"primary", "media", "social"}, errors)
        if not _is_valid_url(source.get("url")):
            errors.append(f"{identifier} url \u5fc5\u987b\u662f\u6709\u6548 HTTP/HTTPS URL")
        for field in ("publishedAt", "retrievedAt"):
            if not _is_iso_timestamp(source.get(field)):
                errors.append(f"{identifier} {field} \u5fc5\u987b\u662f ISO-8601 \u65f6\u95f4")
        excerpt = source.get("evidenceExcerpt")
        if isinstance(excerpt, str) and len(excerpt) > 300:
            warnings.append(f"{identifier} evidenceExcerpt \u8d85\u8fc7 300 \u5b57\u7b26")

    facts = indexes["facts"]
    for identifier, fact in facts.items():
        _require(fact, identifier, ("claim", "importance", "status", "primarySourceId", "corroboratingSourceIds"), errors)
        _strings(fact, identifier, ("claim", "importance", "status", "primarySourceId"), errors)
        _choice(fact, identifier, "importance", {"key", "supporting"}, errors)
        _choice(fact, identifier, "status", {"verified"}, errors)
        primary = fact.get("primarySourceId")
        corroborating = fact.get("corroboratingSourceIds")
        if not isinstance(primary, str) or primary not in sources:
            errors.append(f"{identifier} primarySourceId \u5fc5\u987b\u5f15\u7528\u5df2\u77e5 source")
        elif sources[primary].get("kind") != "primary":
            errors.append(f"{identifier} primarySourceId \u5fc5\u987b\u5f15\u7528 kind=primary \u7684 source")
        if not isinstance(corroborating, list):
            errors.append(f"{identifier} corroboratingSourceIds \u5fc5\u987b\u662f\u6570\u7ec4")
            continue
        references_resolve = all(
            isinstance(item, str) and item in sources for item in corroborating
        )
        if not references_resolve:
            errors.append(f"{identifier} corroboratingSourceIds \u5fc5\u987b\u5f15\u7528\u5df2\u77e5 source")
        if fact.get("importance") == "key":
            if len(corroborating) < 2:
                errors.append(f"{identifier} corroboratingSourceIds \u81f3\u5c11\u9700\u8981\u4e24\u4e2a\u6765\u6e90")
            elif references_resolve and isinstance(primary, str) and primary in sources:
                source_ids = [primary, *corroborating]
                if len(set(source_ids)) != len(source_ids):
                    errors.append(f"{identifier} corroboratingSourceIds \u5fc5\u987b\u5f7c\u6b64\u4e0d\u540c\u4e14\u4e0d\u540c\u4e8e primarySourceId")
                groups = {str(sources[item].get("independenceGroup")) for item in source_ids}
                if len(groups) != len(source_ids):
                    errors.append(f"{identifier} independenceGroup \u5fc5\u987b\u5728\u6240\u6709\u5f15\u7528\u6765\u6e90\u95f4\u4e92\u76f8\u72ec\u7acb")

    timeline = document["timeline"]
    if not isinstance(timeline, list):
        errors.append("timeline \u5fc5\u987b\u662f\u6570\u7ec4")
    else:
        for position, event in enumerate(timeline):
            label = f"timeline[{position}]"
            if not isinstance(event, dict):
                errors.append(f"{label} \u5fc5\u987b\u662f\u5bf9\u8c61")
                continue
            _require(event, label, ("occurredAt", "event", "factIds"), errors)
            _strings(event, label, ("occurredAt", "event"), errors)
            if not _is_iso_timestamp(event.get("occurredAt")):
                errors.append(f"{label} occurredAt \u5fc5\u987b\u662f ISO-8601 \u65f6\u95f4")
            fact_ids = event.get("factIds")
            if not isinstance(fact_ids, list) or not all(isinstance(item, str) and item in facts for item in fact_ids):
                errors.append(f"{label} factIds \u5fc5\u987b\u5f15\u7528\u5df2\u77e5 fact")

    for identifier, quote in indexes["quotes"].items():
        _require(quote, identifier, ("text", "sourceId"), errors)
        _strings(quote, identifier, ("text", "sourceId"), errors)
        if quote.get("sourceId") not in sources:
            errors.append(f"{identifier} sourceId \u5fc5\u987b\u5f15\u7528\u5df2\u77e5 source")
    for identifier, inference in indexes["inferences"].items():
        _require(inference, identifier, ("claim", "factIds"), errors)
        _strings(inference, identifier, ("claim",), errors)
        fact_ids = inference.get("factIds")
        if (
            not isinstance(fact_ids, list)
            or not fact_ids
            or not all(isinstance(item, str) and item in facts for item in fact_ids)
        ):
            errors.append(f"{identifier} factIds \u5fc5\u987b\u5f15\u7528\u5df2\u77e5 fact")
    for identifier, uncertainty in indexes["uncertainties"].items():
        _require(uncertainty, identifier, ("description", "risk", "status"), errors)
        _strings(uncertainty, identifier, ("description", "risk", "status"), errors)
        _choice(uncertainty, identifier, "risk", {"low", "medium", "high"}, errors)
        _choice(uncertainty, identifier, "status", {"open", "resolved", "unresolved"}, errors)
        if uncertainty.get("risk") == "high" and uncertainty.get("status") != "resolved":
            errors.append(f"{identifier} status \u9ad8\u98ce\u9669\u4e0d\u786e\u5b9a\u6027\u5fc5\u987b resolved")
    return errors, warnings
