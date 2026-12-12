import unittest

from config.ziwei_patterns import PATTERN_KEYWORDS
from core.method_selector import recommend_divination_methods


class ZiweiSelectorTests(unittest.TestCase):
    def test_catalog_names_route_to_ziwei_with_evidence(self):
        self.assertTrue(PATTERN_KEYWORDS)
        for name in PATTERN_KEYWORDS:
            with self.subTest(name=name):
                best = recommend_divination_methods(f"我有{name}吗")[0]
                self.assertEqual((best["key"], best["menu"]), ("ziwei", "10"))
                self.assertIn(name, best["hits"])
                self.assertIn("紫微格局核对", best["rule_hits"])

    def test_ziwei_intent_without_method_name(self):
        for question in (
            "根据出生时间排本命盘", "看当前大限", "空宫借星如何判断",
            "三奇嘉会", "三奇加会", "出生时辰已知，三奇嘉会，能成格吗",
            "我有机月同梁还是杀破狼", "想看看双禄朝垣", "看大限流年", "流年命宫在哪", "运限四化",
        ):
            with self.subTest(question=question):
                self.assertEqual(recommend_divination_methods(question)[0]["key"], "ziwei")

    def test_shared_terms_still_route_to_existing_methods(self):
        for question, key in (
            ("看八字格局", "bazi"), ("八字大运流年", "bazi"), ("四柱八字里的七杀格", "bazi"),
            ("奇门三奇六仪", "qimen"), ("三奇如何布局", "qimen"),
            ("A方案还是B方案", "decision"),
        ):
            with self.subTest(question=question):
                self.assertEqual(recommend_divination_methods(question)[0]["key"], key)
