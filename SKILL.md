---
name: research-table-audit
description: 用于科研表格、数据字典与 SQLite 的多步骤分析。需要清洗、分组统计、绘图、数据库查询、原始记录追踪或交付可复算报告时调用。
---

### 先执行与题意匹配的分支

先读取 /input/case.json、task.md、原文件和 SQLite 结构。列出每一个 output_contract 键及其依据。在 /app/work 写计划，最终交付 /app/output/result.json 及完整附件。脚本输出是计算证据，需要按原合同回填。对每个指标单独配置，真正重复的记录需有身份依据，连续变量不要任意分箱。逐列核对原名、别名、单位和含义，保留输入版本，按相同投影核验 SQL 行数、空值和重复次数。数据库不一致先核查来源、类型与精度。

- 分组差异沿用 analysis；相关或调整分析用 model，选定连续结局 value 和定量 predictors。以下仅为独立样本的语法示例，将字段、单位、假设换成实际定义。没有分组时可省略 group 与 analysis。类别编码、分层抽样、配对、聚类、非线性和重复测量不可直接套用独立线性模型。
- {"case_id":"demo","csv":"source.csv","value":"y","unit":"mm","numeric":["x","z"],"model":{"predictors":["x","z"],"id":"sample","independent":true,"basis":"每行一个独立试样，按预设协变量 z 调整，检查线性趋势"},"plots":true}
- 命令如下。S=/skills/weekly-skill。推荐 Python 3.12、NumPy、SciPy、Matplotlib，缺依赖时先交可验证的描述和原始图表。运行 python "$S/test_model.py" 可自检。
- python "$S/pipeline.py" plan.json evidence。计划中设 plots 为 true 可将模型与检验图编入 report.md，检测到源冲突时保留 partial 及差异清单。
- diagnostics.csv 保留记录号、拟合、残差、杠杆和 Cook 距离。逐项解释 model.json 的原始、清洗和完整案例分母。unadjusted_associations 是同一完整队列上的边际相关，Pearson 区间用 Fisher 变换，Spearman 的 p 为渐近近似。指定单对相关时只纳入这两个字段。coefficients 是有截距 OLS，分别报告经典及 HC3 标准误与逐项区间。事先确定主口径，HC3 用近似 t，不可挑较小的 p。Pearson 和 HC3 斜率分别在本模型内作 Holm 校正。检查标准化条件数、残差、影响点与删除范围。最大 Cook 距离记录已另行删一重拟合。不要自动删除标记点。
- plots.json 绑定图与实际源表。observations 图只画纳入检验的观测，配对按单位连线。model_check 显示首个预测变量的边际散点与模型残差，不能把边际趋势写成调整后趋势。需要其他图时按题意补画，核对坐标、单位、标签字形和图注。其他模型须单独实现和复核。

## 以问题清单驱动各步骤

先读完整案例、原始附件、表结构及字段字典，按每个子问题列输入表、连接粒度、目标分母、输出文件和验收公式。先交可核对的原始行数和缺失概况，再逐步更新。若有多表，先检查连接键的空值、唯一性和一对多方向，分别导出左右未匹配键数及重复倍数。按任务定义聚合到共同粒度后再连接，检查连接前后总量，避免重复求和。日期先定时区和区间端点，遇到时间预测按时间切分，特征不能读取未来记录。用单独可重跑的脚本实现非标准任务，保留原始 ID，不要强套示例列名或图型。

pipeline.py 自动核对原始记录能否无重叠地分解为纳入和剔除两组，比较 SQL 的分组均值与计数，并在配置 mirror 时核查重复次数。reconciliation.json 任何冲突先定位来源，停止下游推断并保留失败证据；不能靠删异常行消除差异。对关键结论列出独立复算式、对照分母、假设变化后的差值及业务或科学含义。按原合同逐问填写结果和附件相对路径，检查图表标题、单位、有效样本数与最终使用的分析队列一致。


# 从记录到结论

在当前环境执行实际任务。先读完整要求，再按数据选择工具。以下脚本生成可复核证据，最终答案由你依据实际 output_contract 组装。核心使用 Python 3.9+ 标准库含 sqlite3。可选推断及其测试使用 Python 3.12、NumPy 2.3.5 和 SciPy 1.16.3。允许安装时用 `python -m pip install numpy==2.3.5 scipy==1.16.3`，已有兼容版本先用并记录版本。路径以脚本所在目录为准。

## 1. 获取约束并先保存进度

```sh
mkdir -p /app/work /app/output
cd /app/work
S=/skills/weekly-skill
python "$S/audit.py" inspect /input > inventory.txt
cat inventory.txt
cat /input/case.json /input/task.md
```

若 task.md 在别处按实际路径读。inspect 只预览，逐一读完字典、SQL、说明与嵌套材料，检查实际资源和可用模块。将每条要求对应到输入位置、计算定义、输出键/类型、文件名和验收断言。记录输入版本、哈希、字段原名→标准名、单位/换算、合法范围、缺失码、主键与观测单位。先在 /app/output/result.json 保存真实 case_id 和符合约定的部分状态，列出尚未完成项。原文件只读。材料缺失、语义无法确定、执行失败分开记录。不要按数据集名称套用网上的版本、行数或数值。

## 2. 先建立可追踪的分析队列

选择字典支持的指标和分组。把下面示例改写为 /app/work/plan.json，使用实际绝对路径。运行一次产生新目录，重跑改用新目录并只交付最终采用版本。正式文件路径以任务书为准。

```sh
python "$S/pipeline.py" plan.json /app/output/evidence > run.log 2>&1
cat run.log
```

最小调用示例（虚构数据，仅示范接口）。在空目录新建 demo.csv 和 plan.json，按下方命令运行。

```csv
batch,length
A,2
A,4
B,
B,5
```
```json
{"case_id":"example","csv":"demo.csv","group":"batch","value":"length","unit":"mm"}
```
```sh
python "$S/pipeline.py" plan.json evidence
```

示例输出节选为 `{"raw_n":4,"eligible_n":3,"groups":{"A":{"n":2,"mean":3}}}`。B 有一条有效观测，样本标准差为 null。对照 evidence/summary.md 与 clean.csv，查看 events.csv 中记录 3 的缺失与排除。

### 参数与真实口径

- csv 相对 plan 所在目录或绝对路径。首行唯一列名，保留 __record 给程序。encoding 默认 utf-8-sig，sep 默认逗号。value 必须为数值，unit 无量纲时写明。省略 group 即全体。额外 numeric 为列名列表。key 是联合键列名列表，冲突只记录。不要将行号或类别编码当连续变量。
- missing 为去掉首尾空白后精确匹配的字符串数组，默认仅空串。bounds 如 {"length":[0,null]}，单位须与输入相同。超界默认标记，exclude_bounds 为 true 才剔除。dedup 仅在明确授权时设 true，按全部原字段完全一致保留首条。相同测量可能是真实重复，核对实验设计。先按字典区分零、未测与检出限。
- raw.csv 原字节，profile.json 原列缺失及不同值数，clean.csv 第一列从 1 起算数据记录序号，events.csv 逐项列出原值或关联记录与动作。仅分组缺失、指标缺失/非法及显式规则触发排除，其他非法数值转空且留痕。多个原因只计一次排除。audit.json 存版本、样本 SD、线性分位数、组内 1.5 IQR 围栏、保留标记值的主结果及去标记敏感性结果。查看完全消失的组，报告分步人数与分布变化。summary.md 和 distribution.svg 共用统计对象，须端点为极值。检查标签遮挡，按需改绘。
- 有 SQLite 时增加 db 和 queries，例如 `{"db":"lab.db","queries":{"mirror":"SELECT batch,length FROM measures","by_batch":"SELECT batch,COUNT(*) AS rows_n,COUNT(length) AS n,AVG(length) AS mean_y FROM measures GROUP BY batch ORDER BY batch"}}`。替换表列，按要求执行实际只读查询，记录语句、参数、输出列、行数和 query_名称.csv。先检查类型、空串及非数值文本，SQLite AVG 会把部分文本当零。核对连接前后唯一键、未匹配、行膨胀与 NULL 分母。
- mirror 是可选的原始投影复核，别名对齐 CSV，尽量覆盖全部可比字段。按数值列转浮点、其他列去空白，对原始行多重集合双向作差。diff.csv 为各侧多出次数，unmatched 是两侧合计。不同精度先查单位与舍入，再按有依据的容差逐键比对。不能据投影相等推断全表一致。原库聚合和清洗统计分开列示并解释差额。
- 若输入是 JSON、无表头、工作簿、数据库单源或需要分箱/换算，写短脚本先无损导出带表头 CSV，保留原始快照、源行映射、转换前后对照。多指标分别确定有效分母。字段专属缺失、插补、冲突合并、不同异常规则等用自编代码落实并记录优先级。不要让默认规则覆盖题意。脚本只适合能放入内存的小表。

### 跨步骤检查和可选推断

pipeline.py 先执行 audit.py，再从 clean.csv 建立临时内存表，按 recount.sql 独立复算各组 n、均值和极值。recount.csv 只核对清洗后的队列，不能当作对原库的查询。report.md 汇总描述、对账、推断和待确认项。manifest.json 保存阶段退出码、状态和文件哈希。pending_review 表示仍需检查任务口径。退出码 2 表示部分完成，检查 audit.log、infer.log 和错误文件。验证失败时不要引用未核实数字。保留证据目录原样，最终报告另存。

若问题需要连续结局组间比较，在 plan.json 顶层加入下列 analysis 对象，按真实设计改写，先核实每组样本量。前述单例示例只适合描述。

```json
{"analysis":{"design":"paired","id":"subject","method":"mean","order":["before","after"],"basis":"同一受试者前后各测一次，分析后减前的差值","alpha":0.05}}
```

- independent 用于独立单位，id 可选且提供时全局唯一。paired 必须两组，按 id 取交集，每人每组限一次。order 覆盖全部组名，后组减前组。membership.csv 列出实际入组记录，comparison.json 的 used 和 omitted_after_clean 给出分析分母。原分布图基于匹配前队列，另绘匹配后差值或连线图。
- mean 用 Welch 或配对 t，三组以上另算 Welch ANOVA。报告原单位均值差、逐项双侧 t 区间和 Holm 校正。核实独立性，查看各组或配对差的 Shapiro-Wilk、独立组中位数中心 Levene 及图形，不按 p 值自动切换目标量。threshold 仅用于有外部依据的实际差异阈值。
- rank 用 Mann–Whitney U 和含半平局的胜出概率，组内重采样 2000 次，默认 seed 为 4201，多组另报 Kruskal–Wallis。配对用精确符号检验，排除零差，报告正差概率及精确区间。秩检验与胜出概率区间的假设不完全相同。检查 warnings.json 和 contrasts.md。校正范围为单指标全部两两比较，若任务规定跨指标校正需合并原始 p 值另算。聚类、权重或多次随访须另建模型。

## 3. 补齐实际分析

1. 检查每组 n、缺失率、异常与去重前后效应，写明分母、权重、单位、舍入、是否含边界。先计算未舍入值。分母为零、常量相关、单例 SD 等写 null 并解释。对比用同一队列，必要时同时给出原始和清洗两套口径。
2. 按任务回答具体问题，不能停在描述统计。独立性由采样设计判断，配对按 ID 对齐，重复观测按实验单位汇总或建模。检查样本量、偏态、极端值、方差及残差。独立均值差可用 Welch，给出方向、差值和置信区间。多组按假设选 ANOVA、Welch 或秩检验，事后比较注明比较族和 Holm 等校正。秩检验一般不等于中位数检验。相关按线性/单调关系选 Pearson/Spearman，注明完整对数，检查混杂，不作因果外推。预测须隔离训练/测试和重复实体，报告种子、基线、单位和误差。仅在要求或设计支持时推断。
3. 按意图追加分布图、带原始点的散点图或趋势图，图上注明轴名、单位、样本量、误差定义和来源。保存绘图数据和代码，检查实际渲染。若要求可编辑 Office 等，同时生成并打开真实 PDF/PNG 预览。
4. 用脚本读取 audit.json、查询结果与扩展分析文件生成最终报告和 result.json，保留所有原始 output_contract 键、类型、嵌套、case_id 及要求的产物。写明主要发现的方向和大小、来源文件/表列/行号、处理规则、异常、限制、待确认项和变更记录。结构封闭时将额外证据放旁文件。附运行命令、脚本、配置、日志、软件版本与输入定位。用同一数值对象回填报告、图表和 JSON。

## 4. 验收与恢复

运行 `python "$S/verify.py" /app/output/evidence /app/output/result.json`，命令末尾逐个追加实际必需顶层键。它从清洗表重算组人数和均值，核对行号、快照哈希、SVG 语法和指定键。另逐项检查嵌套约定、文件存在性、来源、统计假设、SQL 与报告数字，用独立算法抽算至少一组。不得将 audit.json 直接当正式交付。检查 /app/output 中全部路径可打开。

出错先看 run.log、failure.json 和已有检查点。库缺失或权限失败保留已完成的表分析，不能用内存替代结果冒称查库。编码错误核实来源再指定编码，缺列先核对表头与别名，空表报告零行并停止推断。运行失败时保留原错误与修复记录。预算内先完成必需字段和真实文件，预留最后一轮核验。
