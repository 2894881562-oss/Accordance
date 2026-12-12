"""判据回归。CSV 取自固定上游的直接输出，生成口径见 third_party/README.md。"""

import csv
from pathlib import Path
import unittest

from config.ziwei_patterns import DISPUTED, RULES
from core.ziwei import analyze_ziwei_birth
from core.ziwei_patterns import analyze_patterns


def _sample(date, hour):
    return analyze_ziwei_birth(date, hour, 0, "男")


def _index(date, hour, key="matches"):
    return {r["id"]: r for r in _sample(date, hour)["pattern_analysis"][key]}


class ZiweiPatternTests(unittest.TestCase):
    def test_pinned_upstream_patterns_and_evidence(self):
        covered = set()
        path = Path(__file__).with_name("fixtures") / "ziwei_patterns.csv"
        with path.open(encoding="utf8") as file:
            cases = list(csv.DictReader(file))
        self.assertEqual(len(cases), 557)
        for row in cases:
            for gender in ("男", "女"):
                with self.subTest(**row, gender=gender):
                    chart = analyze_ziwei_birth(row["date"], int(row["hour"]), 0, gender)
                    analysis = chart["pattern_analysis"]
                    actual = [c for r in analysis["matches"] for c in (r["id"], *r["also"])]
                    self.assertCountEqual(actual, row["rule_ids"].split())
                    covered.update(actual)
                    positions = {s["name"]: (p["name"], p["branch"], s["brightness"], s["transform"])
                                 for p in chart["palaces"] for s in p["stars"]}
                    for kind, entries in analysis.items():
                        for r in entries:
                            self.assertEqual(bool(r["missing"]), kind == "partials")
                            self.assertEqual(r["disputed"], r["id"] in DISPUTED)
                            if kind == "partials":
                                self.assertNotIn(r["id"], actual)
                                self.assertFalse(r["reflection"])
                            self.assertTrue(r["evidence"])
                            for e in r["evidence"]:
                                self.assertEqual(positions[e["star"]], (
                                    e["palace"], e["branch"], e["brightness"], e["transform"]
                                ))
        self.assertEqual(covered, set(RULES))

    def test_strict_gate_is_not_satisfied_by_loose_meeting(self):
        self.assertIn("G19", _index("2023-03-22", 14))
        self.assertNotIn("G19", _index("1960-01-05", 6))
        self.assertEqual(len(_index("1960-01-05", 6, "partials")["G19"]["missing"]), 2)
        self.assertIn("C02", _index("1960-01-15", 6))
        incomplete = _index("1960-01-15", 12, "partials")["C02"]
        self.assertIn("天同实坐福德", incomplete["missing"][0])
        self.assertNotIn("C02", _index("1960-01-15", 12))

    def test_borrowing_never_moves_stars_or_transforms(self):
        self.assertNotIn("C02", _index("1989-01-01", 12))
        self.assertNotIn("C04", _index("1989-01-01", 22))
        c = _sample("1989-02-01", 4)
        palaces = c["palaces"]
        for p in palaces:
            p["borrowed"] = ["紫微", "天府", "天机", "天梁"]
            p["stars"].reverse()
        self.assertEqual(analyze_patterns(palaces[::-1]), c["pattern_analysis"])
        hit = _index("1989-02-01", 4)["C04"]
        self.assertEqual({e["palace"] for e in hit["evidence"]}, {"迁移"})

    def test_aliases_subsets_and_secondary_stars(self):
        merged = _index("1980-11-12", 20)["G06"]
        self.assertCountEqual(merged["also"], ["G05", "C22"])
        self.assertEqual(len(merged["evidence"]), 3)
        self.assertIn("C01", _index("1989-01-20", 10)["G20"]["also"])
        self.assertEqual(_index("1989-01-05", 10)["C01"]["scope"], "同在父母，未坐命")
        hits = _index("1981-02-10", 16)
        self.assertIn("三奇加会", hits["G16"]["aliases"])
        self.assertEqual({e["star"] for e in hits["G16"]["evidence"]}, {"巨门", "太阳", "文曲"})
        self.assertNotIn("C24", hits)  # 辅星化科计入三奇，科权双会另限主星。
        self.assertEqual(len(_index("1989-01-01", 6)["C03"]["evidence"]), 3)

    def test_pattern_limits_stay_local_and_do_not_change_match(self):
        chart = _sample("1990-1-1", 12)
        for p in chart["palaces"]:
            for s in p["stars"]:
                if s["name"] == "地空":
                    p["stars"].remove(s)
                    break
        p = next(p for p in chart["palaces"] if p["name"] == "疾厄")
        p["stars"].append({"name": "地空", "brightness": "陷", "transform": "", "kind": "辅煞"})
        hit = next(r for r in analyze_patterns(chart["palaces"])["matches"] if r["id"] == "C01")
        self.assertTrue(any("地空在疾厄" in s for s in hit["limits"]))
        self.assertFalse(any("擎羊在命宫" in s for s in hit["limits"]))
