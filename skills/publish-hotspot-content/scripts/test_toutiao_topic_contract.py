import sys
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from validate_package import validate_native_topic_plan


class TestToutiaoTopicContract(unittest.TestCase):
    def test_rejects_fewer_than_five_native_topics(self):
        markdown = """<!--
话题策略版本：dynamic-5-v1
原生话题：人工智能|5500688358|头条站内热度证据
原生话题：AI智能体|1766526223235115|头条站内热度证据
-->"""

        errors = validate_native_topic_plan(markdown)

        self.assertTrue(any("恰好 5 个" in error for error in errors))

    def test_accepts_five_unique_resolved_native_topics(self):
        markdown = """<!--
话题策略版本：dynamic-5-v1
原生话题：话题一|1001|热榜或同题高传播样本
原生话题：话题二|1002|热榜或同题高传播样本
原生话题：话题三|1003|热榜或同题高传播样本
原生话题：话题四|1004|热榜或同题高传播样本
原生话题：话题五|1005|热榜或同题高传播样本
-->"""

        self.assertEqual(validate_native_topic_plan(markdown), [])


if __name__ == "__main__":
    unittest.main()
