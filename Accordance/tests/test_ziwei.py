"""上游默认本命盘回归。样本来源与指纹生成方式见 third_party/README.md。"""

import datetime as dt
import hashlib
import json
import unittest

from config.bazi_data import GAN_ORDER
from config.wuxing_rules import DIZHI_ORDER
from config.ziwei_data import MAIN_STARS, PALACES
from core.ziwei import analyze_ziwei_birth
from core.ziwei_report import build_ziwei_report, ziwei_history_key


def _snapshot(chart):
    return [
        DIZHI_ORDER.index(chart["ming"]), DIZHI_ORDER.index(chart["shen"]),
        chart["ming_zhu"], chart["shen_zhu"], chart["bureau"], DIZHI_ORDER.index(chart["ziwei"]),
        chart["yin_yang"], chart["age"],
        *[
            [p["name"], GAN_ORDER.index(p["stem"]), p["decade"], p["borrowed"],
             {s["name"]: s["brightness"] + s["transform"] for s in p["stars"]}]
            for p in chart["palaces"]
        ],
    ]


class ZiweiTests(unittest.TestCase):
    def test_upstream_default_charts(self):
        dates = [
            f"{year}-{month}-{day}" for year in range(1960, 2011, 7)
            for month in (1, 4, 7, 10) for day in (5, 15, 25)
        ]
        extra = [
            "1990-01-01", "1999-02-11", "2000-02-29", "2004-02-04", "2021-08-09",
            "2023-03-22", "2023-04-05", "2023-04-06", "2024-02-09", "2024-02-10",
            "2025-08-22", "2020-06-20", "1950-10-01", "1901-01-01",
        ]
        digest = hashlib.sha256()
        for date in dates + extra:
            for hour in range(0, 24, 2 if date in extra else 6):
                for gender in ("男", "女"):
                    chart = analyze_ziwei_birth(date, hour, 0, gender, as_of=dt.date(2026, 12, 12))
                    data = [date, hour, gender, _snapshot(chart)]
                    digest.update(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode())
                    palaces = chart["palaces"]
                    self.assertEqual({p["name"] for p in palaces}, set(PALACES))
                    self.assertEqual(sum(p["is_body"] for p in palaces), 1)
                    self.assertEqual(sum(len(p["stars"]) for p in palaces), 70)
                    self.assertCountEqual([s for p in palaces for s in p["main"]], MAIN_STARS)
                    self.assertEqual(sum(len(p["borrowed"]) > 0 for p in palaces),
                                     sum(not p["main"] for p in palaces))
        self.assertEqual(digest.hexdigest(), "73fcb0805acb432174ddffdd6ccf2a28d362fb97236d742418ab4875f552f53b")

    def test_same_palace_transforms_and_decade_boundary(self):
        c = analyze_ziwei_birth("1990-1-1", 12, 30, "男", as_of=dt.date(2023, 1, 21))
        self.assertEqual((c["ming"], c["shen"], c["bureau"], c["direction"]), ("未", "未", "土五局", "逆行"))
        self.assertEqual([s["type"] for s in c["transforms"] if s["palace"] == "田宅"], ["禄", "忌"])
        self.assertEqual(c["age"], 34)
        self.assertEqual([p["name"] for p in c["palaces"] if p["current"]], ["夫妻"])
        c = analyze_ziwei_birth("1990-1-1", 12, 30, "男", as_of=dt.date(2023, 1, 22))
        self.assertEqual([p["name"] for p in c["palaces"] if p["current"]], ["子女"])

    def test_year_and_leap_boundaries(self):
        self.assertEqual(analyze_ziwei_birth("1999-2-11", 0, 0, "女")["year_ganzhi"], "戊寅")
        for hour, expected in [(22, "癸卯"), (23, "甲辰")]:
            self.assertEqual(analyze_ziwei_birth("2024-02-09", hour, 59, "男")["year_ganzhi"], expected)
        for date, day, month in [("2023-4-5", 15, 2), ("2023-4-6", 16, 3), ("2025-8-22", 29, 7)]:
            c = analyze_ziwei_birth(date, 10, 0, "女")
            self.assertTrue(c["leap"])
            self.assertEqual((c["lunar_day"], c["month_used"]), (day, month))

    def test_corrected_clock_before_day_rollover(self):
        for hour, minute, longitude, date, branch in [
            (23, 30, 120, "2000-02-01", "子"), (0, 30, 120, "2000-01-31", "子"),
            (23, 30, 100, "2000-01-31", "亥"), (22, 30, 135, "2000-02-01", "子"),
            (0, 30, 80, "2000-01-30", "亥"), (23, 50, 130, "2000-02-01", "子"),
        ]:
            c = analyze_ziwei_birth("2000-01-31", hour, minute, "女", longitude)
            self.assertEqual((c["chart_date"], c["hour"]), (date, branch))

    def test_same_plate_interval_and_neighbors(self):
        def chart_at(stamp, longitude):
            date = dt.datetime.fromisoformat(stamp)
            return analyze_ziwei_birth(date.date().isoformat(), date.hour, date.minute, "男", longitude)

        for timestamp, longitude in [
            ("2000-01-31 23:30", 100), ("2024-02-09 23:00", None), ("2024-02-10 00:59", None),
            ("2023-04-05 23:59", 135), ("1999-12-31 23:59", 120), ("2000-01-01 00:00", 0),
            ("2024-02-29 22:55", 180), ("2000-01-31 02:02", 116.4),
        ]:
            with self.subTest(timestamp=timestamp, longitude=longitude):
                chart = chart_at(timestamp, longitude)
                check = chart["time_review"]
                self.assertLessEqual(check["start"], timestamp)
                self.assertLessEqual(timestamp, check["end"])
                for key in ("start", "end"):
                    edge = chart_at(check[key], longitude)
                    self.assertEqual(ziwei_history_key(chart), ziwei_history_key(edge))
                    self.assertEqual(check["start"], edge["time_review"]["start"])
                    self.assertEqual(check["end"], edge["time_review"]["end"])
                for key, boundary, offset in [("before", "start", -1), ("after", "end", 1)]:
                    neighbor = check[key]
                    self.assertEqual(dt.datetime.fromisoformat(neighbor["clock"]),
                                     dt.datetime.fromisoformat(check[boundary]) + dt.timedelta(minutes=offset))
                    adjacent = chart_at(neighbor["clock"], longitude)
                    self.assertNotEqual(ziwei_history_key(chart), ziwei_history_key(adjacent))
                    for field in ("chart_date", "hour", "year_ganzhi", "bureau", "ming", "shen"):
                        self.assertEqual(neighbor[field], adjacent[field])
                    ming = next(p for p in adjacent["palaces"] if p["name"] == "命宫")
                    self.assertEqual(neighbor["main"], ming["main"])
        corrected = chart_at("2000-01-31 23:30", 100)
        check = corrected["time_review"]
        self.assertTrue(check["changed"])
        self.assertEqual((check["start"], check["end"]), ("2000-01-31 22:34", "2000-02-01 00:33"))
        self.assertIn("校时已改变", build_ziwei_report(corrected)["plain_conclusion"])
        midnight = chart_at("2024-02-10 00:59", None)["time_review"]
        self.assertEqual((midnight["start"], midnight["end"]), ("2024-02-09 23:00", "2024-02-10 00:59"))
        self.assertEqual(midnight["before"]["year_ganzhi"], "癸卯")

    def test_reject_invalid_birth(self):
        for args in [
            ("2001-2-29", 0, 0, "男"), ("1900-12-31", 0, 0, "男"), ("9999-1-1", 0, 0, "男"),
            ("2000-1-1", 24, 0, "男"), ("2000-1-1", True, 0, "男"), ("2000-1-1", 0, 60, "男"),
            ("2000-1-1", 0, 0, ""), ("2000-1-1", 0, 0, "女", float("nan")),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                analyze_ziwei_birth(*args)
