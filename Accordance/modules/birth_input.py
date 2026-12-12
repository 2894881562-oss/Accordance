"""八字与紫微共用的公历出生资料输入。"""

from core.bazi import parse_birth_datetime


def ask_int(prompt, default=None, min_value=None, max_value=None):
    while True:
        value = input(prompt).strip()
        if not value and default is not None:
            return default
        try:
            number = int(value)
        except ValueError:
            print("输入无效，请输入整数。")
            continue
        if min_value is not None and number < min_value:
            print(f"输入无效，不能小于 {min_value}。")
            continue
        if max_value is not None and number > max_value:
            print(f"输入无效，不能大于 {max_value}。")
            continue
        return number


def ask_birth_date(prompt):
    while True:
        value = input(prompt).strip()
        try:
            solar = parse_birth_datetime(value, 0, 0)
        except ValueError:
            print("日期输入无效，请使用公历 YYYY-MM-DD，例如 2026-03-20；月份/日期可不补零，例如 2026-3-1。")
            continue
        return solar.strftime("%Y-%m-%d")
