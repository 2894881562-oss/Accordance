"""紫微报告与复排标识，CLI 和 Web 共用。"""

import hashlib

from config.ziwei_data import PALACES
from core.ziwei_patterns import FOUR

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


# 以两颗主星的组合提问，不把排星顺序当作主次。键从紫微星系写到天府星系。
PAIR_REFLECTIONS = {
    "紫微天府": "定方向时，给后续执行留下了多少余力",
    "紫微贪狼": "新机会不断出现时，你用什么标准守住主线",
    "紫微天相": "承担统筹责任时，怎样让不同意见也能被听到",
    "紫微七杀": "需要快速拍板时，哪些决定仍应留给团队",
    "紫微破军": "主导改变时，想保留哪些已经有效的做法",
    "天机太阴": "反复推演的计划里，哪一条假设最值得先验证",
    "天机巨门": "对方案有疑问时，什么事实能帮双方结束争论",
    "天机天梁": "替别人想办法时，是否先问过对方真正需要什么",
    "太阳太阴": "对外承诺和自己需要的休息时间能否兼顾",
    "太阳巨门": "公开表达不同意见前，哪些事实还需要查证",
    "太阳天梁": "主动承担责任时，怎样避免包办别人的选择",
    "武曲天府": "资源有限时，你准备留下多少机动余量",
    "武曲贪狼": "面对多个机会，哪一个最值得先投入有限的精力",
    "武曲天相": "分配任务和资源时，怎样让各方看懂依据",
    "武曲七杀": "必须迅速行动时，什么条件会让你暂缓投入",
    "武曲破军": "替换旧做法的成本，是否也算上了交接与返工",
    "天同太阴": "哪些安稳来自充分准备，哪些来自暂时回避",
    "天同巨门": "为了维持和气，有哪些分歧还没有说清",
    "天同天梁": "照顾别人时，怎样给自己保留休息的空间",
    "廉贞天府": "为守住承诺，需要提前留出什么资源",
    "廉贞贪狼": "遇到有吸引力的新选择时，哪些约定需要先说明",
    "廉贞天相": "规则与人情冲突时，你会怎样向两边解释取舍",
    "廉贞七杀": "需要果断处理分歧时，怎样守住事先约定的边界",
    "廉贞破军": "改变既有规则前，哪些受影响的人需要先参与讨论",
}
HUA_FOCUS = {"禄": "可用资源", "权": "责任与权限", "科": "成果与凭证", "忌": "反复消耗"}
HUA_REVIEW = {
    "禄权": "获得资源的同时，谁承担相应的责任？",
    "禄科": "如何把已有条件转化为能核实的成果？",
    "禄忌": "同一件事带来的便利，是否也伴随着持续投入？",
    "权科": "负责决定的人能否清楚说明判断依据？",
    "权忌": "反复卡住的环节，是否存在有责任却无权限的情况？",
    "科忌": "已有凭证能否解释反复出现的疑问？",
}


def _reflection(stars):
    if len(stars) == 1:
        return REFLECTIONS[stars[0]]
    pair = "".join(stars)
    return PAIR_REFLECTIONS.get(pair) or PAIR_REFLECTIONS["".join(reversed(stars))]


def _transform_lines(transforms):
    """用四化类型而非数组位置关联释义，同宫时保留全部化星及其分工。"""
    grouped = {}
    for t in sorted(transforms, key=lambda t: "禄权科忌".index(t["type"])):
        grouped.setdefault(t["palace"], []).append(t)
    lines = []
    for palace, group in grouped.items():
        kinds = "".join(t["type"] for t in group)
        stars = "、".join(f"{t['star']}化{t['type']}（{HUA_FOCUS[t['type']]}）" for t in group)
        line = f"{palace}（{TOPICS[palace]}）｜{stars}。"
        if len(group) >= 2:
            review = HUA_REVIEW.get(kinds, "分别核对这些因素，哪些互相支持，哪些会争用同一份精力？")
            line += f"{'双三四'[len(group) - 2]}化同宫，{review}"
        lines.append(line)
    return lines + ["本命四化随生年干固定，只记在实坐宫。同宫多化各有侧重，借星不把四化带到对宫。"]


def _pattern_lines(analysis):
    lines = []
    if not analysis["matches"]:
        lines.append("当前收录的规则未见完整组合。仍可逐宫核对主星和四化。")
    for item in analysis["matches"] + analysis["partials"]:
        state = "条件未齐" if item["missing"] else "符合条件"
        if item["disputed"]:
            state += " · 读法有分歧"
        evidence = []
        for e in item["evidence"]:
            transform = "化" + e["transform"] if e["transform"] else ""
            seat = "·".join(filter(None, [e["branch"], e["brightness"]]))
            evidence.append(f"{e['star']}{transform}在{e['palace']}（{seat}）")
        title = f"{item['name']}｜{state} · {item['scope']} · {item['source']}"
        lines.append(f"{title}。{item['condition']}")
        lines.append("实盘见" + "、".join(evidence) + "。")
        if item["aliases"]:
            lines.append("又称" + "、".join(item["aliases"]) + "。")
        if item["related"]:
            lines.append("同时符合" + "、".join(item["related"]) + "，合并解读。")
        for key, label in (("support", "合参"), ("limits", "留意"), ("missing", "未满足")):
            if item[key]:
                lines.append(f"{label}｜" + "。".join(s.rstrip("。") for s in item[key]) + "。")
        if item["reflection"]:
            lines.append("复核｜" + item["reflection"])
    return lines


def _ming_lines(palaces, body):
    ming = palaces["命宫"]
    lines = []
    for name in FOUR:
        p = palaces[name]
        stars = _stars_text(p, "主星") or _main_text(p)
        # 空宫也可能有辅星实坐并带生年四化。
        other = [s["name"] + "化" + s["transform"] for s in p["stars"]
                 if s["kind"] != "主星" and s["transform"]]
        if other:
            stars += "，另有" + "、".join(other) + "实坐"
        lines.append(f"{name}（{TOPICS[name]}）｜{stars}")
    if not ming["main"]:
        lines.append("命宫无实坐主星，借看迁移宫时，可对照环境变化前后的不同表现。")
    if body["name"] == "命宫":
        lines.append("命身同宫，可对照自己的判断和实际行动是否一致。")
    else:
        name = body["name"]
        lines.append(f"身宫在{name}，{_main_text(body)}。回顾{TOPICS[name]}，实际行动与最初打算有何不同？")
    lines.append("命宫与财帛、官禄三合，迁移为对宫。空宫只借对宫主星作参照。")
    return lines


def _time_lines(chart):
    check = chart["time_review"]
    lines = [
        f"按本次经度设置，东八区钟表时间从 {check['start']} 至 {check['end']}（含首尾整分钟）"
        f"均按 {chart['chart_date']} {chart['hour']}时排同一本命盘。",
    ]
    if check["changed"]:
        lines.append(f"若不校正，为 {check['uncorrected_date']} {check['uncorrected_hour']}时。"
                     "本次以真太阳时为准。")
    for label, item in (("前一时辰", check["before"]), ("后一时辰", check["after"])):
        stars = "、".join(item["main"]) or "无实坐主星"
        lines.append(
            f"{label}｜钟表 {item['clock']}，排盘日 {item['chart_date']} {item['hour']}时，"
            f"{item['year_ganzhi']}年，命宫在{item['ming']}（{stars}），身宫在{item['shen']}，{item['bureau']}。"
        )
    lines.append("若出生记录的误差跨过上述范围，请先核实时间。相邻时辰只供对照，不另写入历史。")
    return lines


def _period_lines(chart):
    periods = chart["periods"]
    leap = "闰" if periods["leap"] else ""
    converted = f"{periods['lunar_year']}年{leap}{periods['lunar_month']}月{periods['lunar_day']}日"
    note = ""
    if chart["as_of"] != periods["effective_date"]:
        note = f"（出生时已换日，按 {periods['effective_date']}）"
    lines = [
        f"查询日 {chart['as_of']}{note}，农历{converted}，虚岁 {chart['age']}。"
        f"按{periods['month_used']}月推流月干。",
    ]
    layers = [("本命", chart["transforms"])]
    for key in ("decade", "annual", "monthly"):
        layer = periods[key]
        if not layer:
            lines.append("本盘十二大限已结束，仅列流年与流月。")
            continue
        name = layer["name"]
        if key == "decade":
            label = f"{name}在本命{layer['palace']}，宫干支{layer['ganzhi']}"
        elif key == "annual":
            label = f"流年{layer['ganzhi']}，年命宫在本命{layer['palace']}"
        else:
            label = f"流月{layer['ganzhi']}，按月干{layer['stem']}取四化"
        text = "、".join(f"{t['star']}化{t['type']}在{t['palace']}" for t in layer["transforms"])
        lines.append(f"{label}｜{text}。")
        layers.append((name, layer["transforms"]))

    by_star = {}
    for name, transforms in layers:
        for item in transforms:
            star = item["star"], item["palace"]
            by_star.setdefault(star, {}).setdefault(item["type"], []).append(name)
    for (star, seat), groups in by_star.items():
        if len(groups) > 1:
            detail = "，".join(f"{'与'.join(names)}化{kind}" for kind, names in groups.items())
            lines.append(f"同星对照｜{star}在{seat}，{detail}。")
    lines.append("各层按不同时间范围查阅。星曜仍在本命实坐宫，四化分层保留，不相互抵消，也不改判本命格局。")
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
    seated = [t["star"] + "化" + t["type"] for t in chart["transforms"] if t["palace"] == "命宫"]
    hua = "，本宫有" + "、".join(seated) if seated else ""
    body_text = "命身同宫" if body is ming else f"身宫落在{body['name']}宫"
    conclusion = f"命宫{main}{hua}，{body_text}。{_reflection(stars)}？"
    if chart["time_review"]["changed"]:
        conclusion += "校时已改变时辰或排盘日，请查看时辰对照。"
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
    section("时辰对照", _time_lines(chart))
    section("命宫三方四正", _ming_lines(palaces, body))
    section("生年四化", _transform_lines(chart["transforms"]))
    section("格局线索", _pattern_lines(chart["pattern_analysis"]))
    stage = ("尚未进入首个大限" if chart["age"] < ordered[0]["decade"][0] else "已超出十二大限范围")
    if active:
        stage = f"所查大限在{active['name']}，可回顾{TOPICS[active['name']]}方面的实际变化"
    section("大限与虚岁", [
        f"截至 {chart['as_of']} 虚岁 {chart['age']}，大限{chart['direction']}。{stage}。",
        *[f"{'所查 · ' if p['current'] else ''}{p['decade'][0]}–{p['decade'][1]} 岁"
          f"（农历 {chart['lunar_year'] + p['decade'][0] - 1}–{chart['lunar_year'] + p['decade'][1] - 1} 年）"
          f"｜{p['name']}（{p['stem']}{p['branch']}） · {TOPICS[p['name']]}" for p in ordered],
    ])
    section("运限四化", _period_lines(chart))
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
