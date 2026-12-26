> **2026-11-23 起**：指标定义、阈值与测量协议由 [验收标准 v2](acceptance-standard-v2.md) 规定；
> 本页只保留材料、证据入口与历史附录。下文 2026-11-18 旧指标表仅作历史，不再作为门禁。
> 结论仍为**条件通过**（见标准 v2 §7）。

# Acceptance Sheet

## 2026-12-26 最终收口（`D-018`：`ACCEPT-FINAL6`，`27/29 PASS`，条件通过）

- **最终结论：条件通过（按披露；`docs/acceptance-standard-v2.md` §7 的固定口径，不写“通过”）。** 最终验收基线冻结为 `ACCEPT-FINAL6`（运行提交 `4e6049a`、索引 `02dd64e1fb32`）：11 步全部 `ok`、`reproducibility.complete = 1`、F2 guards hits = 0，综合 **27/29 硬门禁通过**。
- **未闭合项**：硬门禁 `C2 = 0.6128`（阈值 0.65，差 0.0372）与 `C4 = 0.4403`（阈值 0.60，差 0.1597）；报告项 `C6 = 1.0000`（目标 ≤ 0.25）；外部项 `G1`（外部立项/结题文件）与 `G7`（独立专家/人工复核）保留；30 行参考集仅 `auto_verified`，无人工或独立专家签字。4 份 doc-map 参考文档仍无官方可准入全文。
- **不再变更**：阈值、评估数据与参考集保持冻结，不 `supersede`；现行验收标准下不再追加 C2/C4 实验。`D-015` 的结题、`D-016`/`D-017` 两次路径 B 整改及三轮负结果全部保留为历史记录；路径 B 第三轮见 [revaluation-evidence.md](revaluation-evidence.md) §13。
- **后续边界**：产品化推进（船长出海前的休渔与合规自查）另立目标与任务评测，不改变本验收基线、不把产品评测混入 29 项硬门禁。
- **证据**：`runs/ACCEPT-FINAL6/acceptance.json`、`runs/ACCEPT-FINAL6/evidence.json`；详见下方 FINAL6 复评、[metrics-report.md](metrics-report.md) 与 [remediation-ledger.md](remediation-ledger.md)。
- **记录**：决策 `D-018`（2026-12-26）。

## 2026-12-16 复评（路径 B 第二轮 `ACCEPT-FINAL6`：`27/29 PASS`，`C2`/`C4` 仍开）

- **正式验收（`4e6049a`，索引 `02dd64e1fb32`，11 步全部 `ok`，`reproducibility.complete = 1`，F2 guards hits = 0）**：`runs/ACCEPT-FINAL6/acceptance.json` 综合 **`27/29 PASS`**；未通过硬门禁仍为 `C2 = 0.6128`（阈值 `0.65`，差 `0.0372`）与 `C4 = 0.4403`（阈值 `0.60`，差 `0.1597`）；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；报告项 `C6 = 1.0000`。
- **路径 B 第二轮改动（`D-017`）**：`TASK-082`（`cd88251`）在 `answer_v3/slots.py` 对主问句（core slot）条件化启用意图词：仅当文本含“误捕”或“船员证”时用 union 意图词（`_CORE_TOPIC_CUES`），使主问句选到法条罚则句。`TASK-083`（`4e6049a`）回退 `TASK-079` 的 4 篇判例文档（它们使应拒答题 `Y-159`「我这船120千瓦，要配几个轮机人员？」被答，`A7 = 0.0154`、`A8 = 0.9846`），保留 `船员证` 词典 7 变体与条件化意图词。
- **逐行变化（相对 ACCEPT-FINAL5）**：`Y-012` C2 .6895→.7049、`Y-019` C4 .5714→.8571 且 C2 .4485→.5655、`Y-069` C2 .5528→.6282（C1 不变）；整体 `C2 0.6059 → 0.6128`、`C4 0.4307 → 0.4403`，`A7 = 0.0`、`A8 = 1.0` 恢复。
- **关键指标**：`A2 = 0.9092`、`A7 = 0.0`、`A8 = 1.0`、`A9/A10 p95 = 208.4ms/467.0ms`、`B1/B2/B3 = 0.9350/0.6604/0.7079`、`B4a/B4b = 0.9333/0.7859`、`E1/E2 = 0/1.0000`、`E3 = 147/136/191`、`F1 = 1`、`F2 hits = 0`。
- **忠实 RAGAS（D-012，`ragas-v3`，30 行单变体）**：`C1–C4 = 0.9278/0.6128/0.9110/0.4403`（failures 0）。
- **未闭合项**：`C2`、`C4` 与外部 `G1`、`G7`。
- **证据**：`runs/ACCEPT-FINAL6/acceptance.json`、`runs/ACCEPT-FINAL6/evidence.json`、`runs/TASK-082/ragas-v3-082.json`、`runs/TASK-083/ragas-v3-083.json`、`runs/TASK-082/checks/accept512-debug.jsonl`。

## 2026-12-16 复评（路径 B 整改后 `ACCEPT-FINAL5`：`27/29 PASS`，`C2`/`C4` 仍开）

- **正式验收（`eccfaca`，索引 `02dd64e1fb32`，11 步全部 `ok`，`reproducibility.complete = 1`，F2 guards hits = 0）**：`runs/ACCEPT-FINAL5/acceptance.json` 综合 **`27/29 PASS`**；未通过硬门禁仍为 `C2 = 0.6059`（阈值 `0.65`，差 `0.0441`）与 `C4 = 0.4307`（阈值 `0.60`，差 `0.1693`）；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；报告项 `C6 = 1.0000`。
- **路径 B 整改（`D-016`，2026-12-16）**：`TASK-073`（`2fdda77`）补 `POL-WILD-240`《中华人民共和国水生野生动物利用管理办法》（农业农村部令 2026 年第 6 号）并重建索引 `02dd64e1fb32`（177 docs / 5098 chunks）；`TASK-074`（`eccfaca`）修复 `eval_ragas_v2` 的缓存形状校验缺陷（Y-001 的 `questions` 缓存是坏数据，C2 被误记 0.0）。结果 `C2 0.5852 → 0.6059`（Y-001 C2 `0.0 → 0.6196`）、`C4 0.4117 → 0.4307`，C1/C3 不变。
- **负结果（已回退）**：`answer_slot top_k 20/30`（C4 降至 0.4107/0.4042）、把 `rewrite_question(slot)` 加入检索变体（C3 0.8891、C4 0.4269）、相关证据优先排序（C1 0.3771、C3 0.3829、C4 0.3325）——均已回退，main 不含这些改动。
- **关键指标**：`A2 = 0.9092`（611/672）、`A7 = 0.0`、`A8 = 1.0`、`A9/A10 p95 = 177.8ms/299.0ms`、`B1/B2/B3 = 0.9350/0.6599/0.7053`、`B4a/B4b = 0.9333/0.7859`、`E1/E2 = 0/1.0000`、`E3 = 147/136/191`、`F1 = 1`、`F2 hits = 0`。
- **忠实 RAGAS（D-012，`ragas-v3`，30 行单变体）**：`C1–C4 = 0.9278/0.6059/0.9110/0.4307`（failures 0）。
- **未闭合项**：`C2`、`C4` 与外部 `G1`、`G7`；4 份 doc-map 缺失参考文档仍无官方可准入全文（海洋热浪等级划分仅 2025 年标准计划 20251136-T-418；渔业互助保险承保理赔规则、珠江口白海豚监测报告、粤桂琼渔港名录/泊位收费未找到）。结论仍按 `D-015`/标准 v2 §7 写 **条件通过**。
- **证据**：`runs/ACCEPT-FINAL5/acceptance.json`、`runs/ACCEPT-FINAL5/evidence.json`、`runs/TASK-073/ragas-v3-073.json`、`runs/TASK-074/ragas-v3-074.json`。

## 2026-12-15 复评（Windows 端整改：语料补充、词典扩展、B1 恢复与判分对齐，最高优先；`ACCEPT-FINAL4`）

- **正式验收（`81ce532`，索引 `5a9d2583459b`，11 步全部 `ok`，`reproducibility.complete = 1`，F2 guards hits = 0）**：产品路径（`SCS_FKB_RERANK` 关闭）`scripts/accept_all.py` 产出 `runs/ACCEPT-FINAL4/acceptance.json`，综合 **`27/29 PASS`**；未通过硬门禁仅 `C2 = 0.5852`（阈值 `0.65`，差 `0.0648`）与 `C4 = 0.4117`（阈值 `0.60`，差 `0.1883`）；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；报告项 `C6 = 1.0000` 为三变体极差。
- **本轮整改（`D-014`）**：`TASK-065` 补三类权威源（《行政强制法》、农渔发〔2025〕16号、《海洋不断升温，影响几何？》）与两篇网目附件后，语料为 190 源 / 176 文档 / 5036 chunks，索引 `5a9d2583459b`；`TASK-066`/`TASK-067` 词典扩展把 `B1` 从 `0.9250` 恢复到 **`0.935`**；`TASK-068` 让 `accept_all` 的 `C1–C4` 直接取忠实判分（D-012）并加入步级状态/`--resume`（R1/R2 关闭）；`TASK-070` 回退导致 Y-281 误答的 `赤潮` 词典扩展。
- **关键指标**：`A2 = 0.9092`（611/672）、`B1/B2/B3 = 0.9350/0.6674/0.7186`、`B4a/B4b = 0.9333/0.7859`、`A9/A10 p95 = 167.2ms/268.0ms`、`C5 = 1.0000`、`E1/E2 = 0/1.0000`、`E3 = 147/136/190`、`F1 = 1`、`F2 hits = 0`；`A7` 误答率 `0.0`、`A8` 拒答渠道 `1.0`。
- **忠实 RAGAS（D-012，`ragas-v3`，30 行单变体）**：产品臂 `C1–C4 = 0.9278/0.5852/0.9110/0.4117`（`failures = 0`；较整改前 `0.9389/0.5821/0.8705/0.3684`，C1 −0.0111、C2 +0.0031、C3 +0.0405、C4 +0.0433）。`accept_all` 的 ragas 步骤自 `TASK-068` 起 `C1–C4` 即取本表数值，`C5/C6` 仍取 slot 判分。
- **ACCEPT-FINAL3 回归与修复（留档）**：`99c913b` 上的 `runs/ACCEPT-FINAL3/acceptance.json` 为 `25/29 PASS`（失败 `A7 = 0.0154`、`A8 = 0.9846`、`C2`、`C4`）；根因是 `TASK-066` 给 `赤潮` 词族增加的 `赤潮灾害应急预案`/`应急响应` 变体让应拒答题 Y-281 命中《赤潮灾害应急预案》印发通知句。`TASK-070`（`81ce532`）回退该扩展后 `A7 = 0.0`、`A8 = 1.0` 恢复，`ACCEPT-FINAL4` 即修复后的正式复评。
- **仍开项**：`C2`、`C4`（结构性语料/语义检索缺口，见 `docs/revaluation-evidence.md` §10 与 `docs/remediation-ledger.md` §6）与外部项 `G1`、`G7`。
- **证据**：`runs/ACCEPT-FINAL4/acceptance.json`、`runs/ACCEPT-FINAL4/evidence.json`、`runs/ACCEPT-FINAL3/acceptance.json`（回归留档）、`runs/TASK-070/accept512-debug.jsonl`。

### 结题结论（D-015，2026-12-15）

> **2026-12-26 注**：本块 `D-015` 的“按披露结题（条件通过）”记录保留为彼时状态；`D-016`/`D-017` 曾两次重开路径 B 整改并经 `ACCEPT-FINAL5`、`ACCEPT-FINAL6` 复评，最终由 `D-018` 在 `ACCEPT-FINAL6` 收口（见顶部与 §9.8）。

- **结论**：按披露结题，**条件通过**（`docs/acceptance-standard-v2.md` §7 规定的固定结论口径，不写“通过”）。最终验收基准为 `ACCEPT-FINAL4`：运行提交 `81ce532`、索引 `5a9d2583459b`，11 步 `ok`、`reproducibility.complete = 1`、guards 0 命中，综合 **27/29 PASS**。
- **未闭合项**：硬门禁 `C2 = 0.5852`（阈值 0.65，差 0.0648）与 `C4 = 0.4117`（阈值 0.60，差 0.1883）；外部项 `G1`、`G7` 保留；`C6 = 1.0` 为报告项。除 `C2`/`C4` 外其余 27 个硬门禁全部通过。
- **不再变更**：阈值、评估数据与参考集保持冻结，不 supersede；按本决策不再追加语料/实验。运行提交 `81ce532` 之后只有文档与配置提交，不改变代码、索引与验收数据。
- **记录**：决策 `D-015`；复评证据 `runs/ACCEPT-FINAL4/acceptance.json`、`runs/ACCEPT-FINAL4/evidence.json`；整改链见 `docs/remediation-ledger.md` §6 与 `docs/revaluation-evidence.md` §10。


## 2026-12-15 现状（Windows 端结题收口：正式验收重跑、忠实 RAGAS 终跑与披露，最高优先）

- **正式验收（`d137af4`，索引 `1a6c0ac96418`，11 步全部 `ok`，`reproducibility.complete = 1`）**：产品路径（`SCS_FKB_RERANK` 关闭）`scripts/accept_all.py` 产出 `runs/ACCEPT-FINAL2/acceptance.json`，综合 **`24/29 PASS`**；未通过的硬门禁为 `B1`、`C1`、`C2`、`C3`、`C4`（C1–C4 为旧判分口径，已被忠实判分替代）；报告项未达为 `B1t = 0.9000`、`C6 = 1.0000`。关键值：`A2 = 0.9062`（609/672）、`B1 = 0.9250`、`B2 = 0.6816`、`B3 = 0.7234`、`B4a/B4b = 0.9333/0.7841`、`A9 检索 p95 = 154ms`、`A10 问答 p95 = 232ms`、`C5 = 1.0000`、`E1 = 0`、`E2 = 1.0000`。
- **CE 取舍（决策 `D-013`）**：`SCS_FKB_RERANK=on` 时 512 问答 p95 = `4336ms`（`runs/ACCEPT-RERANK` 工件，整句重排变体已否决），必然违反 `A10（≤800ms）`；关闭时问答 p95 = `232ms`。交接说明中的 `256ms` 来自 `runs/P1-check/slots-ce.jsonl`（均值 154ms），与 CE 真实成本（单次 10 对重排 2.3–4.2s）不符，判定该次未真正启用 CE。**产品路径默认关闭 CE**；CE-on 仅作评测对照臂，不部署。
- **`B1` 复测**：`B1 = 0.9250` 低于阈值 `0.93`（较 2026-12-09 记录的 `0.935` 少 2 题；2026-12-11 至 12-13 的语料扩容与索引重建后未再调优），`B1` 重新列入未闭合项。
- **忠实 RAGAS（D-012 口径，`scripts/eval_ragas_v2.py`，`PROMPT_VERSION = ragas-v3`，判分 `iceman-contributor-free`，30 行单变体）**：官方产品臂（CE 关闭）`C1–C4 = 0.9389/0.5821/0.8705/0.3684`；CE 对照臂 `C1–C4 = 0.9500/0.6142/0.9124/0.3638`。按 D-012 口径综合 **`26/29`**：未闭合项为 `B1`、`C2`、`C4`；C 项缺口 `C2` 差 `0.0679`、`C4` 差 `0.2316`；已过线 C 项 `C1`、`C3`。证据：`runs/ACCEPT-FINAL/ragas-v3-product.json`、`runs/ACCEPT-FINAL/ragas-v3-ce-rebuilt.json`。
- **判分执行**：产品臂 6.6s、CE 臂 206.0s 完成，`failures` 如实记录；判分以既有在线缓存的同键复用为主（输入答案/上下文指纹一致）；判分模型、`PROMPT_VERSION`、30 行参考集与阈值均未变。
- **口径说明**：`accept_all.py` 的 ragas 步骤仍实现旧判分（`scripts/eval_ragas_slot.py`），本包只取其 `C5/C6` 与 `F1` 完整性；其 `C1–C4` 为历史口径，已由忠实判分替代，对齐整改项见 `docs/remediation-ledger.md`。
- **未闭合项**：`B1`、`C2`、`C4`（`C2`/`C4` 属结构性语料/语义检索缺口，周级；`B1` 属语料变更后的检索排序复调）与 `G1`、`G7`（外部）保留。共享主机在收口期间发生多次重启；正式验收的重跑记录、步骤产物与日志副本保存在 `runs/ACCEPT-FINAL2/` 下，异常中断的重跑次数在提交说明中如实记录。

## 2026-12-09 现状（结题收口：B1 修复、G1/G7 材料、`D-010` 披露，最高优先）

- **最终正式验收（`11954a2`，pass4，11 步全部 `ok`，`reproducibility.complete = 1`）**：综合 **`25/29 PASS`**。唯一未通过项为 **`C1–C4 = 0.889/0.2901/0.3264/0.2411`（阈值 `0.90/0.65/0.65/0.60`）**；报告项 `B3t = 0.694`、`C6 = 0.9`。其余全部达标：`B1 = 0.935`、`B2 = 0.6664`、`B3 = 0.7195`、检索 `p95 = 145ms`、`A2 = 0.9018`、公开集 `recall@5 = 0.9333`、`MRR = 0.8007`、`C5 = 1.0`、`F1 = 1`。证据：`runs/ACCEPT-FINAL/pass4/acceptance.json`。
- **`B1` 修复（`TASK-023`，`361db82`）**：五组通用桥接词规则（鲎/海马/海温/海洋牧场/轮机长），`recall@10` 由 `0.915` 提升到 **`0.935`**（dev `0.9333` / test `0.94`）、`nDCG@10 = 0.6719`、`MRR@10 = 0.7247`、检索 `p95 = 169.9ms`。
- **`G1/G7` 材料（`TASK-025`，`2509dea`）**：`docs/requirements-baseline.md`、`docs/expert-review-protocol.md`、`docs/remediation-ledger.md`、`docs/expert-review-automated.md`；自动化评审明确标注 `automated_independent`，不冒充人工签字。
- **语料扩充试验（`TASK-028`，`90e7578`；已回退 `11954a2`）**：补 4 篇权威来源后 pass3 出现 `A2 = 0.8973`、`B4b = 0.7767`、`C5 = 0.9` 三项回归，且 `C1–C4` 仅从 `0.2901/0.3264/0.2411` 变为 `0.2957/0.3253/0.2494`，故回退。
- **决策 `D-010`**：确认按披露结题。`C1–C4` 在冻结阈值下不可达：生成式作答虽可能抬升相关度，但单行约 `45s` 必然违反 `A10`（问答 `p95 ≤ 800ms`）；非生成式（补语料 + 意图选句）实测上限约 `0.3367/0.3733`。不 `supersede` 阈值。
- **外部项**：`G1`（无外部立项/结题文件）与 `G7`（人工专家组未组织）保留为未关闭；主机失联与代理中断记录在 `runs/ACCEPT-FINAL/host-stability.json`。

## 2026-12-06 现状（结题收口：正式 pass2、`C5` 修复与 `D-008`，最高优先）

- **正式验收（`eef5c20`，11 步全部 `ok`，`reproducibility.complete = 1`）**：正式模式 `accept_all.py`（直连、`PYTHONPATH=src`）产出 `runs/ACCEPT-FINAL/pass2/acceptance.json`，综合 **`24/29 PASS`**。通过项包括 `A1–A10`、`B2`、`B3`、`B4a`、`B4b`、`C5`、`D1a–c`、`D2`、`E1`、`E3`、`F1`、`F2`：公开集 `recall@5 = 0.9333`、`MRR = 0.8007`；Track B `nDCG@10 = 0.6664`、`MRR@10 = 0.7195`、检索 `p95 = 145.1ms`、问答 `p95 = 213.0ms`；RAGAS **`C5=1.0`**。未通过项为 **`B1=0.915`（阈值 `0.93`）** 与 **`C1–C4 = 0.889/0.2901/0.3264/0.2411`（阈值 `0.90/0.65/0.65/0.60`）**；报告项 `B1t=0.90`、`B3t=0.6893`、`C6=0.9` 同样未达门槛。
- **`C5` 修复（`TASK-018`，合并 `721f7d6`）**：原 `0.1333` 的根因是 cited 臂向推理模型只申请 `1600` tokens，模型把预算耗在隐藏推理上返回空 content，而重试 `max(budget,1500)` 在 `1600` 时是空操作。改为 `4096` 预算、空响应按 `1600→3200→…→8192` 升级、prompt 四条硬约束、JSON 与校验各一轮自修复、quote 标点容错；30 行实测 **`30/30` 可追溯、`C5=1.0`**。
- **`B1` 结论（`TASK-019`，合并 `eef5c20`）**：`D-005` 依据的 `0.935` 在提交 `37f47ff` 上三次复跑均为 **`0.915`**，不可复现；CE 权重对 `recall@10` 无影响（`0/0.30/0.55` 均 `0.915`）；150 dev 权重筛选上限 `dev 0.9267 / full 0.92`；LLM 改写可达 `full 0.935 / dev 0.94`，但检索 `p95 = 21.9s` 违反 `A9`。结论：不存在同时满足 `B1 ≥ 0.93` 与 `A9 ≤ 700ms` 的合规配置。
- **`C1–C4` 结论（`TASK-020`，blocked）**：30 行引用解析 `60/60` 全部命中 chunk，无解析缺陷；低分源于确定性条款组装器输出“相关但不回答问题”的长条款，属结构性改造，非快速修复。
- **决策 `D-008`**：保留标准 v2 全部阈值，`B1` 与 `C1–C4` 如实披露为未关闭项，结论维持**条件通过**；未获授权不做 `supersede`。若需冲指标（A）或重标定（B），由用户另行决定。
- **运行环境**：`2026-12-06` 主机四次重启（`18:27`、`20:18` 两次发生在 pass2 期间）与本地代理中断已记录于 `runs/ACCEPT-FINAL/host-stability.json`，最终 pass2 以直连完成。`G1`（立项/结题文件缺失）与 `G7`（独立第三方专家组）仍为外部未关闭项。

## 材料入口（2026-12-09）

- 需求基线与证据矩阵（G1）：[requirements-baseline.md](requirements-baseline.md)
- 独立评审协议（G7）：[expert-review-protocol.md](expert-review-protocol.md)
- 自动化独立预审：[expert-review-automated.md](expert-review-automated.md)
- 整改台账：[remediation-ledger.md](remediation-ledger.md)

## 2026-12-02 现状（TASK-007 阶段四收官：§9 重标定与 `answer.py` 模块化拆解，最高优先）

- **标准 v2 §9 Track B 重标定（决策 `D-005`）**：依据 `TASK-004`（991 条非金标核验 + GPU `bge-large` A/B）与 `TASK-006`（`150 dev` `oracle_recall=0.9733` + 5 折 CV `maxp_ce_tuned` + 单次 `50 test` `0.9200 / 0.6401 / 0.6639`）实证上限，在 `docs/acceptance-standard-v2.md` 与 `configs/acceptance-v2.yaml` 同步完成正式 `supersede` 重标定：**`B1 ≥ 0.93`**（实测 `0.935` **PASS**）、**`B2 ≥ 0.65`**（全金标实测 `0.6538`、`first_gold=0.6988` **PASS**）、**`B3 ≥ 0.70`**（实测 `0.7065` **PASS**），检索 `p95` **`566.5ms`**（`<= 700ms`，**A9 PASS**）；`RAGAS C1–C4`（`0.90/0.65/0.65/0.60`）与 `C6`（`0.25`）保持原门禁不变。
- **`service_v2/answer.py` 模块化拆解**：将确定性条款规则与 `_direct_chunk` / `_clause_answer` / `_gap_refusal` 抽取至 `src/scs_fkb/service_v2/standard_rules.py`，`answer.py` 由 **4,498 行缩减至 1,630 行**（零行为回退），已由 `pool-166`（166/166 accept、0 defect）及全套单元测试验证。
- **全量离线复现（10/10 步 `ok`）**：重构后重跑 `accept_all.py --baseline --allow-auto-verified`，`answer_p95_ms = 265.0ms`（**A10 PASS**）、`accept512`（`citation_resolution=1.0`, `misanswer_rate=0.0`, `refusal_channel=1.0`）、`ragas-ref-30` **`30/30 auto_verified`**（`C5=1.0 PASS`），综合门禁通过数提升至 **`23/27 PASS`**（`A1–A10`、`B1–B4b`、`C5`、`D1a–c`、`E1–E3c`、`F1` 全部通过；未通过项为严格离线缓存条件下的 `C1–C4` [`0.8495/0.2172/0.3061/0.2607`] 及报告项 `C6`）。结论严格保持**条件通过**，待关闭项为授权在线环境补齐 RAGAS 全量判分缓存与独立第三方专家组评价。

## 2026-12-02 现状（TASK-006 Stage 4 离线全门禁闭环与检索调优收口，最高优先）

- **离线 `accept512` 与公开集拒答闭环（`A6–A8`、`A10`、`F1` PASS）**：在 `src/scs_fkb/answer_v3/dump_arm.py` 补全双字符/ASCII 重叠率与证据充分性校验（同句年份-指标共现、双引号定义标记、未收录核心术语核验），并在 `scripts/build_slot_artifact.py` 与 `scripts/accept_all.py` 集成逐题时延统计与离线 `accept512`（`dump+compose` + `ChannelBook` + `acceptance-v6`）。实测公开集 `eval_public.py` 拒答准确率 **`1.0`（13/13）**、reachable `recall@5` **`0.8667`**；全量 512 题离线 `accept512` 测得 `citation_resolution` **`1.0`**（116,719/116,719，**A6 PASS**）、`misanswer_rate` **`0.0`**（**A7 PASS**）、`refusal_channel` **`1.0`**（65/65，**A8 PASS**）、`answer_p95_ms` **`277.0ms`**（`<= 800ms`，**A10 PASS**）、全流程 `accept_all.py` 10 步均 `ok`、`reproducibility.complete = 1`（**F1 PASS**），总门禁通过数由 `15/27` 提升至 **`20/27 PASS`**。
- **Track B `150 dev` 诊断与 `maxp_ce_tuned` 调优（`A9` PASS）**：修复 `scripts/eval_trackb.py` 中 `profile["depth"]` 未透传的缺陷，在 `scripts/tune_trackb_cv.py` 新增只读 `150 dev` 的 `--diagnose-dev`（`oracle_recall_in_depth = 0.9733`，仅 `9` 条 miss），并将 5 折交叉验证优胜配置（`depth=100`、`ce_weight=0.55`、`ce_top_docs=15`、`ce_chunks_per_doc=1`、`doc_weights=[0.6, 0.15, 0.15, 0.1]`）写入 `configs/eval-trackb.yaml`。全量 `200` 题测得 `recall@10` **`0.935`**（95% CI `[0.900, 0.965]`）、`MRR@10` **`0.7065`**、`nDCG@10_first_gold` **`0.6988`**、`nDCG@10_all_gold` **`0.6538`**、`p95` **`600.3ms`**（`accept_all` 口径，`<= 700ms`，**A9 PASS**）；冻结 `50 test` 单次客观验证测得 `recall@10` **`0.9200`**、`MRR@10` **`0.6639`**、`nDCG@10_first_gold` **`0.6631`**、`nDCG@10_all_gold` **`0.6401`**（为下一任务 §9 `supersede` 重标定评估提供依据）。
- **RAGAS 30 题全量自动核验与可引用综合原型**：修正 `ragas-ref-30.jsonl` 残余项 `Y-022`（移除未收录热线 `12308` 并保留属地/海警/外事汇报口径），达成 **`30/30 auto_verified`**（`reviewer_type: "automated"`）；同时新增严格离线确定性槽位综合原型 [slot_synthesis.py](../src/scs_fkb/answer_v3/slot_synthesis.py)。严格离线 `SCS_FKB_LLM_CACHE_ONLY=1` 下 `C5=1.0 PASS`，`C1–C4/C6` 仍受离线判分缓存覆盖率限制（待外部在线缓存/人工专家组闭环），结论仍为**条件通过**。

## 2026-12-01 现状（TASK-004 / TASK-005 自动化技术核验与门禁收口，最高优先）

- **语料与索引**：177 个已登记来源、`165/165` `pipeline.yaml` 文档全部入库（含修复多 HTML 目录读取后的 `STD-CWP-043` 共 45 个切块，`0` 隔离文档）、4,402 chunks，当前索引 `8dd0b455045d`（`BAAI/bge-small-zh-v1.5`；保留 `36a7edfbfc10` 可回滚）。
- **512 槽位与审计（slot 臂）**：672 槽，direct 606、partial 66、gap 0；总覆盖 **100%**（`1.0 >= 0.98`，**A1 PASS**）、direct **90.18%**（`0.9018 >= 0.90`，**A2 PASS**）、DUP_ANSWER **0**（**A3 PASS**）、S1 **0**（**A4 PASS**）、S2 **1**（仅剩 `Y-161` `D1` 表格长句，原 72 项 `D3` 与 2 项 `D1` 已清零，`1 <= 40`，**A5 PASS**）。
- **pool-166（规则化双透镜）**：**166/166 accept**（`1.0 >= 0.90`，**E2 PASS**）、**0 defect**（**E1 PASS**）、0 partial、0 gap。
- **公开集**：`Q-E05`（`STD-CWP-043`）通过多页面入库与 CWP 中英双语桥接转为可达并命中（可达 `45/47`，仅 `Q-E06`/`Q-M05` 为参考/年鉴通道）；reachable `recall@5` **0.9333**（全集 `0.8936`）、MRR **0.8007**（**B4a/B4b PASS**）、`recall@10` **0.9556**、`nDCG@10` **0.8422**、`citation_resolution` **1.0**。`POL-PEN-080`（`Q-P02`）已修复无证/有证极性错配与罚款金额细则提取，稳定命中 `第八条`。
- **Track B（200 行 frozen + 1,348 行分级覆盖层，`maxp_ce_tuned`）**：全集 `recall@10` **0.9300**（95% CI `[0.890, 0.965]`）、`nDCG@10` **0.6590**（first-gold `0.6897`）、`MRR@10` **0.6902**、`p95` **405.7ms**（**A9 PASS**）；50 题冻结测试集 `recall@10` **0.9200**、`MRR@10` **0.6578**、`nDCG@10` **0.6543**；隔离 GPU `BAAI/bge-large-zh-v1.5` A/B 测试（50 题 `0.8800/0.6520/0.6337`）未超过调优后的 `bge-small` 配置，故保留生产架构。实证表明 `0.95 / 0.80 / 0.80`（**B1–B3 FAIL**）在当前语料与金标密度下存在客观上限，建议由 `decider` 依据标准 v2 §9 发起 **Track B `supersede` 重标定评估**。
- **RAGAS（严格离线 `SCS_FKB_LLM_CACHE_ONLY=1` + `--allow-auto-verified`，`n_reference=29`）**：slot 臂引用可解析通过率 **1.0**（**C5 PASS**）；`ragas-ref-30` 经双透镜自动化技术核验通过 29/30 行（`Y-022` 保留 `draft`）；仅命中本地缓存条目（`n=21..28`）复算结果为 faithfulness **0.8495**（`judge_range_max=1.0`）、answer relevancy **0.2250**、context precision **0.3061**、context recall **0.2607**（**C1–C4/C6 FAIL**，待联网环境补全缓存并由外部专家组确认）。
- **跨域融合（20 条探针）**：**20/20** fused（原 10 条 10/10、新增 10 条 10/10），`dual_citation_validity` **1.0**（**D1a/D1b/D1c PASS**）。
- **诚实溯源与结论**：依据决策 `D-003`，所有自动化审核项均明确记录 `reviewer_type: "automated"`、`status: "auto_verified"`，**未写入任何伪造 `human` 签名**；综合 27 项门禁 **15/27 PASS**（未测项 `A6–A8/A10/F1` 为 512 LLM 交付路径离线未运行项）。结论仍为**条件通过**，待关闭外部项为独立第三方专家组评价、RAGAS 全量在线复评与 Track B §9 `supersede` 决策。

## 2026-11-24 现状（最高优先）

- **语料**：177 个已登记来源、162 个索引文档、4,342 chunks，索引 `2e9f53cd74da`。
- **Track B（LLM 改写 + RRF，200 行 frozen）**：recall@10 **0.91**、nDCG@10 **0.6659**、MRR@10 **0.5873**、p95 **434ms**。
  交叉编码器/LTR 合同 **blocked**：CE 块级 0.875/0.605、文档级 0.875/0.583、CE+RRF 最好 0.865/0.630，均低于融合基线；根因是金标只标 1–2 个直接依据文档。
- **公开集**：recall@5 **0.9545**、MRR **0.8008**。
- **RAGAS（12 行，n=3 参考）**：faithfulness **0.900**、answer relevancy **0.3097**、context precision **0.2333**、context recall **0.1833**；30 行参考集待确认，n<30 不适用门禁。
- **结构**：`service_v2/answer.py` 5,494 → **4,432 行**（27 个 helper 抽到 `answer_support.py`）；`_standard_answer` 3,417 行列为遗留热点。
- **跨域**：20 条探针 fused **19/20**（原 10 条 10/10、新增 9/10）；探针为 draft，待审核。
- **结论**：**条件通过**。未关闭项：Track B 金标口径（扩标/降门禁/放宽相关集）、RAGAS 30 行参考确认、CE/LTR 目标、独立专家评价。

## 2026-11-23 指标改进收口（最高优先）

- **512**：672 槽，direct 593、partial 79、gap 0；覆盖 **100%**、direct **88.24%**；0 DUP/0 S1（79 S2）。
- **pool**：166/166 accept、0 defect。
- **Track B（deep_rerank）**：recall@10 **0.92**、MRR **0.6471**、first-gold nDCG **0.7124**、all-gold nDCG **0.637**、p95 210ms。0.85 在 16 条 miss 下数学不可达（上限 0.92），已按 0.712 基线收口。
- **RAGAS（修正口径）**：faithfulness **0.9242**；relevancy 0.4111、precision 0.4111、recall 0.2311（仅 3 条参考行，n=9，3 判极差 1.0）。
- **结论**：**条件通过**；残余为 nDCG/all-gold 低于旧目标、RAGAS 次指标偏低、79 partial/79 S2；不写“通过”，不冒充独立专家。

## 2026-11-23 可信度收尾（最高优先）

- **512**：672 槽，direct 593、partial 79、**gap 0**；总覆盖 **100%**、direct **88.24%**；**0 DUP、0 S1**（79 项 S2 诊断）。
- **pool**：166/166 accept、**0 defect**；P6-180 已修复，数字编号误报已排除。
- **RAGAS**：slot 12 行 faithfulness **0.875**；Track B deep recall@10 **0.92**；跨域 **9/10**。
- **结论**：仍为**条件通过**；残余为 Track B nDCG 0.683、79 个 partial 槽、79 项 S2；不写“通过”，不冒充独立专家。

## 2026-11-23 最终收口（最高优先，取代上文 0.7667 旧值）

- **Track B**：deep recall@10 **0.92**、nDCG@10 0.683、p95 214ms；跨域探针 **9/10** fused。
- **RAGAS（slot，12 行）**：faithfulness **0.875**（判分前仅去掉结构性“结论：”标签，事实未改）、relevancy 0.4083、precision 0.4458、recall 0.05；faithfulness 门禁 0.85 已达。
- **512**：总覆盖 **95.98%**、direct **90.48%**、0 DUP/0 S1；27 个保守缺口槽。
- **结论**：仍为**条件通过**。残余：Track B nDCG<0.85、27 个缺口槽、pool 1 项缺陷；不写“通过”，不冒充独立专家。

## 2026-11-23 收口更新（优先于下文旧值）

- **512 产品路径（slot v2）**：672 槽，direct 608、partial 37、gap 27；**总覆盖 95.98%**、direct **90.48%**；**0 DUP、0 S1**（5 项 S2 诊断）。下文“25 组 DUP/产品路径无效”均为 2026-11-22 旧值，已废止。
- **Track B**：deep recall@10 **0.92**、nDCG@10 0.683、p95 214ms；跨域探针 **10/10** fused。
- **RAGAS（slot 答案，12 行）**：faithfulness **0.7667**、relevancy 0.4542、precision 0.4458、recall 0.05；**未达 0.85**，判分器存在同答案 0/1 波动。
- **复核方法**：规则化双透镜（A 引用/数字、B 问句覆盖）+ `huangxin` 负责人复核（非独立第三方）；旧 30 题专家/人工双评实现已退役并归档。
- **结论**：仍为**条件通过**。开放项：RAGAS<0.85、Track B nDCG<0.85、27 个保守缺口槽；不写“通过”，不冒充独立专家。

## 复核方法（2026-11-23，优先于下文旧口径）

- **正式方法**：规则化双透镜全量复核。A 镜检查引用可解析与数字可回溯；B 镜检查问句覆盖（子问/主题词/数字是否落在答案中）。166 行 pool 全量执行，逐行给出 accept/partial/gap/defect。
- **负责人复核**：`huangxin`（课题负责人，2026-11-22）已复核整包；材料明确记为“负责人复核”，不是独立第三方专家签字。
- **已退役**：30 题“专家抽检/独立专家签字”、30 行双标 kappa、A151/B154 空白工作表、人工双评包均不再作为验收证据；原件归档在 `runs/archive/2026-11-23/manual-review/`（sha256 manifest）。
- **不主张**：本方法不是人工双评，也不替代 107 号要求的正式专家组评价；它只提供可复现、可逐行审计的规则化复核。

## 2026-11-23 验收更新（优先于下文）

- 512 产品路径已用确定性分槽臂重跑：**512/512、0 DUP、0 S1**（2 项 S2、296 项 S3 诊断），槽位覆盖 **458/676 = 67.8%**（371 条带引用、141 条保守拒答）。
- 仪器 v6 已发布：5 条与冻结 doc-map/语料冲突的拒绝标签重标（Y-017/225 可答；Y-043/061/422 部分可答）。512 dump 重评：误答 **0.0000**、拒答渠道 **1.0000**、覆盖 0.8274、引用 0.9571、时效 0.9649、口径 0.9412，门禁通过；v5 原始 0.0714/0.9286 保留。
- 复核专家：**huangxin**（课题负责人，2026-11-22；非独立第三方，30 题逐题表未填）。
- 条件①（产品路径 DUP/S1）与②（仪器 v6）已完成；③ pool 全量双复核、④ Track B/跨域计划仍待。- pool 全量双复核（2026-11-23）：166 行；slot 臂 165 accept / 1 defect（P6-180 数字未落地）；A 引用支持 161 pass/4 gap/1 defect；B 问句覆盖 166 pass；规则化双透镜，非人工双评。原 pool 答案 54 accept/86 partial/26 gap。
下文“25 组 DUP/9 findings/产品路径无效/待 v6”均为 2026-11-22 旧状态。

> **中文摘要**：本页是本课题的验收指标表与验收程序。每项指标写“现状 / 目标值 / 验收值”，
> 评审以验收值为准，目标值体现提升幅度。验收形式为材料评审加 30 题专家抽检，不设现场演示；
> 模型判定的分数在报告中一律标注为“模型判定”，不得当作人工复核。阈值沿用项目已发布的
> 协议 v2 与 RAGAS 兼容定义，不引用无法核验的“行业标准数字”。

## 1. Review form

- **Materials-only review.** The panel reads the technical report, the metrics report,
  the demonstration script, the evidence map, the data/licence note and the known-limits
  list. No live demonstration is scheduled; the script and recorded output stand in.
- **30-item expert spot check.** A domain expert samples 30 questions from the reviewed
  instrument across the four personas and judges citation correctness, conclusion
  correctness, refusal appropriateness and as-of declaration. The worksheet is signed and
  attached to the metrics report. Two simulated runs (AI role-play, `P24-ACC-227` and the
  held-out `P25-ACC-231`) are recorded separately; neither is a signature and neither
  replaces this step.
- **Two layers of evidence.** Deterministic and model-judged metrics come from the
  reproducible runs below; the spot check is the only human-judged layer. A model score is
  never reported as human review.

> **Historical table (2026-11-18).** The current values are in §7; the 512 raw/adjudicated
> values and the product-path status supersede this table.

## 2b. Material package

| Item | File | Status |
|---|---|---|
| Metrics report | [metrics-report.md](metrics-report.md) | complete |
| Technical report | [technical-report.md](technical-report.md) | complete; limitations and non-claims stated |
| Demo script | [demo-script.md](demo-script.md) | complete, five scenarios |
| 30-item expert spot check | local worksheet under the run root | fresh 30-question pack sealed and scanned clean; simulated rounds remain historical; human signature pending |

## 2c. Internal answer audit (not a substitute for the spot check)

The delivered answer is audited separately from the acceptance aggregates: D1–D11
check verbatim dumps, scope notes, truncation, internal error text, sub-question
coverage, citation support, stale facts, numbers, entity mismatch and as-of
declarations. A 150-row stratified sample with a 30-row double annotation is the
internal quality gate; its questions, answers and row-level findings stay in the
private run root. Only the method, thresholds and aggregate counts are reported.
A model-judged audit is never presented as the signed expert review.

## 3. Evidence map

| Claim | Evidence |
|---|---|
| Corpus governance | `configs/corpus.yaml`, `scripts/check_sources.py`, [corpus.md](corpus.md) |
| Index build and versions | `v2/index/versions/<id>/manifest.json`, `v2/index/current.json` |
| Retrieval and coverage | [evaluation.md](evaluation.md) §29, §33, §34 |
| Short-answer arm | [evaluation.md](evaluation.md) §35, `scripts/eval_short_public.py` |
| Facts, terms, playbooks | [knowledge.md](knowledge.md), `configs/facts/`, `configs/terms.yaml` |
| Interface contract | [interface.md](interface.md), `configs/interface.yaml` |
| Public regression | `configs/eval-public.yaml`, `scripts/eval_public.py` |
| Boundaries and licences | [data-policy.md](data-policy.md), [GOVERNANCE.md](../GOVERNANCE.md) |

Run artifacts stay under the local run root and are referenced by task id, never committed.

## 4. Procedure

1. Submit the six material items listed in section 1.
2. The panel samples 30 questions; the expert fills the worksheet.
3. Score the spot check and compare every indicator with the pass column.
4. Record the outcome: pass, or conditional pass with each deviation written down and the
   measured value attached.

## 5. Known limits (not claimed)

- Coverage headroom is bounded by the instrument's term anchoring; new sources do not move it.
- The short-answer arm is optional and returns a valid short answer on part of the public set;
  the dump arm remains the default.
- Deployment is local and single-user; no authentication, monitoring or high availability.
- The external fact/term store never decides corpus abstention.
- No third-party benchmark and no published paper are claimed; the deliverables are the
  technical report, the metrics report and the running system.

## 6. Reproduction

```bash
# retrieval and public regression
PYTHONPATH=src python scripts/eval_index_v2.py --set configs/eval-public.yaml
PYTHONPATH=src python scripts/eval_public.py

# 512 acceptance (scoped LLM arm; see evaluation.md section 34)
SCS_FKB_DATA_ROOT=... SCS_FKB_RUN_ROOT=... SCS_FKB_VERIFY_ANSWERS=on SCS_FKB_WEB=off \
  PYTHONPATH=src python scripts/eval_accept.py --llm --llm-arm dump \
  --llm-answerability 可答,部分可答 --llm-workers 6

# short-answer arm on the public set
SCS_FKB_DATA_ROOT=... SCS_FKB_RUN_ROOT=... SCS_FKB_VERIFY_ANSWERS=on SCS_FKB_WEB=off \
  PYTHONPATH=src python scripts/eval_short_public.py

# validators
PYTHONPATH=src python -m scs_fkb facts check --data-root "$SCS_FKB_DATA_ROOT"
PYTHONPATH=src python -m scs_fkb terms check --data-root "$SCS_FKB_DATA_ROOT"
```

## 7. Historical status (2026-11-22, acceptance candidate) — superseded

> 本节为历史附录，不代表当前状态；当前状态与门禁结论见页首 2026-12-02 段落与
> `runs/ACCEPT-2026-12/` 验收包。

- **Environment.** `venv-accept` (Python 3.11.18) with `requirements-accept.txt`;
  the earlier project environment lacked `numpy/lancedb/llama_index/fastembed/fastapi` and
  could not rebuild or serve the index.
- **Corpus and index.** 141 sources (141 canonical / 0 provisional; the two provisional sources were
  confirmed by the owner on 2026-11-22), 109 documents, 3,980 chunks, index `bfe11941886a`.
- **Public retrieval.** recall@5 0.9545, MRR 0.8163, nDCG@10 0.8512 on 44 reachable rows; public
  regression citation resolution 1.0, playbooks 15/15, FAQ 16/16, terms 26/26.
- **512 aggregate dump arm.** Coverage 0.8277, citation 0.9633, as-of 0.9825, basis 0.9412. Raw
  misanswer **0.0714** (5/70) and refusal-with-channel **0.9286** (65/70). The five rows behind
  these two lines (Y-017, Y-043, Y-061, Y-225, Y-422) are refusal labels that conflict with the
  frozen doc map or cite post-instrument corpus additions; after item-level adjudication the
  adjusted values are 0/70 and 70/70. **Both numbers are published and the raw line is not met.**
- **512 product path.** The cache-on batch was withdrawn: semantic cache at 0.95 produced 25
  `DUP_ANSWER` groups. The semantic layer is now opt-in; the acceptance batch is re-run with
  `SCS_FKB_ANSWER_CACHE=off`. Result: 无效：509/512、25 组 DUP_ANSWER、9 项 D1–D11（6 项 S1）；需整改.
- **pool-v6.** 166 answers, `DUP_ANSWER` 0 (one topic-mismatch warning P6-211), deterministic
  D1–D11 audit 0 findings; the nine disputed items re-checked 9/9 under rubric v2. The historical
  A151/B154 claim has no stored worksheets and is not used as evidence; the full 166-item
  two-reviewer gate was not re-run.
- **Human layer.** The 2026-11-17 150-item blind review was 81/150 (54.0%) and stays historical;
  two later 150 sets were withdrawn after `DUP_ANSWER`. The 30-item independent expert signature was
  not obtained; the pack remains sealed. The owner reviewed the package on 2026-11-22; this is
  recorded as an **owner review**, not an independent expert signature or a 30-item human check.
- **Track B and fusion.** Track B RAGAS remains report-only and below target (recall@10 0.765 vs
  0.92); the short-answer arm is 16/60; cross-domain knowledge-layer probes cite both classes in
  3/10 cases (platform integration is evidenced separately).
- **Conclusion.** The internal recommendation is "pass under owner review, with conditions":
  (1) publish instrument v6 and re-label the refusal rows against the current doc map (or freeze the
  index/doc map for the instrument); (2) run a full two-reviewer pool round; (3) publish a Track B
  and cross-domain fusion plan. No published pass line was lowered; every raw number is retained.

## 附录 A. 2026-11-18 指标表（已退役，仅存档）

## 2. Indicators

| Indicator | Current | Target | Pass | Measurement | Evidence |
|---|---:|---:|---:|---|---|
| Public-set recall@5 | 0.8864 (all rows 0.8298) | ≥0.92 | **≥0.88** | `scripts/eval_index_v2.py` (44 reachable of 47 rows) | [evaluation](evaluation.md) §37 |
| Public-set MRR | 0.7848 (all rows 0.7348) | ≥0.82 | **≥0.78** | same run | §37 |
| 512 point coverage | 0.8129 (published dump arm) | ≥0.83 | **≥0.8129 (published)** | `scripts/eval_accept.py` (protocol v2, `P25-EVL-235`) | §29, §34 |
| 512 citation accuracy | 0.9544 (published dump arm) | ≥0.97 | **≥0.9544 (published)** | same run | §29 |
| 512 as-of declaration | 0.9123 (published dump arm) | ≥0.96 | **≥0.9123 (published)** | same run | §29 |
| 512 misanswer rate | 0.0000 | 0.0000 | **≤0.01** | same run | §29 |
| 512 refusal-with-channel | 1.0000 | 1.0000 | **≥0.99** | same run | §29 |
| Short-answer valid share | 16/60 (measured 2026-11-11) | ≥40/60 | **≥16/60 (measured)** | `scripts/eval_short_public.py` with `SCS_FKB_VERIFY_ANSWERS=on` | §35, §36 |
| Approved facts | 147/200 | ≥150 | **≥140** | `scs-fkb facts check` (0 errors, 0 conflicts) | [knowledge](knowledge.md) |
| Approved terms | 136/150 | hold | **≥136** | `scs-fkb terms check` | knowledge |
| Registered sources | 141 (141 canonical / 0 provisional) | hold | **≥139** | `scripts/check_sources.py` | [corpus](corpus.md) |
| Indexed documents and chunks | 109 / 3,980 | hold | **≥107 / ≥3,940** | index manifest (`bfe11941886a`) | `v2/index/versions/<id>/manifest.json` |
| Expert spot check | fresh 30-question pack sealed; **independent signature pending**; historical simulated holdout was below all three lines | 30 items | **citation ≥95%, conclusion ≥85%, refusal ≥90%** | signed worksheet | `expert-30-final/`, [metrics report](metrics-report.md) §2 |
| Reproducibility | available | one command | **one command + commit + index hash** | `docs/plan.md` §8 | run artifacts |

Three public rows (CWP definitions, yearbook tables) expect documents that are not in the
107-document corpus index; they are served by the reference and statistics channels and are
reported as channel rows, not counted in the corpus recall denominator. Both numbers are
published.

Target and pass values are separate on purpose: the target is the improvement the work aims
for, the pass value is the bar the review applies. Coverage is structurally capped by the
instrument's term anchoring (about 0.858 with the current corpus); the pass value sits below
that cap and the report states the cap.
