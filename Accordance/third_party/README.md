# 紫微斗数移植记录

本项目的 `config/ziwei_data.py`、`core/ziwei.py`、解读与测试参考以下 MIT 代码，改用 Python 实现。

- [Renhuai123/ziwei-doushu，版本 303ec3b](https://github.com/Renhuai123/ziwei-doushu/tree/303ec3bf266a24d17fb209ef75b917e217cad4ef/lib/ziwei) © 2026 紫微研究。[许可原文](ziwei-doushu-LICENSE.txt)。参考 algorithm、chart-entry、true-solar-time、school-config、school-data、patterns 及回归样例。亮度由该版本 schoolStarBrightness 的 QS 结果按子至亥取出，空值保留为空。KY1 魁钺、年支大耗、截空副截及旬空副旬均按其默认值处理。
- [SylarLong/iztro 2.6.1](https://www.npmjs.com/package/iztro/v/2.6.1) © 2023 All Contributors。[许可原文](iztro-LICENSE.txt)。参照上游锁定版本的宫位、安星、五行局、大限和四化算法。
- 公农历转换依赖 [lunar-python 1.5.0](https://pypi.org/project/lunar-python/1.5.0/)，由 pip 安装。上游对照使用 lunar-javascript 1.7.7 和 iztro。未引入上游解读数据集、讲课原话、图像、数据库或在线服务。

## 规则与验证

只处理东八区标准时间。可填东经，先按经度差和均时差修正，再按 23 点换日。未自动还原夏令时。斗数年用农历正月初一，闰月初一至十五归本月，十六起归下月。安紫微取实际农历日，跟随 generateChart 默认 split 路径的 bySolar 行为，不取展示辅助函数归月后可能截短的日数。虚岁按排盘农历年与查询农历年的差加一，起限前及十二限外不强行标当前大限。四化固定于生年，借星独立记录，不重复计星。

`tests/test_ziwei.py` 的指纹来自上述上游版本实跑结果。按测试中的日期、小时、性别顺序调用 generateChart，hour 传整点小时除以二，gender 取 male 或 female。上游取 2026 农历年计算虚岁。每条按以下顺序组成数组。

1. 原日期字符串、整点小时、中文性别、命盘数组。
2. 命盘数组依次是 mingGongBranch、shenGongBranch、mingZhu、shenZhu、wuxingJuName、ziweiPos、yinYangGender、currentAge，再逐个追加按地支从子到亥排列的 12 个宫数组。
3. 宫数组含 name、stem、daXianAge、borrowedStars（缺省空数组）和星名到 brightnessRaw 与 siHua 拼接值的映射（空值用空串）。

用测试相同的 JSON 规则对每条记录排序键、去空白、UTF-8 编码，依次送入同一个 SHA-256。上游完整性样本 768 盘，另有 14 日 × 12 时辰 × 2 性别，共 1,104 盘。测试还单独覆盖真太阳时跨日和同宫多化。对照证明的是这些样本的字段一致性，无法证明术数预测有效。
