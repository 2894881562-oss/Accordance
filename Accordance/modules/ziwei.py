"""紫微斗数 CLI。"""

import datetime as dt

from core.cli_input import ask_choice, present_conclusion
from core.question_history import build_duplicate_decision, record_question
from core.ziwei import analyze_ziwei_birth, parse_reference_date
from core.ziwei_report import build_ziwei_report, repeat_notice, ziwei_history_key
from modules.birth_input import ask_birth_date, ask_int


def run_ziwei_analysis():
    print("\n【紫微斗数 · 本命盘】")
    print("请用东八区标准时间。23 点换日，夏令时须先自行还原。仅供传统文化研究。")
    while True:
        date = ask_birth_date("公历出生日期（1901 年起，YYYY-MM-DD）：")
        if int(date[:4]) >= 1901:
            break
        print("暂只支持 1901 年起的出生日期。")
    hour = ask_int("出生小时（0-23）：", min_value=0, max_value=23)
    minute = ask_int("出生分钟（回车默认 0）：", 0, min_value=0, max_value=59)
    gender = ask_choice("性别（男/女，用于大限顺逆）：", "性别", ("男", "女"))
    while True:
        raw = input("出生地东经（0-180 度，留空不校正真太阳时）：").strip()
        try:
            longitude = float(raw) if raw else None
            if longitude is None or 0 <= longitude <= 180:
                break
        except ValueError:
            pass
        print("请填写有效东经度数或直接回车。")
    while True:
        raw = input("运限查询日（公历 YYYY-MM-DD，回车按今天）：").strip()
        try:
            reference = parse_reference_date(raw, dt.date.fromisoformat(date))
            break
        except ValueError as exc:
            print(exc)
    try:
        chart = analyze_ziwei_birth(date, hour, minute, gender, longitude, as_of=reference)
    except ValueError as exc:
        print(exc)
        return
    key = ziwei_history_key(chart)
    duplicate = repeat_notice(build_duplicate_decision(key, "紫微斗数", match_mode="exact"))
    if duplicate["is_duplicate"]:
        print(duplicate["message"])
        if duplicate["action"] in ("block", "warn"):
            print(duplicate["ethics"])
            if input("确认重新排盘？(y/N)：").strip().casefold() not in {"y", "yes", "是"}:
                return
    report = build_ziwei_report(chart)
    record_question(key, "紫微斗数", report["summary"])
    print(report["summary"])
    if not present_conclusion(report["plain_conclusion"]):
        return
    for section in report["sections"]:
        print(f"\n【{section['title']}】")
        for item in section["items"]:
            print("  " + item)
