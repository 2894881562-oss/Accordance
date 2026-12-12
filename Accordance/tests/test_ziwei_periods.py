"""运限回归。指纹由上游独立执行得出，见 third_party/README.md。"""

import datetime as dt
import hashlib
import json
import unittest

from core.ziwei import analyze_ziwei_birth
from core.ziwei_periods import analyze_periods
from core.ziwei_report import ziwei_history_key


def _pack(layer):
    if layer is None:
        return None
    return [
        layer["name"], layer["stem"], layer["palace"],
        *[[t["type"], t["star"], t["palace"]] for t in layer["transforms"]],
    ]


def _sample(date):
    return analyze_ziwei_birth("1990-01-01", 12, 30, "男", as_of=date)


class ZiweiPeriodTests(unittest.TestCase):
    def test_upstream_periods(self):
        births = ["1901-01-01", "1960-01-05", "1990-01-01", "2000-02-29", "2023-03-22", "2024-02-09"]
        boundaries = [
            "2023-01-21", "2023-01-22", "2023-04-05", "2023-04-06", "2024-02-09",
            "2024-02-10", "2025-08-22", "2026-02-16", "2026-02-17", "2100-12-31",
        ]
        months = [f"{y}-{m:02d}-05" for y in range(2025, 2035) for m in range(1, 13)]
        digest = hashlib.sha256()
        count = 0
        for date in births:
            years = [f"{int(date[:4]) + offset}-03-01" for offset in range(1, 7)]
            for hour in (0, 12):
                for gender in ("男", "女"):
                    for ref in [date, *years, *boundaries, *months]:
                        if ref < date:
                            continue
                        chart = analyze_ziwei_birth(date, hour, 0, gender, as_of=ref)
                        p = chart["periods"]
                        month = -p["lunar_month"] if p["leap"] else p["lunar_month"]
                        row = [
                            date, hour, gender, ref, p["lunar_year"], month, p["lunar_day"], chart["age"],
                            p["month_used"], _pack(p["decade"]), _pack(p["annual"]), _pack(p["monthly"]),
                        ]
                        digest.update(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode())
                        count += 1
        self.assertEqual(count, 3264)
        self.assertEqual(digest.hexdigest(), "1f5e670b8e0028ec6940b1d44cb26d3dcd6326ef0935e516b960068c8454529f")

    def test_lunar_new_year_changes_decade_but_not_birth_chart(self):
        first, second = _sample("2023-1-21"), _sample(dt.date(2023, 1, 22))
        for c, age, name, year, month in [
            (first, 34, "夫妻", "壬寅", "癸丑"), (second, 35, "子女", "癸卯", "甲寅"),
        ]:
            p = c["periods"]
            self.assertEqual(c["age"], age)
            self.assertEqual(p["decade"]["palace"], name)
            self.assertEqual(p["annual"]["ganzhi"], year)
            self.assertEqual(p["monthly"]["ganzhi"], month)
            self.assertIsNone(p["monthly"]["palace"])
        self.assertEqual(ziwei_history_key(first), ziwei_history_key(second))
        for field in ("pattern_analysis", "transforms", "ming", "shen", "chart_date"):
            self.assertEqual(first[field], second[field])
        self.assertEqual([p["stars"] for p in first["palaces"]], [p["stars"] for p in second["palaces"]])

    def test_split_leap_month_and_natal_day_rollover(self):
        for day, expected in [(5, "乙卯"), (6, "丙辰")]:
            p = _sample(f"2023-4-{day}")["periods"]
            self.assertTrue(p["leap"])
            self.assertEqual(p["monthly"]["ganzhi"], expected)
        chart = analyze_ziwei_birth("2024-02-09", 23, 30, "女", as_of="2024-02-09")
        self.assertEqual(chart["periods"]["effective_date"], "2024-02-10")
        self.assertEqual(chart["periods"]["annual"]["ganzhi"], "甲辰")
        # 构造闰十二月后半月边界，只换月干来源，保留原流年。
        p = analyze_periods(chart["palaces"], 1, dt.date(2024, 2, 10), (2023, -12, 16))
        self.assertEqual((p["annual"]["ganzhi"], p["monthly"]["ganzhi"]), ("癸卯", "丙寅"))

    def test_childhood_and_outside_range_do_not_fake_a_decade(self):
        child, adult = _sample("1992-3-1"), _sample("1993-3-1")
        self.assertEqual(child["periods"]["decade"]["name"], "童限")
        self.assertFalse(any(p["current"] for p in child["palaces"]))
        self.assertEqual(adult["periods"]["decade"]["name"], "大限")
        old = analyze_ziwei_birth("1901-1-1", 0, 0, "男", as_of="2100-12-31")
        self.assertIsNone(old["periods"]["decade"])
        self.assertFalse(any(p["current"] for p in old["palaces"]))
        self.assertEqual(len(old["periods"]["annual"]["transforms"]), 4)

    def test_bad_reference_date(self):
        for date in ["1989-12-31", "2101-1-1", "2025-2-29", "2026/12/12", True, 20260101]:
            with self.subTest(date=date), self.assertRaises(ValueError):
                _sample(date)
