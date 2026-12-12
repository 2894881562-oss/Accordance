import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from pydantic import ValidationError

from core.method_selector import recommend_divination_methods
from core.ziwei import analyze_ziwei_birth
from core.ziwei_report import build_ziwei_report, ziwei_history_key
from modules.method_selector import _dispatch
from modules.ziwei import run_ziwei_analysis
from web.app import templates
from web.schemas import DivinationRequest, DivinationResponse
from web.services import FEATURES, run_divination


class ZiweiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.payload = DivinationRequest(birth_date="1990-1-1", birth_hour=12, birth_minute=30, gender="男")

    def test_selector_does_not_confuse_bazi_and_ziwei(self):
        for text, expected in [
            ("按我的生辰排紫微斗数命盘", "ziwei"), ("看出生时辰和命宫四化", "ziwei"),
            ("想了解三方四正", "ziwei"), ("用出生时间看十神和七杀", "bazi"),
        ]:
            self.assertEqual(recommend_divination_methods(text)[0]["key"], expected)
        with patch("modules.ziwei.run_ziwei_analysis") as enter:
            _dispatch("10", "查看紫微")
            enter.assert_called_once_with()

    def test_cli_summary_then_optional_details(self):
        for expand in ("", "y"):
            out = io.StringIO()
            answers = ["1990-1-1", "12", "30", "男", "", expand]
            with patch("builtins.input", side_effect=answers), redirect_stdout(out), patch(
                "modules.ziwei.build_duplicate_decision", return_value={"is_duplicate": False}
            ), patch("modules.ziwei.record_question"):
                run_ziwei_analysis()
            self.assertIn("命宫主星为天梁", out.getvalue())
            self.assertEqual("【十二宫星曜】" in out.getvalue(), bool(expand))

    def test_history_matches_plate_not_raw_birth_fields(self):
        def key(hour=12, minute=30, gender="男"):
            return ziwei_history_key(analyze_ziwei_birth("1990-1-1", hour, minute, gender))
        self.assertEqual(key(), key(11, 0))
        self.assertNotEqual(key(), key(13))
        self.assertNotEqual(key(), key(gender="女"))
        self.assertEqual(key(23), ziwei_history_key(analyze_ziwei_birth("1990-1-2", 0, 20, "男")))

    def test_web_forced_recheck_and_record_privacy(self):
        duplicate = {"is_duplicate": True, "action": "block", "matched": {"result": "原盘摘要"}}
        with patch("web.services.check_duplicate", return_value=duplicate) as check, patch(
            "web.services.record_question", return_value=True
        ) as record:
            blocked = run_divination("ziwei", self.payload, "client")
            record.assert_not_called()
            self.assertIn("原盘摘要", blocked["duplicate_check"]["message"])
            self.assertFalse(blocked["raw_result"])
            self.assertTrue(blocked["duplicate_check"]["confirmation_required"])
            self.payload.force = True
            self.payload.longitude = 116.4
            result = run_divination("ziwei", self.payload, "client")
            DivinationResponse.model_validate(result)
            self.assertFalse(result["duplicate_check"]["confirmation_required"])
            self.assertEqual(check.call_args.kwargs["match_mode"], "exact")
            record.assert_called_once()
            for data in ("1990", "12:30", "116.4", "男"):
                self.assertNotIn(data, str(record.call_args))
            for data in (blocked, result):
                html = templates.get_template("partials/result.html").render(
                    result=data, key="ziwei", feature=FEATURES["ziwei"]
                )
                self.assertEqual("确认重新排盘" in html, data is blocked)
                self.assertEqual("十二宫星曜" in html, data is result)
                self.assertEqual("data-ziwei" in html, data is result)

    def test_chart_board_orders_palaces_and_keeps_each_transform(self):
        chart = analyze_ziwei_birth("1990-1-1", 12, 30, "男")
        html = templates.get_template("partials/ziwei_chart.html").render(
            result={"raw_result": {"ziwei": chart}}
        )
        self.assertEqual(html.count("data-palace="), 12)
        self.assertEqual(html.count("data-info="), 12)
        self.assertEqual(html.count('aria-pressed="true"'), 1)
        self.assertEqual(html.count('<b title="'), 4)
        self.assertEqual(html.count('class="ziwei-years current"'), 1)
        fields = html.split('data-palace="')[1:]
        self.assertEqual([int(field.split('"')[0]) for field in fields],
                         [5, 6, 7, 8, 4, 9, 3, 10, 2, 1, 0, 11])
        tianzhai = fields[7].split("</button>")[0]
        self.assertIn("武曲化禄", tianzhai)
        self.assertIn("文曲化忌", tianzhai)

    def test_bad_inputs_do_not_write_history(self):
        with patch("web.services.record_question") as record, patch("web.services.check_duplicate") as check:
            for args in ({"gender": ""}, {"birth_hour": None}, {"birth_date": "2025-2-29"}):
                with self.assertRaises(ValueError):
                    run_divination("ziwei", self.payload.model_copy(update=args), "client")
            for args in ({"birth_hour": True}, {"longitude": "NaN"}, {"longitude": 181}):
                with self.assertRaises(ValidationError):
                    DivinationRequest(**args)
            check.assert_not_called()
            record.assert_not_called()

    def test_reports_handle_empty_palaces_and_show_evidence(self):
        patterns = set()
        empty = False
        for day in range(1, 29):
            chart = analyze_ziwei_birth(f"2000-02-{day}", 6, 15, "女")
            report = build_ziwei_report(chart)
            lines = {s["title"]: s["items"] for s in report["sections"]}
            self.assertEqual(len(lines["十二宫星曜"]), 12)
            if not next(p for p in chart["palaces"] if p["name"] == "命宫")["main"]:
                self.assertIn("借看迁移宫", report["plain_conclusion"])
                empty = True
            for line in lines["格局线索"]:
                if "｜" in line:
                    patterns.add(line.split("｜")[0])
                    self.assertIn("在", line)
            json.dumps(report)
        self.assertTrue(empty)
        self.assertEqual(patterns, {"紫府同宫", "双禄朝垣", "机月同梁", "杀破狼"})
