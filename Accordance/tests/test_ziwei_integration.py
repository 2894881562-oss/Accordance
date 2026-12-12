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
            answers = ["1990-1-1", "12", "30", "男", "", "2023-1-22" if expand else "", expand]
            with patch("builtins.input", side_effect=answers), redirect_stdout(out), patch(
                "modules.ziwei.build_duplicate_decision", return_value={"is_duplicate": False}
            ), patch("modules.ziwei.record_question"):
                run_ziwei_analysis()
            self.assertIn("命宫主星为天梁", out.getvalue())
            self.assertEqual("【十二宫星曜】" in out.getvalue(), bool(expand))
            self.assertEqual("【运限四化】" in out.getvalue(), bool(expand))
            self.assertEqual("查询日 2023-01-22" in out.getvalue(), bool(expand))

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
                self.assertEqual("data-pattern-palace" in html, data is result)

    def test_pattern_details_match_real_seats_and_separate_incomplete_readings(self):
        template = templates.get_template("partials/result.html")

        def render(date, hour):
            payload = self.payload.model_copy(update={"birth_date": date, "birth_hour": hour})
            with patch("web.services.check_duplicate", return_value={"is_duplicate": False}), patch(
                "web.services.record_question", return_value=True
            ):
                data = run_divination("ziwei", payload, "client")
            DivinationResponse.model_validate(data)
            return data["raw_result"]["ziwei"], template.render(
                key="ziwei", feature=FEATURES["ziwei"], result=data
            )

        chart, html = render("1990-1-1", 12)
        self.assertIn("符合 4 项 · 未齐 1 项", html)
        self.assertIn("天同实坐福德", html)
        self.assertNotIn("实盘见", html)  # 已分组展示，避免在页面重复输出 CLI 文本。
        for kind, rows in chart["pattern_analysis"].items():
            for item in rows:
                detail = html.split(f'data-pattern-id="{item["id"]}"')[1].split("</details>")[0]
                self.assertIn(item["condition"], detail)
                self.assertEqual("条件未齐" in detail, kind == "partials")
                self.assertEqual("ziwei-reflection" in detail, kind == "matches")
                for e in item["evidence"]:
                    i = next(i for i, p in enumerate(chart["palaces"]) if p["name"] == e["palace"])
                    self.assertIn(f'data-pattern-palace="{i}" data-pattern-star="{e["star"]}"', detail)
                    palace = html.split(f'data-info="{i}"')[1].split("</section>")[0]
                    self.assertIn(f'data-star="{e["star"]}"', palace)
        _, partial = render("1960-10-5", 6)
        self.assertIn("当前收录的规则未见完整组合", partial)
        self.assertIn("府相朝垣", partial)
        self.assertNotIn("ziwei-reflection", partial)
        _, disputed = render("1960-10-5", 0)
        self.assertIn("读法有分歧", disputed.split('data-pattern-id="G12"')[1].split("</summary>")[0])
        _, merged = render("1980-11-12", 20)
        self.assertIn("同时符合辅弼拱主、辅弼同会", merged)
        self.assertNotIn('data-pattern-id="G05"', merged)

    def test_chart_board_orders_palaces_and_keeps_each_transform(self):
        chart = analyze_ziwei_birth("1990-1-1", 12, 30, "男")
        html = templates.get_template("partials/ziwei_chart.html").render(
            result={"raw_result": {"ziwei": chart}}
        )
        self.assertEqual(html.count("data-palace="), 12)
        self.assertEqual(html.count("data-info="), 12)
        self.assertEqual(html.count('aria-pressed="true"'), 1)
        self.assertEqual(html.count('data-layer-choice="'), 4)
        for index, layer in enumerate(("本命", "大限", "流年", "流月")):
            self.assertEqual(html.count(f'data-hua-layer="{index}" title="{layer} · '), 4)
            stars = html.split('class="ziwei-key"')[1]
            hidden = " hidden" if index else ""
            self.assertEqual(stars.count(f'<b data-hua-layer="{index}"{hidden}>化'), 4)
        self.assertEqual(html.count('class="ziwei-years current"'), 1)
        fields = html.split('data-palace="')[1:]
        self.assertEqual([int(field.split('"')[0]) for field in fields],
                         [5, 6, 7, 8, 4, 9, 3, 10, 2, 1, 0, 11])
        tianzhai = fields[7].split("</button>")[0]
        self.assertIn("武曲化禄", tianzhai)
        self.assertIn("文曲化忌", tianzhai)

    def test_web_period_date_changes_only_the_period_context(self):
        template = templates.get_template("partials/result.html")
        with patch("web.services.check_duplicate", return_value={"is_duplicate": False}), patch(
            "web.services.record_question", return_value=True
        ) as record:
            for ref, label, count in [
                ("1992-03-01", "童限", 4), ("2023-01-22", "大限", 4), ("2100-12-31", None, 3),
            ]:
                payload = self.payload.model_copy(update={"as_of": ref})
                if label is None:
                    payload.birth_date = "1901-01-01"
                result = run_divination("ziwei", payload, "client")
                chart = result["raw_result"]["ziwei"]
                self.assertEqual(chart["as_of"], ref)
                self.assertNotIn(ref, str(record.call_args))
                html = template.render(key="ziwei", feature=FEATURES["ziwei"], result=result)
                self.assertEqual(html.count("data-layer-choice="), count)
                if label is not None:
                    self.assertEqual(chart["periods"]["decade"]["name"], label)
                    self.assertIn(f"<span>{label}<small>", html)
                else:
                    self.assertIn("仅列流年与流月", html)
                if ref == "2023-01-22":
                    self.assertIn("贪狼在子女，本命化权，大限化禄，流年化忌", html)
                    self.assertIn("农历 2023–2032 年", html)
            self.assertEqual(record.call_args_list[0], record.call_args_list[1])

    def test_bad_inputs_do_not_write_history(self):
        with patch("web.services.record_question") as record, patch("web.services.check_duplicate") as check:
            for args in ({"gender": ""}, {"birth_hour": None}, {"birth_date": "2025-2-29"},
                         {"as_of": "1989-12-31"}, {"as_of": "2101-1-1"}, {"as_of": "2025-2-29"}):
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
            analysis = chart["pattern_analysis"]
            evidence = [s for s in lines["格局线索"] if s.startswith("实盘见")]
            self.assertEqual(len(evidence), len(analysis["matches"]) + len(analysis["partials"]))
            for line in evidence:
                self.assertIn("在", line)
            for hit in analysis["matches"]:
                patterns.update([hit["name"], *hit["related"]])
                self.assertTrue(any(s.startswith(hit["name"] + "｜符合条件") for s in lines["格局线索"]))
            for hit in analysis["partials"]:
                self.assertTrue(any(s.startswith(hit["name"] + "｜条件未齐") for s in lines["格局线索"]))
                for missing in hit["missing"]:
                    self.assertIn(missing, "".join(lines["格局线索"]))
            json.dumps(report)
        self.assertTrue(empty)
        self.assertTrue({"紫府同宫", "双禄朝垣", "机月同梁", "杀破狼"} <= patterns)

    def test_double_stars_and_borrowed_stars_in_brief(self):
        chart = analyze_ziwei_birth("1989-1-1", 6, 0, "男")
        brief = build_ziwei_report(chart)["plain_conclusion"]
        self.assertIn("紫微、贪狼", brief)
        self.assertIn("贪狼化禄", brief)
        self.assertIn("守住主线", brief)
        self.assertNotIn("格局", brief)
        next(p for p in chart["palaces"] if p["name"] == "命宫")["main"].reverse()
        self.assertIn("守住主线", build_ziwei_report(chart)["plain_conclusion"])

        chart = analyze_ziwei_birth("1989-2-1", 4, 0, "男")
        report = build_ziwei_report(chart)
        brief = report["plain_conclusion"]
        self.assertIn("借看迁移宫的廉贞、贪狼", brief)
        self.assertIn("本宫有右弼化科", brief)
        self.assertNotIn("贪狼化禄", brief)
        lines = {s["title"]: s["items"] for s in report["sections"]}
        self.assertIn("右弼化科实坐", lines["命宫三方四正"][0])
        self.assertTrue(any(s.startswith("迁移") and "贪狼化禄" in s for s in lines["生年四化"]))

    def test_transform_groups_preserve_every_star_and_meaning(self):
        def lines(chart):
            return next(s["items"] for s in build_ziwei_report(chart)["sections"] if s["title"] == "生年四化")

        chart = analyze_ziwei_birth("1981-2-10", 16, 0, "男")
        original = lines(chart)
        chart["transforms"].reverse()
        self.assertEqual(lines(chart), original)
        self.assertEqual(len(original), 3)
        self.assertTrue(original[0].startswith("财帛"))
        for text in ("巨门化禄（可用资源）", "太阳化权（责任与权限）", "文昌化忌（反复消耗）", "三化同宫"):
            self.assertIn(text, original[0])
        self.assertIn("文曲化科（成果与凭证）", original[1])
        pair = lines(analyze_ziwei_birth("1990-1-1", 12, 0, "男"))[0]
        for text in ("田宅", "武曲化禄", "文曲化忌", "双化同宫", "持续投入"):
            self.assertIn(text, pair)
