import copy
import sys
import unittest
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
SCRIPTS = REPOSITORY / "skills" / "publish-hotspot-content" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from evidence_contract import validate_evidence


def valid_evidence() -> dict[str, object]:
    sources = []
    for number, group in ((1, "official"), (2, "media-a"), (3, "media-b")):
        sources.append(
            {
                "id": f"S{number:03d}",
                "title": f"来源{number}",
                "publisher": f"发布方{number}",
                "url": f"https://example.com/source-{number}",
                "publishedAt": "2026-07-23T08:00:00+08:00",
                "retrievedAt": "2026-07-23T09:00:00+08:00",
                "kind": "primary" if number == 1 else "media",
                "independenceGroup": group,
                "evidenceExcerpt": f"支持事实的最短证据片段{number}",
            }
        )
    return {
        "schemaVersion": 1,
        "topic": {"title": "测试选题", "angle": "测试角度", "baseScore": 24,
                  "aiPriorityScore": 3, "selectionReason": "信息可核验且具有读者价值"},
        "collection": {"startedAt": "2026-07-23T07:00:00+08:00",
                       "cutoffAt": "2026-07-23T09:00:00+08:00",
                       "aihotCandidates": 8, "generalCandidates": 2,
                       "deduplication": "按主体、时间和关键动作去重"},
        "sources": sources,
        "timeline": [{"occurredAt": "2026-07-23T08:00:00+08:00", "event": "官方发布事件", "factIds": ["F001"]}],
        "facts": [{"id": "F001", "claim": "官方在指定时间发布事件", "importance": "key",
                   "status": "verified", "primarySourceId": "S001",
                   "corroboratingSourceIds": ["S002", "S003"]}],
        "quotes": [], "inferences": [], "uncertainties": [],
        "platformBriefs": {
            "wechat": {"readerTask": "理解背景", "promise": "获得完整解释", "direction": "长文"},
            "toutiao": {"readerTask": "快速了解", "promise": "获得事实和判断", "direction": "信息流"},
            "xiaohongshu": {"readerTask": "快速浏览", "promise": "获得一个观点", "direction": "图片卡"},
        },
    }


class EvidenceContractTests(unittest.TestCase):
    def assert_error(self, document: object, expected: str) -> None:
        errors, _ = validate_evidence(document)
        self.assertTrue(any(expected in error for error in errors), errors)

    def test_accepts_complete_key_fact_coverage(self) -> None:
        errors, warnings = validate_evidence(valid_evidence())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_rejects_missing_primary_source(self) -> None:
        document = valid_evidence()
        document["facts"][0]["primarySourceId"] = "S999"  # type: ignore[index]
        self.assert_error(document, "F001 primarySourceId")

    def test_rejects_primary_source_with_non_primary_kind(self) -> None:
        document = valid_evidence()
        document["sources"][0]["kind"] = "media"  # type: ignore[index]
        self.assert_error(document, "F001 primarySourceId")

    def test_rejects_wrong_required_field_types(self) -> None:
        document = valid_evidence()
        document["topic"]["title"] = 1  # type: ignore[index]
        document["collection"]["aihotCandidates"] = "8"  # type: ignore[index]
        document["platformBriefs"]["wechat"]["direction"] = []  # type: ignore[index]
        document["sources"][0]["kind"] = "other"  # type: ignore[index]
        document["facts"][0]["importance"] = "other"  # type: ignore[index]
        document["timeline"][0]["event"] = 1  # type: ignore[index]
        document["quotes"] = [{"id": "Q001", "text": 1, "sourceId": "S001"}]
        document["inferences"] = [{"id": "I001", "claim": 1, "factIds": "F001"}]
        document["uncertainties"] = [{"id": "U001", "description": 1, "risk": "other", "status": "other"}]
        for expected in ("topic title", "collection aihotCandidates", "platformBriefs wechat direction",
                         "S001 kind", "F001 importance", "timeline[0] event", "Q001 text",
                         "I001 claim", "U001 description", "U001 risk", "U001 status"):
            self.assert_error(document, expected)

    def test_rejects_boolean_schema_version(self) -> None:
        document = valid_evidence()
        document["schemaVersion"] = True
        self.assert_error(document, "schemaVersion")

    def test_rejects_unsupported_schema_versions(self) -> None:
        for version in (0, 2, -1):
            with self.subTest(version=version):
                document = valid_evidence()
                document["schemaVersion"] = version
                self.assert_error(document, "schemaVersion")

    def test_rejects_fewer_than_two_corroborating_sources(self) -> None:
        document = valid_evidence()
        document["facts"][0]["corroboratingSourceIds"] = ["S002"]  # type: ignore[index]
        self.assert_error(document, "F001 corroboratingSourceIds")

    def test_rejects_sources_from_same_independence_group(self) -> None:
        document = valid_evidence()
        document["sources"][2]["independenceGroup"] = "media-a"  # type: ignore[index]
        self.assert_error(document, "F001 independenceGroup")

    def test_accepts_more_than_two_independent_corroborating_sources(self) -> None:
        document = valid_evidence()
        extra_source = copy.deepcopy(document["sources"][2])  # type: ignore[index]
        extra_source.update(
            {
                "id": "S004",
                "title": "来源4",
                "publisher": "发布方4",
                "url": "https://example.com/source-4",
                "independenceGroup": "media-c",
                "evidenceExcerpt": "支持事实的最短证据片段4",
            }
        )
        document["sources"].append(extra_source)  # type: ignore[index]
        document["facts"][0]["corroboratingSourceIds"].append("S004")  # type: ignore[index]

        errors, warnings = validate_evidence(document)

        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_accepts_supporting_fact_with_zero_or_one_corroborator(self) -> None:
        for corroborating in ([], ["S002"]):
            with self.subTest(corroborating=corroborating):
                document = valid_evidence()
                document["facts"][0]["importance"] = "supporting"  # type: ignore[index]
                document["facts"][0]["corroboratingSourceIds"] = corroborating  # type: ignore[index]

                errors, warnings = validate_evidence(document)

                self.assertEqual(errors, [])
                self.assertEqual(warnings, [])

    def test_rejects_unknown_supporting_fact_corroborator(self) -> None:
        document = valid_evidence()
        document["facts"][0]["importance"] = "supporting"  # type: ignore[index]
        document["facts"][0]["corroboratingSourceIds"] = ["S999"]  # type: ignore[index]

        self.assert_error(
            document, "F001 corroboratingSourceIds 必须引用已知 source"
        )

    def test_rejects_duplicate_ids(self) -> None:
        document = valid_evidence()
        duplicate = copy.deepcopy(document["sources"][0])  # type: ignore[index]
        document["sources"].append(duplicate)  # type: ignore[index]
        self.assert_error(document, "S001 id")

    def test_rejects_invalid_url_or_timestamp(self) -> None:
        document = valid_evidence()
        document["sources"][0]["url"] = "ftp://example.com/source-1"  # type: ignore[index]
        document["sources"][0]["publishedAt"] = "not-a-timestamp"  # type: ignore[index]
        self.assert_error(document, "S001 url")
        self.assert_error(document, "S001 publishedAt")

    def test_rejects_date_only_and_timezone_less_timestamps(self) -> None:
        document = valid_evidence()
        document["sources"][0]["publishedAt"] = "2026-07-23"  # type: ignore[index]
        document["timeline"][0]["occurredAt"] = "2026-07-23T08:00:00"  # type: ignore[index]
        self.assert_error(document, "S001 publishedAt")
        self.assert_error(document, "timeline[0] occurredAt")

    def test_rejects_unknown_fact_reference(self) -> None:
        document = valid_evidence()
        document["timeline"][0]["factIds"] = ["F999"]  # type: ignore[index]
        self.assert_error(document, "timeline[0] factIds")

    def test_rejects_inference_without_fact_ids(self) -> None:
        document = valid_evidence()
        document["inferences"] = [{"id": "I001", "claim": "基于事实的判断", "factIds": []}]

        self.assert_error(document, "I001 factIds")

    def test_rejects_unresolved_high_risk_uncertainty(self) -> None:
        document = valid_evidence()
        document["uncertainties"] = [{"id": "U001", "description": "尚未确认", "risk": "high", "status": "unresolved"}]
        self.assert_error(document, "U001 status")

    def test_rejects_open_high_risk_uncertainty(self) -> None:
        document = valid_evidence()
        document["uncertainties"] = [
            {"id": "U001", "description": "尚未确认", "risk": "high", "status": "open"}
        ]
        self.assert_error(document, "U001 status")

    def test_warns_when_evidence_excerpt_exceeds_300_characters(self) -> None:
        document = valid_evidence()
        document["sources"][0]["evidenceExcerpt"] = "证" * 301  # type: ignore[index]
        errors, warnings = validate_evidence(document)
        self.assertEqual(errors, [])
        self.assertTrue(any("S001 evidenceExcerpt" in warning for warning in warnings), warnings)


if __name__ == "__main__":
    unittest.main()
