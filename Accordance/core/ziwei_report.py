"""紫微报告与复排标识，CLI 和 Web 共用。"""

import hashlib

from config.ziwei_data import PALACES

# 用可回顾的具体行为解释传统星义，避免把象义写成确定事件。
REFLECTIONS = {
    "紫微": "统筹时，哪些事需要你拍板，哪些可以授权",
    "天机": "计划改变时，什么证据会让你调整原先的判断",
    "太阳": "承担公共事务时，怎样让付出和可用精力相匹配",
    "武曲": "分配资源时，有没有同时算上时间和沟通成本",
    "天同": "追求安稳时，有没有一件该推进的小事被搁置",
    "廉贞": "遇到人情和规则冲突时，怎样提前说清边界",
    "天府": "守住已有积累的同时，可以拿出多少余力试新方法",
    "太阴": "做长期准备时，哪些担心能通过查证得到答案",
    "贪狼": "同时出现几个机会时，你按什么标准取舍",
    "巨门": "出现分歧时，双方对关键事实的理解是否一致",
    "天相": "协调不同意见时，谁来承担最后的责任",
    "天梁": "帮助别人时，哪些选择应当留给对方自己做",
    "七杀": "时间紧迫时，哪些决定仍有必要多核实一步",
    "破军": "调整旧做法时，能否先小范围验证并保留退路",
}
TOPICS = {
    "命宫": "自我定位与选择", "兄弟": "同辈协作", "夫妻": "亲密关系与分工",
    "子女": "养育与陪伴", "财帛": "收支与资源", "疾厄": "休息与生活习惯",
    "迁移": "外部环境与适应", "仆役": "伙伴与团队", "官禄": "工作与职责",
    "田宅": "居住与家庭安排", "福德": "兴趣与内在满足", "父母": "长辈与支持",
}
FOUR = ("命宫", "财帛", "官禄", "迁移")


def ziwei_history_key(chart):
    # 同一排盘日、时支、性别得到同一张本命盘。历史不写入精确生时和经度。
    identity = f"{chart['chart_date']}|{chart['hour']}|{chart['gender']}"
    return "紫微盘号 " + hashlib.sha256(identity.encode()).hexdigest()[:16]


def repeat_notice(duplicate):
    """保留项目的近期匹配窗口，固定命盘允许立即复核。"""
    if not duplicate.get("is_duplicate"):
        return duplicate
    previous = duplicate.get("matched", {}).get("result", "")
    return {
        **duplicate,
        "message": f"已有同一排盘日、时辰与性别的记录。上次摘要为「{previous}」。",
        "ethics": "可立即复排。若在核对时辰，请先检查钟表时间和经度。",
    }


def _main_text(palace):
    if palace["main"]:
        return "、".join(palace["main"])
    return f"空宫，借{palace['opposite']}的{'、'.join(palace['borrowed'])}"


def _stars_text(palace, kind):
    def label(s):
        flags = [s["brightness"], "化" + s["transform"] if s["transform"] else ""]
        text = "·".join(filter(None, flags))
        return s["name"] + (f"（{text}）" if text else "")

    return "、".join(label(s) for s in palace["stars"] if s["kind"] == kind)


def _patterns(palaces):
    """只查实坐星，不能把借来的主星再次算入格局。"""
    positions = {s["name"]: p["name"] for p in palaces.values() for s in p["stars"]}
    meeting = {star for star, name in positions.items() if name in FOUR}
    lu = next(s["name"] for p in palaces.values() for s in p["stars"] if s["transform"] == "禄")
    candidates = []
    if positions["紫微"] == positions["天府"]:
        candidates.append(("紫府同宫", ("紫微", "天府")))
    for name, stars in [
        ("机月同梁", ("天机", "太阴", "天同", "天梁")),
        ("杀破狼", ("七杀", "破军", "贪狼")),
        ("双禄朝垣", (lu, "禄存")),
    ]:
        if meeting.issuperset(stars):
            candidates.append((name, stars))
    lines = []
    for name, stars in candidates:
        evidence = "、".join(f"{s}{'化禄' if s == lu else ''}在{positions[s]}" for s in stars)
        lines.append(f"{name}｜{evidence}。")
    if not lines:
        lines.append("未见紫府同宫、机月同梁、杀破狼或双禄朝垣的完整星组。")
    checks = [f"{s}在{positions[s]}" for s in ("擎羊", "陀罗", "火星", "铃星", "地空", "地劫") if s in meeting]
    if checks:
        lines.append("命宫三方四正另见" + "、".join(checks) + "，须结合实际落宫一起看。")
    lines.append("这里只核对四组星曜组合。其他宫的同宫组合不能直接当作坐命，不据此评定吉凶。")
    return lines


def build_ziwei_report(chart):
    palaces = {p["name"]: p for p in chart["palaces"]}
    ming = palaces["命宫"]
    body = next(p for p in palaces.values() if p["is_body"])
    ordered = sorted(palaces.values(), key=lambda p: p["decade"][0])
    active = next((p for p in ordered if p["current"]), None)
    summary = f"{chart['bureau']} · 命宫在{chart['ming']} · 身宫在{chart['shen']}"
    stars = ming["main"] or ming["borrowed"]
    main = "主星为" + _main_text(ming) if ming["main"] else "无主星，借看迁移宫的" + "、".join(stars)
    conclusion = f"命宫{main}，身宫{'与命宫重合' if body == ming else '落在' + body['name'] + '宫'}。"
    conclusion += f"不妨想想，{REFLECTIONS[stars[0]]}？"
    sections = []

    def section(title, items):
        sections.append({"title": title, "items": items})

    corrected = (f"东经 {chart['longitude']:g}°，真太阳时约 {chart['solar_time']}"
                 if chart["longitude"] is not None else "按钟表时间，未做真太阳时校正")
    section("校时与安命", [
        f"东八区标准时间 {chart['birth']}，{corrected}。",
        f"排盘日 {chart['chart_date']}，农历{chart['lunar_year']}年"
        f"{'闰' if chart['leap'] else ''}{chart['lunar_month']}月{chart['lunar_day']}日，"
        f"按{chart['month_used']}月{chart['hour']}时安命。",
        "正月初一换年，23 点换日。闰月前十五日归本月，十六日起归下月，保留原日序。",
        f"{chart['year_ganzhi']}年 · {chart['yin_yang']} · {summary} · 紫微在{chart['ziwei']} · "
        f"命主{chart['ming_zhu']} · 身主{chart['shen_zhu']}。",
    ])
    section("命宫三方四正", [
        f"{name}（{TOPICS[name]}）｜{_main_text(palaces[name])}" for name in FOUR
    ] + ["命宫与财帛、官禄三合，迁移为对宫。空宫只借对宫主星作参照。"])
    section("生年四化", [
        f"{s['star']}化{s['type']}在{s['palace']}（{TOPICS[s['palace']]}）｜{hint}"
        for s, hint in zip(chart["transforms"], (
            "可利用的资源有哪些？", "谁有决定权，又由谁负责？", "哪些成果可以核实？", "哪件事容易反复消耗精力？",
        ))
    ] + ["四化随生年干固定。同宫有多化时逐项看，不相互抵消。"])
    section("格局线索", _patterns(palaces))
    stage = ("尚未进入首个大限" if chart["age"] < ordered[0]["decade"][0] else "已超出十二大限范围")
    if active:
        stage = f"当前大限在{active['name']}，可回顾{TOPICS[active['name']]}方面的实际变化"
    section("大限与虚岁", [
        f"截至 {chart['as_of']} 虚岁 {chart['age']}，大限{chart['direction']}。{stage}。",
        *[f"{'当前 · ' if p['current'] else ''}{p['decade'][0]}–{p['decade'][1]} 岁"
          f"｜{p['name']}（{p['stem']}{p['branch']}） · {TOPICS[p['name']]}" for p in ordered],
    ])
    rows = []
    for name in PALACES:
        p = palaces[name]
        heading = f"{name}（{p['stem']}{p['branch']}）" + (" · 身宫" if p["is_body"] else "")
        parts = [heading, _stars_text(p, "主星") or _main_text(p)]
        for kind in ("辅煞", "杂曜"):
            names = _stars_text(p, kind)
            if names:
                parts.append(f"{kind} {names}")
        rows.append("｜".join(parts))
    section("十二宫星曜", rows)
    section("如何复核", [
        "先核实出生时刻。跨过时辰或换日边界，命身宫和安星可能改变。",
        "星名后的庙、旺、得、利、平、不、陷是全书派亮度标记，空白表示未标注。亮度不代表事件概率。",
        "本命盘只作传统文化研究与自我观察。疾厄等宫名不能用于诊断或判断寿命，重要决定请依据现实证据。",
    ])
    return {"plain_conclusion": conclusion, "summary": summary, "sections": sections}
