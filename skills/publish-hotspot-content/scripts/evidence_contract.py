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
    "sources": re.compile(r"S\d{3}\Z"),
    "facts": re.compile(r"F\d{3}\Z"),
    "quotes": re.compile(r"Q\d{3}\Z"),
    "inferences": re.compile(r"I\d{3}\Z"),
    "uncertainties": re.compile(r"U\d{3}\Z"),
}


def load_evidence(path: Path) -> dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        document = json.load(handle)
    if not isinstance(document, dict):
        raise ValueError("evidence.json 顶层必须是对象")
    return document


def _is_iso_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value:
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def _is_valid_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc) and not parsed.hostname.endswith(".invalid") if parsed.hostname else False


def _index_records(document: dict[str, object], errors: list[str]) -> dict[str, dict[str, dict[str, object]]]:
    indexes: dict[str, dict[str, dict[str, object]]] = {}
    for collection, pattern in ID_PATTERNS.items():
        records = document.get(collection)
        index: dict[str, dict[str, object]] = {}
        if not isinstance(records, list):
            errors.append(f"{collection} 必须是数组")
            indexes[collection] = index
            continue
        for position, record in enumerate(records):
            if not isinstance(record, dict):
                errors.append(f"{collection}[{position}] 必须是对象")
                continue
            identifier = record.get("id")
            if not isinstance(identifier, str) or not pattern.fullmatch(identifier):
                errors.append(f"{collection}[{position}] id 格式无效")
                continue
            if identifier in index:
                errors.append(f"{identifier} id 重复")
                continue
            index[identifier] = record
        indexes[collection] = index
    return indexes


def _require_fields(record: dict[str, object], identifier: str, fields: tuple[str, ...], errors: list[str]) -> None:
    for field in fields:
        value = record.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"{identifier} {field} 缺失")


def validate_evidence(document: object) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(document, dict):
        return ["evidence.json 顶层必须是对象"], warnings

    for key in REQUIRED_TOP_LEVEL_KEYS:
        if key not in document:
            errors.append(f"evidence.json 缺少顶层字段 {key}")
    if errors:
        return errors, warnings

    if not isinstance(document["schemaVersion"], int):
        errors.append("schemaVersion 必须是整数")
    for key in ("topic", "collection", "platformBriefs"):
        if not isinstance(document[key], dict):
            errors.append(f"{key} 必须是对象")
    indexes = _index_records(document, errors)

    sources = indexes["sources"]
    for identifier, source in sources.items():
        _require_fields(source, identifier, ("title", "publisher", "url", "publishedAt", "retrievedAt", "kind", "independenceGroup", "evidenceExcerpt"), errors)
        if not _is_valid_url(source.get("url")):
            errors.append(f"{identifier} url 必须是有效 HTTP/HTTPS URL")
        for field in ("publishedAt", "retrievedAt"):
            if not _is_iso_timestamp(source.get(field)):
                errors.append(f"{identifier} {field} 必须是 ISO-8601 时间")
        excerpt = source.get("evidenceExcerpt")
        if isinstance(excerpt, str) and len(excerpt) > 300:
            warnings.append(f"{identifier} evidenceExcerpt 超过 300 字符")

    facts = indexes["facts"]
    for identifier, fact in facts.items():
        _require_fields(fact, identifier, ("claim", "importance", "status", "primarySourceId", "corroboratingSourceIds"), errors)
        primary = fact.get("primarySourceId")
        corroborating = fact.get("corroboratingSourceIds")
        if not isinstance(primary, str) or primary not in sources:
            errors.append(f"{identifier} primarySourceId 必须引用已知 source")
        if not isinstance(corroborating, list) or len(corroborating) < 2:
            errors.append(f"{identifier} corroboratingSourceIds 至少需要两个来源")
            continue
        if not all(isinstance(source_id, str) and source_id in sources for source_id in corroborating):
            errors.append(f"{identifier} corroboratingSourceIds 必须引用已知 source")
            continue
        source_ids = [primary, *corroborating] if isinstance(primary, str) else list(corroborating)
        if fact.get("importance") == "key":
            if len(set(source_ids)) != 3:
                errors.append(f"{identifier} corroboratingSourceIds 必须与 primarySourceId 构成三个不同来源")
            elif all(source_id in sources for source_id in source_ids):
                groups = {str(sources[source_id].get("independenceGroup")) for source_id in source_ids}
                if len(groups) != 3:
                    errors.append(f"{identifier} independenceGroup 必须有三个独立来源")

    timeline = document["timeline"]
    if not isinstance(timeline, list):
        errors.append("timeline 必须是数组")
    else:
        for position, event in enumerate(timeline):
            if not isinstance(event, dict):
                errors.append(f"timeline[{position}] 必须是对象")
                continue
            if not _is_iso_timestamp(event.get("occurredAt")):
                errors.append(f"timeline[{position}] occurredAt 必须是 ISO-8601 时间")
            fact_ids = event.get("factIds")
            if not isinstance(fact_ids, list) or not all(isinstance(fact_id, str) and fact_id in facts for fact_id in fact_ids):
                errors.append(f"timeline[{position}] factIds 必须引用已知 fact")

    for collection, field in (("quotes", "sourceId"), ("inferences", "factIds")):
        for identifier, record in indexes[collection].items():
            if collection == "quotes" and record.get(field) not in sources:
                errors.append(f"{identifier} {field} 必须引用已知 source")
            if collection == "inferences":
                fact_ids = record.get(field)
                if not isinstance(fact_ids, list) or not all(isinstance(item, str) and item in facts for item in fact_ids):
                    errors.append(f"{identifier} {field} 必须引用已知 fact")

    for identifier, uncertainty in indexes["uncertainties"].items():
        _require_fields(uncertainty, identifier, ("description", "risk", "status"), errors)
        if uncertainty.get("risk") == "high" and uncertainty.get("status") == "unresolved":
            errors.append(f"{identifier} status 高风险不确定性不得 unresolved")

    return errors, warnings
