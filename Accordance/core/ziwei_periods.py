"""按查询日取大限、流年和流月四化。运限不改写本命星曜与格局。"""

from config.bazi_data import GAN_ORDER
from config.wuxing_rules import DIZHI_ORDER
from config.ziwei_data import TRANSFORMS
from core.qi_context import get_year_ganzhi


# 上游 yunxian-context 取虚岁一至五的童限位置。只用于进入第一实际大限之前。
CHILD_OFFSETS = (0, -4, -5, -2, 2)


def month_stem_index(year_stem, month):
    """五虎遁，天干从甲为零，正月为一。也用于寅宫起宫干。"""
    return (year_stem % 5 * 2 + 2 + month - 1) % 10


def analyze_periods(palaces, age, date, lunar):
    """date 已按东八区取日。lunar 为农历年、带符号月份、原日序。"""
    year, raw_month, day = lunar
    month = abs(raw_month) + int(raw_month < 0 and day > 15)
    # 闰十二月后半按下一年正月推月干，流年和虚岁仍在本年。
    month_year = year + int(month > 12)
    month = (month - 1) % 12 + 1
    year_gz = get_year_ganzhi(year)
    month_stem = month_stem_index(GAN_ORDER.index(get_year_ganzhi(month_year)[0]), month)
    month_gz = GAN_ORDER[month_stem] + DIZHI_ORDER[(month + 1) % 12]
    by_branch = {p["branch"]: p for p in palaces}
    seats = {s["name"]: p["name"] for p in palaces for s in p["stars"]}

    def layer(name, ganzhi, palace=None):
        return {
            "name": name, "ganzhi": ganzhi, "stem": ganzhi[0],
            "palace": palace["name"] if palace else None,
            "transforms": [
                {"type": kind, "star": star, "palace": seats[star]}
                for kind, star in zip("禄权科忌", TRANSFORMS[ganzhi[0]])
            ],
        }

    decade = None
    active = next((p for p in palaces if p["current"]), None)
    if active:
        decade = layer("大限", active["stem"] + active["branch"], active)
    elif age < min(p["decade"][0] for p in palaces):
        ming = next(p["branch"] for p in palaces if p["name"] == "命宫")
        child = by_branch[DIZHI_ORDER[(DIZHI_ORDER.index(ming) + CHILD_OFFSETS[age - 1]) % 12]]
        decade = layer("童限", child["stem"] + child["branch"], child)
    return {
        "effective_date": date.isoformat(), "lunar_year": year, "lunar_month": abs(raw_month),
        "leap": raw_month < 0, "lunar_day": day, "month_used": month,
        "decade": decade,
        "annual": layer("流年", year_gz, by_branch[year_gz[1]]),
        # 月支是月柱地支，不能据此认定流月命宫。
        "monthly": layer("流月", month_gz),
    }
