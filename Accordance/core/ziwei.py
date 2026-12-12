"""紫微斗数本命盘。规则及 MIT 来源见 third_party/README.md。"""

import calendar
import datetime as dt
import math
import re
from functools import lru_cache
from typing import NamedTuple

from config.bazi_data import GAN_ORDER
from config.wuxing_rules import DIZHI_ORDER
from config.ziwei_data import (
    BRIGHTNESS, BUREAUS, MAIN_STARS, MING_ZHU, PALACES, SHEN_ZHU,
    SUPPORT_STARS, TIANFU_GROUP, TRANSFORMS, ZIWEI_GROUP,
)
from core.qi_context import get_shichen_by_hour, get_year_ganzhi
from core.ziwei_patterns import analyze_patterns
from core.ziwei_periods import analyze_periods, month_stem_index


def _today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()


def parse_ziwei_birth(birth_date, birth_hour, birth_minute, gender, longitude=None):
    """仅接受东八区标准时间。经度选填，留空时保留原钟表时间。"""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}", str(birth_date)):
        raise ValueError("请填写公历出生日期，如 1990-01-01")
    try:
        date = dt.date(*map(int, birth_date.split("-")))
    except ValueError as exc:
        raise ValueError("公历出生日期不存在") from exc
    if date.year < 1901 or date > _today():
        raise ValueError("出生日期须在 1901-01-01 至今天之间")
    if type(birth_hour) is not int or not 0 <= birth_hour <= 23:
        raise ValueError("出生小时须为 0 至 23 的整数")
    if type(birth_minute) is not int or not 0 <= birth_minute <= 59:
        raise ValueError("出生分钟须为 0 至 59 的整数")
    if gender not in ("男", "女"):
        raise ValueError("紫微斗数需要选择男或女以确定大限顺逆")
    if longitude is not None and (type(longitude) not in (int, float) or not 0 <= longitude <= 180):
        raise ValueError("经度须为东经 0 至 180 度，不校正时请留空")
    return dt.datetime.combine(date, dt.time(birth_hour, birth_minute))


def parse_reference_date(value, birth):
    """查询日按公历日期选取，独立于出生时刻的经度校正。"""
    if value is None or value == "":
        return _today()
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}", value):
        try:
            value = dt.date(*map(int, value.split("-")))
        except ValueError as exc:
            raise ValueError("公历查询日期不存在") from exc
    if type(value) is not dt.date:
        raise ValueError("请填写公历查询日期，如 2026-01-01")
    if value < birth or value.year > 2100:
        raise ValueError("查询日期须在公历出生日至 2100-12-31 之间")
    return value


def _solar_time(clock, longitude):
    if longitude is None:
        return clock
    # 与上游 true-solar-time.ts 一致，按 NOAA 年分角近似式补均时差，取整到秒。
    days = 366 if calendar.isleap(clock.year) else 365
    gamma = math.tau / days * (clock.timetuple().tm_yday - 1 + (clock.hour + clock.minute / 60 - 12) / 24)
    equation = 229.18 * (
        0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma)
    )
    seconds = math.floor(((longitude - 120) * 4 + equation) * 60 + 0.5)
    return clock + dt.timedelta(seconds=seconds)


@lru_cache(maxsize=512)
def _lunar(date):
    # 只缓存不可变的年月日，不共享库中的可变历法对象。
    try:
        from lunar_python import Solar
    except ImportError as exc:
        raise ValueError("紫微排盘需要历法库，请运行 python -m pip install lunar-python==1.5.0") from exc
    lunar = Solar.fromYmd(date.year, date.month, date.day).getLunar()
    return lunar.getYear(), lunar.getMonth(), lunar.getDay()


def _palace_stem(stem, branch):
    # 五虎遁定寅宫干，按寅到丑顺行。
    return month_stem_index(stem, (branch - 2) % 12 + 1)


def _main_positions(day, bureau):
    # 初一从寅起，补足局数后，奇数退、偶数进。天府关于寅申轴对称。
    offset = (-day) % bureau
    ziwei = 1 + (day + offset) // bureau + (offset if offset % 2 == 0 else -offset)
    stars = {name: ziwei + delta for name, delta in ZIWEI_GROUP.items()}
    stars.update({name: 4 - ziwei + delta for name, delta in TIANFU_GROUP.items()})

    return {name: index % 12 for name, index in stars.items()}


def _star_positions(base, hour):
    """年干、年支、时支均从零起算，农历月份和日序从一起算。"""
    stars = _main_positions(base.day, base.bureau)
    stem, year, day = base.stem, base.branch, base.day
    ming, shen = base.ming, base.shen
    m = base.month - 1
    group = year % 4
    lu = (2, 3, 5, 6, 5, 6, 8, 9, 11, 0)[stem]
    # 默认 KY1，辛年魁寅钺午。
    kui = (1, 0, 11, 11, 1, 0, 1, 2, 3, 3)[stem]
    yue = (7, 8, 9, 9, 7, 8, 7, 6, 5, 5)[stem]
    stars.update({
        "左辅": 4 + m, "右弼": 10 - m, "文昌": 10 - hour, "文曲": 4 + hour,
        "天魁": kui, "天钺": yue, "禄存": lu, "天马": (2, 11, 8, 5)[group],
        "擎羊": lu + 1, "陀罗": lu - 1, "地空": 11 - hour, "地劫": 11 + hour,
        "火星": (2, 3, 1, 9)[group] + hour, "铃星": (3 if group == 2 else 10) + hour,
    })

    # 截空、旬空以年干阴阳分正副。年支大耗与博士十二神分开。
    parity = stem % 2
    jie = 8 - 2 * (stem % 5)
    xun = year + 10 - stem
    gu = 2 + 3 * ((year + 1) // 3)
    stars.update({
        "截空": jie + parity, "副截": jie + 1 - parity,
        "旬空": xun + parity, "副旬": xun + 1 - parity,
        "大耗": year + 7 - 2 * parity, "劫煞": (5, 2, 11, 8)[group], "龙德": year + 7,
        "红鸾": 3 - year, "天喜": 9 - year, "龙池": 4 + year, "凤阁": 10 - year,
        "天才": ming + year, "天寿": shen + year, "天伤": ming - 7, "天使": ming - 5,
        "天哭": 6 - year, "天虚": 6 + year, "天德": 9 + year, "月德": 5 + year,
        "天空": year + 1, "年解": 10 - year, "孤辰": gu, "寡宿": gu - 4,
        "华盖": (4, 1, 10, 7)[group], "咸池": (9, 6, 3, 0)[group],
        "蜚廉": (8, 9, 10, 5, 6, 7, 2, 3, 4, 11, 0, 1)[year],
        "破碎": (5, 1, 9)[year % 3],
        "天官": (7, 4, 5, 2, 3, 9, 11, 9, 10, 6)[stem],
        "天福": (9, 8, 0, 11, 3, 2, 6, 5, 6, 5)[stem],
        "天厨": (5, 6, 0, 5, 6, 8, 2, 6, 9, 11)[stem],
        "天姚": 1 + m, "天刑": 9 + m, "阴煞": 2 - 2 * m, "解神": 8 + 2 * (m // 2),
        "天月": (10, 5, 4, 2, 7, 3, 11, 7, 2, 6, 10, 2)[m],
        "天巫": (5, 8, 2, 11)[m % 4], "台辅": 6 + hour, "封诰": 2 + hour,
        "三台": stars["左辅"] + day - 1, "八座": stars["右弼"] - day + 1,
        "恩光": stars["文昌"] + day - 2, "天贵": stars["文曲"] + day - 2,
    })
    return {name: index % 12 for name, index in stars.items()}


class _Placement(NamedTuple):
    year: int
    raw_month: int
    day: int
    month: int
    ganzhi: str
    stem: int
    branch: int
    ming: int
    shen: int
    bureau: int


def _time_key(instant):
    date = instant.date() + dt.timedelta(days=int(instant.hour == 23))
    return date, get_shichen_by_hour(instant.hour) - 1


def _placement(chart_date, hour):
    year, raw_month, day = _lunar(chart_date)
    # 上游 split 用原闰月日序安紫微，仅月系星和命身宫用分半后的月份。
    month = abs(raw_month) + int(raw_month < 0 and day > 15)
    ganzhi = get_year_ganzhi(year)
    stem, branch = GAN_ORDER.index(ganzhi[0]), DIZHI_ORDER.index(ganzhi[1])
    ming, shen = (month + 1 - hour) % 12, (month + 1 + hour) % 12
    bureau = (3, 4, 2, 6, 5)[(_palace_stem(stem, ming) // 2 + ming % 6 // 2 + 1) % 5]
    return _Placement(year, raw_month, day, month, ganzhi, stem, branch, ming, shen, bureau)


def _time_review(clock, longitude, key):
    """以钟表整分钟为单位求同盘区间。每个候选都重算均时差，包括跨日与跨年。"""
    minute = dt.timedelta(minutes=1)

    def first_change(step):
        # 时辰约两小时。三个小时一定跨过至少一个边界，且不可能回到同一天同一时支。
        same, other = 0, 180
        while other - same > 1:
            offset = (same + other) // 2
            instant = clock + step * offset * minute
            if _time_key(_solar_time(instant, longitude)) == key:
                same = offset
            else:
                other = offset
        return clock + step * other * minute

    def preview(candidate):
        date, hour = _time_key(_solar_time(candidate, longitude))
        base = _placement(date, hour)
        positions = _main_positions(base.day, base.bureau)
        return {
            "clock": candidate.isoformat(" ", timespec="minutes"), "chart_date": date.isoformat(),
            "hour": DIZHI_ORDER[hour], "year_ganzhi": base.ganzhi, "bureau": BUREAUS[base.bureau],
            "ming": DIZHI_ORDER[base.ming], "shen": DIZHI_ORDER[base.shen],
            "main": [name for name, i in positions.items() if i == base.ming],
        }

    if longitude is None:
        # 钟表时每个奇数整点交接，23 时和次日零时共用同一个子时。
        offset = (clock.hour + 1) % 2 * 60 + clock.minute
        before, after = clock - (offset + 1) * minute, clock + (120 - offset) * minute
    else:
        before, after = first_change(-1), first_change(1)
    raw_date, raw_hour = _time_key(clock)
    return {
        "start": (before + minute).isoformat(" ", timespec="minutes"),
        "end": (after - minute).isoformat(" ", timespec="minutes"),
        "before": preview(before), "after": preview(after),
        "uncorrected_date": raw_date.isoformat(), "uncorrected_hour": DIZHI_ORDER[raw_hour],
        "changed": key != (raw_date, raw_hour),
    }


def analyze_ziwei_birth(birth_date, birth_hour, birth_minute=0, gender="", longitude=None, *, as_of=None):
    clock = parse_ziwei_birth(birth_date, birth_hour, birth_minute, gender, longitude)
    reference = parse_reference_date(as_of, clock.date())
    solar = _solar_time(clock, longitude)
    chart_date, hour = _time_key(solar)
    base = _placement(chart_date, hour)
    stem, ming, shen, bureau = base.stem, base.ming, base.shen, base.bureau
    direction = 1 if (stem % 2 == 0) == (gender == "男") else -1
    # 出生日当天若已按子时或真太阳时换日，运限不能倒退到出生前的农历年。
    effective = max(reference, chart_date)
    query_lunar = _lunar(effective)
    age = query_lunar[0] - base.year + 1
    positions = _star_positions(base, hour)
    transforms = dict(zip(TRANSFORMS[base.ganzhi[0]], "禄权科忌"))
    palaces = []
    for i, zhi in enumerate(DIZHI_ORDER):
        start = bureau + 10 * ((i - ming) * direction % 12)
        palaces.append({
            "name": PALACES[(ming - i) % 12], "branch": zhi,
            "stem": GAN_ORDER[_palace_stem(stem, i)], "is_body": i == shen,
            "decade": [start, start + 9], "current": start <= age <= start + 9,
            "stars": [], "main": [], "borrowed": [], "opposite": PALACES[(ming - i + 6) % 12],
        })
    for name, index in positions.items():
        palace = palaces[index]
        if name in MAIN_STARS:
            palace["main"].append(name)
        brightness = BRIGHTNESS[name][index] if name in BRIGHTNESS else "-"
        palace["stars"].append({
            "name": name, "brightness": "" if brightness == "-" else brightness,
            "transform": transforms.get(name, ""),
            "kind": "主星" if name in MAIN_STARS else "辅煞" if name in SUPPORT_STARS else "杂曜",
        })
    for i, palace in enumerate(palaces):
        if not palace["main"]:
            palace["borrowed"] = palaces[(i + 6) % 12]["main"].copy()

    return {
        "birth": clock.isoformat(" ", timespec="minutes"), "longitude": longitude,
        "solar_time": solar.isoformat(" "), "chart_date": chart_date.isoformat(),
        "time_review": _time_review(clock, longitude, (chart_date, hour)),
        "hour": DIZHI_ORDER[hour], "lunar_year": base.year, "lunar_month": abs(base.raw_month),
        "leap": base.raw_month < 0, "month_used": base.month, "lunar_day": base.day, "year_ganzhi": base.ganzhi,
        "gender": gender, "yin_yang": "阳阴"[stem % 2] + gender,
        "ming": DIZHI_ORDER[ming], "shen": DIZHI_ORDER[shen],
        "ming_zhu": MING_ZHU[ming], "shen_zhu": SHEN_ZHU[base.branch % 6],
        "bureau": BUREAUS[bureau], "ziwei": DIZHI_ORDER[positions["紫微"]],
        "pattern_analysis": analyze_patterns(palaces),
        "palaces": palaces, "age": age, "as_of": reference.isoformat(),
        "periods": analyze_periods(palaces, age, effective, query_lunar),
        "direction": "顺行" if direction == 1 else "逆行",
        "transforms": [
            {"star": name, "type": kind, "palace": palaces[positions[name]]["name"]}
            for name, kind in transforms.items()
        ],
    }
