"""本命格局核验。只从十二宫的实坐星建索引，不读取借星或大限。"""

from config.wuxing_rules import DIZHI_ORDER
from config.ziwei_data import MAIN_STARS
from config.ziwei_patterns import DISPUTED, RULES, TABLES

FOUR = ("命宫", "财帛", "官禄", "迁移")
NEIGHBORS = {"兄弟", "父母"}
HELPERS = ("左辅", "右弼", "文昌", "文曲", "天魁", "天钺", "禄存", "天马")
VOID = ("旬空", "副旬", "截空", "副截")
HARD = ("擎羊", "陀罗", "火星", "铃星")
KONG_JIE = ("地空", "地劫")


class _Analysis:
    def __init__(self, palaces):
        self.palaces = {p["name"]: p for p in palaces}
        self.body = next(p["name"] for p in palaces if p["is_body"])
        self.stars = {
            s["name"]: {
                "star": s["name"], "palace": p["name"], "branch": p["branch"],
                "brightness": s["brightness"], "transform": s["transform"],
            }
            for p in palaces for s in p["stars"]
        }
        self.loc = {s: info["palace"] for s, info in self.stars.items()}
        self.branch = {s: info["branch"] for s, info in self.stars.items()}
        self.brightness = {s: info["brightness"] for s, info in self.stars.items()}
        self.hua = {info["transform"]: s for s, info in self.stars.items() if info["transform"]}
        self.by_palace = {p["name"]: {s["name"] for s in p["stars"]} for p in palaces}
        self.ming = self.by_palace["命宫"]
        self.meeting = set().union(*(self.by_palace[name] for name in FOUR))
        self.hits = {}
        self.partials = []

    def apart(self, a, b):
        return (DIZHI_ORDER.index(self.branch[b]) - DIZHI_ORDER.index(self.branch[a])) % 12

    def split(self, a, b, palaces):
        return {self.loc[a], self.loc[b]} == set(palaces)

    def add(self, code, names, scope, missing=()):
        rule = RULES[code]
        item = {
            "id": code, "name": rule.name, "aliases": list(rule.aliases),
            "source": TABLES[code[0]] + (f"第{int(code[1:])}条" if code[0] != "C" else ""),
            "disputed": code in DISPUTED, "scope": scope, "condition": rule.condition,
            "evidence": [self.stars[s] for s in dict.fromkeys(names)],
            "support": [], "limits": [], "missing": list(missing),
            "reflection": "" if missing else rule.reflection,
            "also": [], "related": [],
        }
        if missing:
            self.partials.append(item)
        else:
            self.hits[code] = item

    def strict(self):
        """按 G/F/P 三表的可执行条目判定。相似但不满足的情况单列，不计入命中。"""
        add, loc, zhi, light = self.add, self.loc, self.branch, self.brightness
        m, meet = self.ming, self.meeting
        ming_branch = self.palaces["命宫"]["branch"]
        lu, quan, ke = (self.hua[h] for h in "禄权科")
        good = [s for s in (*HELPERS, lu, quan, ke) if s in m]
        void = [s for s in VOID if s in m]
        if self.split("太阳", "太阴", NEIGHBORS):
            missing = []
            if void:
                missing.append(f"命宫见{'、'.join(void)}，未过空亡这一关。")
            if not good:
                missing.append("命宫没有左右、昌曲、魁钺、禄存、天马或生年禄权科。")
            add("G01", ["太阳", "太阴", *good, *void], "夹命", missing)
        if zhi["太阳"] == "卯" and loc["太阳"] in ("命宫", "官禄"):
            add("G02", ["太阳"], loc["太阳"])
        if "太阴" in m and ming_branch == "亥":
            add("G03", ["太阴"], "命宫")
        if loc["太阴"] == "田宅" and zhi["太阴"] == "子":
            add("G04", ["太阴"], "田宅")
        if "紫微" in m:
            flank = self.split("左辅", "右弼", NEIGHBORS)
            if flank or {"左辅", "右弼"} <= meet:
                add("G05", ["紫微", "左辅", "右弼"], "夹命" if flank else "命宫三方四正")
            if {"左辅", "右弼"} <= meet:
                absent = [s for s in ("左辅", "右弼") if s not in m]
                missing = [f"{'、'.join(absent)}只会照，未与紫微同守命宫。"] if absent else []
                add("G06", ["紫微", "左辅", "右弼"], "命宫", missing)
        # 命宫沿地支顺行下一宫是父母，逆行上一宫是兄弟。
        nearby_lu = [s for s in ("禄存", lu) if loc[s] in ("命宫", "父母")]
        if {"天马", "天相"} <= m and nearby_lu:
            add("G08", ["天马", "天相", *nearby_lu], "命宫与邻宫")
        if self.split("天魁", "天钺", ("命宫", "迁移")):
            add("G09", ["天魁", "天钺"], "命迁相对")
        if "七杀" in m and ming_branch in "子午寅申":
            add("G11", ["七杀"], "命宫")
        if zhi["太阳"] == "巳" and zhi["太阴"] == "酉" and ming_branch in "巳酉":
            add("G12", ["太阳", "太阴"], "命宫与三合宫")
        if ming_branch == "未" and not m & MAIN_STARS and {"太阳", "太阴"} <= self.by_palace["迁移"]:
            add("G13", ["太阳", "太阴"], "命宫空，迁移实坐")
        if {"太阳", "太阴"} <= m:
            add("G14", ["太阳", "太阴"], "命宫")
        if loc["天刑"] == loc["廉贞"] and loc["天刑"] in ("命宫", self.body):
            add("G15", ["天刑", "廉贞"], "命宫" if "天刑" in m else f"身宫在{self.body}")
        if {lu, quan, ke} <= meet:
            add("G16", [ke, quan, lu], "命宫三方四正")
        if {"贪狼", "火星"} <= m:
            missing = [f"{s}的亮度为{light[s] or '空白'}，未达庙旺。" for s in ("贪狼", "火星")
                       if light[s] not in ("庙", "旺")]
            add("G17", ["贪狼", "火星"], "命宫", missing)
        if ming_branch == "卯" and "武曲" in m:
            add("G18", ["武曲"], "命宫")
        if {"天府", "天相"} <= meet:
            missing = []
            if ming_branch not in "寅申":
                missing.append(f"命在{ming_branch}，不在寅或申。")
            if not self.split("天府", "天相", ("财帛", "官禄")):
                missing.append("天府和天相没有分守财帛、官禄。")
            add("G19", ["天府", "天相"], "命宫三方四正", missing)
        if ming_branch in "寅申" and {"紫微", "天府"} <= m:
            add("G20", ["紫微", "天府"], "命宫")
        if {lu, quan} <= m and all(light[s] != "陷" for s in (lu, quan)):
            add("G22", [quan, lu], "命宫")
        if ming_branch in "丑辰未戌" and "擎羊" in m and good:
            add("G23", ["擎羊", *good], "命宫")
        if ming_branch == "卯" and {"巨门", "天机"} <= m:
            add("G24", ["巨门", "天机"], "命宫")
        if "禄存" in m and loc[lu] == "迁移":
            add("G25", ["禄存", lu], "命迁相对")
        if ke in m and loc["禄存"] == "迁移":
            add("G26", [ke, "禄存"], "命迁相对")

        if loc["武曲"] in ("命宫", "财帛") and self.apart("太阴", "武曲") == self.apart("武曲", "太阳") == 1:
            add("F02", ["武曲", "太阴", "太阳"], loc["武曲"] + "与邻宫")
        if "天马" in m and loc["武曲"] == "兄弟" and loc["禄存"] == "父母":
            add("F03", ["天马", "武曲", "禄存"], "夹命")
        if loc["太阳"] == loc["太阴"] == "田宅":
            add("F05", ["太阳", "太阴"], "田宅")
        if ming_branch == "午" and m & MAIN_STARS == {"太阳"}:
            add("F06", ["太阳"], "命宫")

        if void and "廉贞" in m:
            add("P01", ["廉贞", *void], "命宫")
        wealth = [s for s in ("禄存", lu) if s in m]
        kong_jie = [s for s in KONG_JIE if s in m]
        if void and wealth and len(kong_jie) == 2:
            add("P02", [*wealth, *void, *kong_jie], "命宫")
        if void and "天马" in m:
            add("P03", ["天马", *void], "命宫")
        dim = [s for s in ("太阳", "太阴") if light[s] == "陷"]
        if dim and "巨门" in meet and light["巨门"] == "陷":
            add("P04", ["巨门", *dim], "命宫三方四正与日月")
        if self.body != "命宫" and self.split("武曲", "廉贞", ("命宫", self.body)):
            add("P05", ["武曲", "廉贞"], f"命宫与身宫（{self.body}）")
        if "破军" in m and light["破军"] == "陷":
            add("P06", ["破军"], "命宫")
        hard = [s for s in HARD if s in m]
        if len(hard) >= 2 and any(light[s] == "陷" for s in hard):
            add("P07", hard, "命宫")
        if len(wealth) == 2 and kong_jie:
            add("P08", [*wealth, *kong_jie], "命宫")

    def common(self):
        add, loc, meet = self.add, self.loc, self.meeting
        lu, quan, ke, ji = (self.hua[h] for h in "禄权科忌")
        for code, a, b in (
            ("C01", "紫微", "天府"), ("C09", "廉贞", "天相"),
            ("C10", "武曲", "七杀"), ("C11", "天同", "天梁"),
            ("C12", "太阳", "太阴"), ("C13", "巨门", "太阳"),
        ):
            if loc[a] != loc[b]:
                continue
            if code == "C12" and self.branch[a] not in "丑未":
                continue
            if code == "C13" and self.branch[a] not in "寅申":
                continue
            add(code, [a, b], "同守命宫" if a in self.ming else f"同在{loc[a]}，未坐命")

        for code, stars in (
            ("C02", ("天机", "太阴", "天同", "天梁")),
            ("C03", ("七杀", "破军", "贪狼")),
            ("C04", ("禄存", lu)),
            ("C05", ("太阳", "天梁", "文昌", "禄存")),
            ("C22", ("左辅", "右弼")),
            ("C23", ("天魁", "天钺")),
            ("C25", ("廉贞", "七杀", "擎羊")),
            ("C26", ("巨门", "火星", "擎羊")),
            ("C27", ("铃星", "文昌", "陀罗", "武曲")),
        ):
            absent = [s for s in stars if s not in meet]
            if not absent:
                add(code, stars, "命宫三方四正")
            elif code == "C02" and len(absent) == 1:
                star = absent[0]
                add(code, stars, "仅三星会照", [f"{star}实坐{loc[star]}，不在命财官迁，借星不计。"])

        for code, star in (("C06", "火星"), ("C07", "铃星")):
            # 第二层会照须以贪狼所在宫为中心。
            delta = self.apart("贪狼", star)
            if "贪狼" in meet and delta in (0, 4, 6, 8):
                relation = {0: "同宫", 6: "对照"}.get(delta, "三合")
                add(code, ["贪狼", star], f"贪狼与{star}{relation}")
        if {"武曲", "贪狼"} & meet and self.apart("武曲", "贪狼") in (0, 6):
            add("C08", ["武曲", "贪狼"], "同宫" if loc["武曲"] == loc["贪狼"] else "对照")
        if "巨门" in self.ming and self.branch["巨门"] in "子午":
            add("C14", ["巨门"], "命宫")
        for code, a, b in (
            ("C15", "左辅", "右弼"), ("C16", "文昌", "文曲"), ("C17", "天魁", "天钺"),
            ("C19", "火星", "铃星"), ("C20", "地空", "地劫"),
        ):
            if self.split(a, b, NEIGHBORS):
                add(code, [a, b], "夹命")
        if ji in self.ming and self.split("擎羊", "陀罗", NEIGHBORS):
            add("C18", [ji, "擎羊", "陀罗"], "夹命")
        if {"文昌", "文曲"} <= self.ming:
            add("C28", ["文昌", "文曲"], "命宫")
        elif {"文昌", "文曲"} <= meet:
            add("C21", ["文昌", "文曲"], "命宫三方四正")
        if {ke, quan} <= meet & MAIN_STARS:
            add("C24", [ke, quan], "命宫三方四正")

    def context(self, item):
        """辅助和限制只改变读法，不能代替入格门槛。每条提示都列出实际星位。"""
        code = item["id"]
        loc, light, meet = self.loc, self.brightness, self.meeting
        support, limits = item["support"], item["limits"]
        first = item["evidence"][0]["star"]
        here = self.by_palace[loc[first]]
        hard = [s for s in HARD if s in meet]
        lu, quan, ke, ji = (self.hua[h] for h in "禄权科忌")

        def note(target, reason, stars):
            facts = "、".join(f"{s}在{loc[s]}" for s in stars)
            if facts:
                target.append(f"{reason}（{facts}）")

        if code in {"C01", "C03"} and {"左辅", "右弼"} <= meet:
            note(support, "左辅右弼同会命宫三方四正", ("左辅", "右弼"))
        if code in {"C01", "C02", "G06", "G13"}:
            note(support, "命宫三方四正见文昌或文曲", [s for s in ("文昌", "文曲") if s in meet])
        if code in {"C02", "C05"} and ke in meet:
            note(support, "会化科", [ke])
        if code == "C03":
            note(support, "会禄或权", [s for s in (lu, quan) if s in meet])
        if code in {"C03", "C04", "G25"}:
            note(limits, "命宫见地空或地劫", [s for s in KONG_JIE if s in self.ming])
        if code in {"C02", "G19", "C14"}:
            note(limits, "命宫见四煞中的星曜", [s for s in HARD if s in self.ming])
        if ((code in {"C02", "C03", "G19"} and len(hard) >= 3)
                or (code in {"C05", "G13"} and len(hard) >= 2)):
            note(limits, "命宫三方四正有多颗煞星", hard)
        if code == "C01":
            note(limits, "紫府所在宫见地空或地劫", [s for s in KONG_JIE if s in here])
            local_hard = [s for s in HARD if s in here]
            if len(local_hard) >= 2:
                note(limits, "紫府所在宫另见多颗煞星", local_hard)
        if code in {"C06", "C07", "C08"}:
            note(limits, f"{first}所在宫见擎羊、陀罗、地空或地劫", [s for s in ("擎羊", "陀罗", *KONG_JIE) if s in here])
            if code == "C08":
                note(support, "命宫三方四正另见火星或铃星", [s for s in ("火星", "铃星") if s in meet])
        if code in {"C10", "C11", "C12"}:
            note(limits, "同宫另见煞星", [s for s in HARD if s in here])
        if code == "C09" and "擎羊" in here:
            note(limits, "廉相同宫见擎羊", ["擎羊"])
        if code in {"C05", "C06", "C07", "G01"}:
            for e in item["evidence"][:2 if code in {"C05", "G01"} else 1]:
                star = e["star"]
                if light[star] in ("庙", "旺"):
                    note(support, f"{star}亮度为{light[star]}", [star])
                elif light[star] in ("陷", "不") and star in ("太阳", "太阴"):
                    note(limits, f"{star}亮度为{light[star]}", [star])
        if code in {"C06", "C07", "C08", "C09", "C10", "C11", "C13", "C14"}:
            if first in (lu, quan):
                note(support, "主星化" + self.stars[first]["transform"], [first])
            if first == ji:
                note(limits, "主星化忌", [first])

    def result(self):
        self.strict()
        self.common()
        for hit in self.hits.values():
            self.context(hit)
        # 更具体的条件优先展示。保留被归并的规则号和限制，便于复查，不叠加评分。
        for code, related in (
            ("G05", "C22"), ("G05", "C15"), ("G06", "G05"), ("G09", "C23"),
            ("G13", "C12"), ("G14", "C12"), ("F05", "C12"), ("G16", "C24"),
            ("G17", "C06"), ("G20", "C01"), ("G25", "C04"),
        ):
            if code not in self.hits or related not in self.hits:
                continue
            keep = self.hits[code]
            other = self.hits.pop(related)
            keep["also"].extend([related, *other["also"]])
            keep["related"].extend([other["name"], *other["related"]])
            for key in ("support", "limits"):
                keep[key].extend(s for s in other[key] if s not in keep[key])

        def priority(hit):
            seats = {e["palace"] for e in hit["evidence"]}
            return hit["disputed"], not seats.intersection(FOUR), hit["id"].startswith("C"), "命宫" not in seats

        return {"matches": sorted(self.hits.values(), key=priority), "partials": self.partials}


def analyze_patterns(palaces):
    """传入已安星的十二宫，返回有实证的本命格局和单独列出的近似组合。"""
    return _Analysis(palaces).result()
