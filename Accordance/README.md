# Accordance 应用目录

这里是项目的实际 Python 源码目录。

## 运行

```bash
python -m pip install -r ../requirements.txt
python main.py
```

CLI 问事入口与 Web 使用相同的必填、长度和固定选项边界，不再用“未命名问题”等占位内容继续起卦。分析完成后先显示简短结论；只有明确输入 `y`、`yes` 或“是”才展开完整依据，直接回车默认返回菜单。

运行不写入正式历史的标准回归测试：

```bash
python -m unittest discover -s tests -v
```

测试功能时可临时重定向或禁用 CLI 历史，避免测试问题写入正式复问记录：

```powershell
$env:ACCORDANCE_HISTORY_FILE = "$PWD\.data\test_question_history.json"
python main.py

$env:ACCORDANCE_HISTORY_DISABLED = "1"
python main.py
```

## 紫微斗数

命令行选择 `10` 或打开 Web 的 `/features/ziwei`。向 `/api/divinations/ziwei` 提交以下 JSON 并指定 `Accept: application/json` 可获取分节报告和 `raw_result.ziwei`。同盘复排时先检查 `duplicate_check.confirmation_required`，用户确认后带 `force: true` 重新提交。

```json
{"birth_date":"1990-01-01","birth_hour":12,"birth_minute":30,"gender":"男","longitude":116.4,"as_of":"2023-01-22"}
```

时间统一用东八区标准时间，东经可选。不采集位置，不把出生资料发给外部服务。Web 返回值含出生资料，请勿公开分享。详见[移植范围与历法约定](third_party/README.md)。

时辰复核见 `raw_result.ziwei.time_review`。按本次经度设置，`start` 和 `end` 是同盘钟表时间的首尾整分钟。`before` 和 `after` 给出相邻一分钟的命身宫、命宫实坐主星和五行局。校时引起时支或排盘日变化时 `changed` 为真。这些字段含出生时间线索，不写入历史。

运限查询日 `as_of` 可省略，默认东八区今天。可查公历出生日至 2100-12-31。换查询日仍是同一张本命盘，保留复排提醒。原有 `transforms` 与宫内 `transform` 均指生年四化。

- `raw_result.ziwei.periods` 返回查询日的农历日期、闰月、归月和 `effective_date`。出生当天若排盘已跨日，生效日取排盘日。
- `decade` 的名称在起限前为童限，进入首限后为大限，超出十二大限后该字段为 `null`。`annual` 和 `monthly` 分别为流年和流月。每一层的 `transforms` 都按禄、权、科、忌列出四颗星及实坐宫位。
- `palace` 表示该层命宫对应的本命宫。流月只按月干看四化，`palace` 为 `null`。本例查询日恰逢农历新年，虚岁 35，进入 35–44 岁大限。贪狼在子女宫，本命化权、大限化禄、流年化忌。

格局数据位于 `raw_result.ziwei.pattern_analysis`。命盘数据、解读和历史摘要各有用途，请勿把带出生资料的完整返回值写入历史。

- `matches` 只收录符合当前判据的组合。按 `id` 和 `also` 可还原归并前的规则编号。`related` 为合并的格名，`aliases` 为别称。
- `partials` 单列可解释的近似情况，`missing` 指出缺项。空宫借星不重复计入，未满足的组合不附解读。
- `scope`、`condition`、`source`、`disputed` 分别标记范围、判据、出处和读法分歧。`evidence` 列出实坐星、宫位、地支、亮度和四化。`support` 和 `limits` 是合参提示，不改变是否符合条件。
- 例如示例日期的 12 时 30 分按钟表时间排盘，天同在福德，机月同梁只列入 `partials`。武曲化禄、文曲化忌同时在田宅宫。

## 移动端 Web

当前阶段按本机/同一局域网使用。电脑终端关闭、电脑休眠、断网或切换网络后，手机端会停止访问。

从项目根目录启动 Windows 脚本：

```powershell
.\start_local_web.ps1
```

也可以手动启动：

```bash
cd ..
python -m pip install -r requirements.txt
cd Accordance
uvicorn web.app:app --host 0.0.0.0 --port 8000
```

同一 Wi-Fi 或同一手机热点下，手机访问 `http://电脑局域网IP:8000`。Web 版按匿名设备隔离历史记录，不需要注册登录；本机 Web 历史默认保存在 `Accordance/.data/web_clients/`，不会进入 GitHub。
需要凝神的问事入口会在浏览器和服务端同时校验默念步骤；资料变更后必须重新凝神，直接调用 API 也不能用零值绕过。
应用统一拒绝超过 64KB 的请求体，并设置禁止嵌入、同源内容策略及摄像头/麦克风/定位禁用头；即使不经过 Caddy 也保持相同边界。
匿名设备 Cookie 在本机 HTTP 下保持可用，经 HTTPS/Caddy 访问时自动增加 `Secure`，并始终限制为 HttpOnly、SameSite=Lax、全站路径。

云服务器、Docker/Caddy 和公网部署文件仍保留在仓库中，但当前不是必需步骤。

## 目录结构

```text
config/                    基础数据与规则
  bagua_data.py              八卦、八宫、体用生克象义
  ziwei_data.py             紫微星曜、四化、亮度与宫名
  ziwei_patterns.py         格局条件、别名与复核建议
  bazi_data.py               八字十神、藏干、阶段与格局基础数据
  qimen_data.py              奇门九宫、八门、九星、八神、三奇六仪、六甲遁仪与场景规则
  hexagram_data.py            六十四卦全录（卦辞+爻辞+互错综映射）
  hexagram_calibration.py     六十四卦象义校准（主轴/宜用/风险）
  naja_data.py                京房纳甲、世应、六亲六神十二长生
  wuxing_rules.py             五行生克、天干地支、六冲六合、三合三会、刑冲合害
  daxiang_data.py             六十四卦大象传（《象传》）
  tuanzhuan_data.py           六十四卦彖传（《彖传》）      ← 新增
  shensha_data.py             神煞子系统（天乙贵人、文昌、驿马等）← 新增
  yijing_philosophy.py        人本哲学、卦德修养、吉凶处境建议
  traditional_sources.py      传统依据链、问类现实校验与实占边界

core/                    核心逻辑
  ziwei.py                    紫微斗数本命盘与真太阳时
  ziwei_patterns.py           按实坐星核验格局和缺项
  ziwei_periods.py            童限、大限、流年、流月四化
  ziwei_report.py             命身宫、三方四正、格局与大限报告
  bazi.py                     四柱八字基础分析 + 大运流年 + 临界时辰对照
  qimen.py                    奇门运筹分析（方位/时机窗口/格局诊断/遁甲/主客矩阵/行动方案/执行闸门/综合裁决/置信度，简化九宫盘）
  divination.py               多种起卦法（时间/动态/姓名/三爻/日卦）
  zhuanggua.py                完整装卦引擎 + 卦身 + 进神退神 + 反吟伏吟
  interpretation.py           综合解卦（纳甲+体用+用神+彖传+卦身+神煞+简短结论）
  qi_context.py               气机计算（精确日干支、旬空、月建、时干支）
  question_history.py         问题历史（持久化 + 中文语义去重 + 分层拦截 + 记录压缩）
  method_selector.py          起卦法选择器
  rule_audit.py               纳甲/世应/卦象校准/选择器一致性审计
  question_precheck.py        起卦前问事校准（问类/用神/方法边界）

modules/                 功能模块
  ziwei.py                    紫微斗数 CLI（主菜单 10）
  bazi.py                     八字基础分析 CLI
  qimen.py                    奇门运筹 CLI
  full_divination.py          六爻详占
  quick_divination.py         三爻快占
  name_divination.py          姓名起卦
  daily_fortune.py            当日气运
  item_search.py              寻物专项
  decision_helper.py          二选一决策
  method_selector.py          起卦法选择器 CLI
  rule_audit.py               规则数据审计 CLI

main.py                  命令行主入口
```

本项目仅作传统文化研究与象征化参考，不替代现实分析和专业意见。
