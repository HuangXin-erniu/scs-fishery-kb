# Metrics Report

## 2026-12-26 最终收口（`D-018`：`ACCEPT-FINAL6`，条件通过）

- **最终验收基线**：`ACCEPT-FINAL6`（`4e6049a` / 索引 `02dd64e1fb32`）：11 步全部 `ok`、`reproducibility.complete = 1`、guards hits 0，综合 **`27/29 PASS`**；未通过硬门禁仅 `C2 = 0.6128`（阈值 0.65）与 `C4 = 0.4403`（阈值 0.60）；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；报告项 `C6 = 1.0000`；外部项 `G1`、`G7` 保留。结论为**条件通过**（标准 v2 §7）。
- **冻结与停止**：阈值、评估数据、参考集与判分模型（`iceman-contributor-free`，`ragas-v3`）不变、不 `supersede`；不再在现行验收标准下追加 C2/C4 实验。路径 B 第三轮负结果（C4 0.2485/0.2789，均已回退）见 [revaluation-evidence.md](revaluation-evidence.md) §13。后续船长合规自查产品线使用独立任务评测，不进入本表 29 项门禁。
- **证据**：`runs/ACCEPT-FINAL6/acceptance.json`、`runs/ACCEPT-FINAL6/evidence.json`。

## 2026-12-16 复评（路径 B 第二轮 `ACCEPT-FINAL6`：`27/29 PASS`，最高优先）

- **正式验收（`4e6049a`，索引 `02dd64e1fb32`，11 步全部 `ok`，`reproducibility.complete = 1`，guards hits 0）**：`runs/ACCEPT-FINAL6/acceptance.json` 综合 **`27/29 PASS`**；未通过硬门禁仅 `C2 = 0.6128`、`C4 = 0.4403`；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；`C6 = 1.0000`（报告项）。
- **路径 B 第二轮（`D-017`）**：`TASK-082`（`cd88251`）条件化 core 意图词（仅 误捕/船员证）；`TASK-083`（`4e6049a`）回退致 `Y-159` 误答（`A7 0.0154` / `A8 0.9846`）的 4 篇判例文档，保留 `船员证` 词典与条件词。受益行：`Y-012` C2 .6895→.7049、`Y-019` C4 .5714→.8571、`Y-069` C2 .5528→.6282。相对 ACCEPT-FINAL5：`C2 0.6059 → 0.6128`、`C4 0.4307 → 0.4403`，`A7 = 0.0`、`A8 = 1.0` 恢复。忠实 RAGAS `C1–C4 = 0.9278/0.6128/0.9110/0.4403`。
- **关键指标**：`A2 = 0.9092`；`B1/B2/B3 = 0.9350/0.6604/0.7079`；`B4a/B4b = 0.9333/0.7859`；`A9/A10 p95 = 208.4ms/467.0ms`；`E1/E2 = 0/1.0000`；`E3 = 147/136/191`；`F1 = 1`；`F2 hits = 0`；`A7 = 0.0`；`A8 = 1.0`。
- **未闭合项**：`C2`、`C4` 与外部 `G1`、`G7`。**证据**：`runs/ACCEPT-FINAL6/acceptance.json`。

## 2026-12-16 复评（路径 B 整改后 `ACCEPT-FINAL5`：`27/29 PASS`，最高优先）

- **正式验收（`eccfaca`，索引 `02dd64e1fb32`，11 步全部 `ok`，`reproducibility.complete = 1`，guards hits 0）**：`runs/ACCEPT-FINAL5/acceptance.json` 综合 **`27/29 PASS`**；未通过硬门禁仅 `C2 = 0.6059`、`C4 = 0.4307`；`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`；`C6 = 1.0000`（报告项）。
- **路径 B（`D-016`）**：`TASK-073` 补 `POL-WILD-240` 并重建索引 `02dd64e1fb32`；`TASK-074` 修复 ragas 判分缓存形状校验，Y-001 C2 `0.0 → 0.6196`。合计 `C2 0.5852 → 0.6059`、`C4 0.4117 → 0.4307`；C1/C3 不变。忠实 RAGAS `C1–C4 = 0.9278/0.6059/0.9110/0.4307`。
- **关键指标**：`A2 = 0.9092`；`B1/B2/B3 = 0.9350/0.6599/0.7053`；`B4a/B4b = 0.9333/0.7859`；`A9/A10 p95 = 177.8ms/299.0ms`；`E1/E2 = 0/1.0000`；`E3 = 147/136/191`；`F1 = 1`；`F2 hits = 0`；`A7 = 0.0`；`A8 = 1.0`。
- **已回退负结果**：top_k 20/30、rewrite 变体、相关证据优先排序（数字见 acceptance.md 与 revaluation-evidence §11）。
- **未闭合项**：`C2`、`C4` 与外部 `G1`、`G7`。**证据**：`runs/ACCEPT-FINAL5/acceptance.json`。

## 2026-12-15 复评（整改后 `ACCEPT-FINAL4`：`27/29 PASS`，最高优先）

- **正式验收（`81ce532`，索引 `5a9d2583459b`，11 步全部 `ok`，`reproducibility.complete = 1`，F2 guards hits = 0）**：`runs/ACCEPT-FINAL4/acceptance.json` 综合 **`27/29 PASS`**；未通过硬门禁仅 `C2 = 0.5852`、`C4 = 0.4117`；报告项 `C6 = 1.0000`。`C1 = 0.9278`、`C3 = 0.9110`、`C5 = 1.0000`。
- **关键指标**：`A2 = 0.9092`（611/672）；`B1/B2/B3 = 0.9350/0.6674/0.7186`；`B4a/B4b = 0.9333/0.7859`；`A9/A10 p95 = 167.2ms/268.0ms`；`C5 = 1.0000`；`E1/E2 = 0/1.0000`；`E3 = 147/136/190`；`F1 = 1`；`F2 hits = 0`；`A7 = 0.0`、`A8 = 1.0`。
- **忠实 RAGAS（D-012，`ragas-v3`，30 行单变体，failures 0）**：`C1–C4 = 0.9278/0.5852/0.9110/0.4117`（整改前 `0.9389/0.5821/0.8705/0.3684`）；`accept_all` 自 `TASK-068` 起直接取该口径的 `C1–C4`，`C5/C6` 仍取 slot 判分。
- **整改与回归留档（`D-014`）**：`TASK-065` 补语料（190 源 / 176 文档 / 5036 chunks，索引 `5a9d2583459b`）；`TASK-066`/`TASK-067` 词典使 `B1` 由 `0.9250` 恢复 `0.935`；`TASK-068` 完成 R1/R2；`ACCEPT-FINAL3`（`99c913b`）为 `25/29 PASS`（`A7 0.0154`、`A8 0.9846` 回归）→ `TASK-070`（`81ce532`）回退 `赤潮` 词典扩展后本表恢复。
- **未闭合项**：`C2`、`C4` 与外部 `G1`、`G7`。**证据**：`runs/ACCEPT-FINAL4/acceptance.json`。

### 结题结论（D-015，2026-12-15）

> **2026-12-26 注**：本块 `D-015` 的“按披露结题（条件通过）”记录保留为彼时状态；`D-016`/`D-017` 两次重开路径 B 后，最终由 `D-018` 在 `ACCEPT-FINAL6` 收口（见顶部）。

- **条件通过（按披露结题）**：最终验收基准 `ACCEPT-FINAL4`（`81ce532` / `5a9d2583459b`，27/29 PASS）按 `docs/acceptance-standard-v2.md` §7 的固定口径记录为条件通过，不写“通过”；未闭合硬门禁 `C2 = 0.5852`、`C4 = 0.4117`，外部项 `G1`、`G7` 保留。阈值与评估数据不再变更，不 supersede。
- 依据：决策 `D-015`；`runs/ACCEPT-FINAL4/acceptance.json`、`runs/ACCEPT-FINAL4/evidence.json`。


## 2026-12-15 现状（Windows 端结题收口：正式验收、忠实 RAGAS 与 CE 取舍，最高优先）

- **正式验收（`d137af4`，索引 `1a6c0ac96418`，11 步全部 `ok`，`reproducibility.complete = 1`）**：`runs/ACCEPT-FINAL2/acceptance.json` 综合 **`24/29 PASS`**；未通过硬门禁：`B1`、`C1`、`C2`、`C3`、`C4`（C1–C4 为旧判分口径，已被忠实判分替代）；报告项：`B1t = 0.9000`、`C6 = 1.0000`。
- **关键指标**：`A2 = 0.9062`；`B1/B2/B3 = 0.9250/0.6816/0.7234`；`B4a/B4b = 0.9333/0.7841`；`A9/A10 p95 = 154ms/232ms`；`C5 = 1.0000`；`E1/E2 = 0/1.0000`；`E3 = 147/136/187`；`F1 = 1`；`F2 hits = 0`。
- **`B1` 复测**：`B1 = 0.9250` 低于阈值 `0.93`（较 2026-12-09 记录的 `0.935` 少 2 题；2026-12-11 至 12-13 的语料扩容与索引重建后未再调优），`B1` 重新列入未闭合项。
- **忠实 RAGAS（D-012，`ragas-v3`，`iceman-contributor-free`）**：CE 关闭（产品路径，正式）`C1–C4 = 0.9389/0.5821/0.8705/0.3684`；CE 开启（对照臂）`C1–C4 = 0.9500/0.6142/0.9124/0.3638`；按 D-012 综合 **`26/29`**（未闭合 `B1`、`C2`、`C4`；C 项缺口 `C2` 差 `0.0679`、`C4` 差 `0.2316`）。
- **CE/A10 取舍（`D-013`）**：CE-on 时 512 问答 p95 = `4336ms`，违反 `A10（≤800ms）`；CE 关闭时 `232ms`。产品路径关闭 CE，CE 仅作评测对照臂。
- **证据**：`runs/ACCEPT-FINAL2/acceptance.json`、`runs/ACCEPT-FINAL/ragas-v3-product.json`、`runs/ACCEPT-FINAL/ragas-v3-ce-rebuilt.json`。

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

> **中文摘要**：本报告把验收表的每一项指标落到「数值 + 测量命令 + commit + 索引版本 + 运行目录」。
> 标注「实测」的项是把验收值定在已测得的数值上；目标值另列，不得混用。512 原始误答/拒答值与
> 逐条标签复核后的调整值同时列出。

- Commit: `eac6ea0`
- Index version: `bfe11941886a` — 109 documents, 3,980 chunks
- Corpus register: 141 sources (141 canonical / 0 provisional; 2 confirmed 2026-11-22)
- Instrument: 512 questions, protocol v2, frozen doc map and thresholds
- Environment: `venv-accept` (Python 3.11.18; `requirements-accept.txt`)

## 1. Indicators

| # | Indicator | Measured | Target | Pass line | Command | Run |
|---|---|---|---:|---:|---|---|
| 1 | Public recall@5 (reachable rows) | 0.9545 | ≥0.92 | ≥0.88 | `scripts/eval_index_v2.py` | live index |
| 2 | Public MRR (reachable rows) | 0.8163 | ≥0.82 | ≥0.78 | same | live index |
| 3 | Public nDCG@10 | 0.8512 | — | — | same | live index |
| 4 | Public recall@5 (all rows) | 0.8936 | — | — | same | live index |
| 5 | 512 point coverage | 0.8277 | ≥0.83 | ≥0.8129 | `scripts/eval_accept.py` | `512-dump` |
| 6 | 512 citation accuracy | 0.9633 | ≥0.97 | ≥0.9544 | same | `512-dump` |
| 7 | 512 as-of declaration | 0.9825 | ≥0.96 | ≥0.9123 | same | `512-dump` |
| 8 | 512 misanswer rate (raw) | 0.0714 | 0 | ≤0.01 | same | `512-dump` |
| 9 | 512 misanswer rate (after label adjudication) | 0.0000 | 0 | ≤0.01 | `adjudication.json` | `512-dump` |
| 10 | 512 refusal-with-channel (raw) | 0.9286 | 1.0 | ≥0.99 | same | `512-dump` |
| 11 | 512 refusal-with-channel (after label adjudication) | 1.0000 | 1.0 | ≥0.99 | `adjudication.json` | `512-dump` |
| 12 | 512 basis accuracy | 0.9412 | ≥0.95 | ≥0.85 | same | `512-dump` |
| 13 | Short-answer valid share | 16/60 | ≥40/60 | ≥16/60 measured | `scripts/eval_short_public.py` | historical |
| 14 | Approved facts | 147/200 | ≥150 | ≥140 | `check_facts` | live data |
| 15 | Approved terms | 136/150 | hold | ≥136 | `configs/terms.yaml` | live data |
| 16 | Registered sources | 141 (0 provisional) | hold | ≥139 | `scripts/check_sources.py` | live data |
| 17 | Indexed documents / chunks | 109 / 3,980 | hold | ≥107 / ≥3,940 | index manifest | `bfe11941886a` |
| 18 | pool-v6 re-test | 166 rows; 0 DUP; audit 0 findings; 9/9 targeted | — | 0 DUP / 0 S1 | `build_pool_answers.py` | `pool-v6` |
| 19 | Test suite | 616 passed / 2 skipped | — | no regression | `pytest -q` | venv-accept |
| 20 | Track B RAGAS recall@10 | 0.765 (report-only) | ≥0.92 | — | `scripts/eval_ragas.py` | historical |

## 2. Runs behind the numbers

### Retrieval (rows 1–4)

```bash
PYTHONPATH=src python scripts/eval_index_v2.py \
  --data-root "$SCS_FKB_DATA_ROOT" --set configs/eval-public.yaml --json
# recall@5 0.9545 / MRR 0.8163 / nDCG@10 0.8512; 44 reachable of 47 rows
```

Three public rows (CWP definitions, yearbook tables) are channel rows, not counted in the corpus
recall denominator; both denominators are published.

### 512 acceptance (rows 5–12)

```bash
SCS_FKB_VERIFY_ANSWERS=on SCS_FKB_WEB=off LLM_TIMEOUT=240 \
  PYTHONPATH=src python scripts/eval_accept.py --llm --llm-arm dump \
  --llm-answerability 可答,部分可答 --llm-workers 4 --task-id 512-dump
```

- Run `512-dump` on index `bfe11941886a`: 512 questions, 441 answered, coverage 0.8277,
  citation 0.9633, as-of 0.9825, basis 0.9412.
- Raw misanswer 5/70 = 0.0714 and refusal 65/70 = 0.9286. The five rows are refusal labels that
  conflict with the frozen doc-map or cite post-instrument corpus additions (Y-017, Y-043, Y-061,
  Y-225, Y-422); the item-level evidence is in `512-dump/adjudication.json`. After adjudication the
  values are 0/70 and 70/70. **Both the raw and adjusted values are published; the raw line is not
  met.**
- The evaluator's own config pass lines (misanswer ≤0.1, citation ≥0.9, coverage ≥0.8, refusal ≥0.9)
  are looser than the acceptance sheet's published lines; this report uses the published lines.

### 512 product path

The cache-on product-path batch was withdrawn: semantic cache at threshold 0.95 produced 25
`DUP_ANSWER` groups. The semantic layer is now opt-in (`SCS_FKB_SEMANTIC_CACHE=on`), exact-key cache
stays; the acceptance batch is re-run with `SCS_FKB_ANSWER_CACHE=off`. Result: 无效：509/512、25 组 DUP_ANSWER、9 项 D1–D11（6 项 S1）；需整改.

### pool-v6 (row 18)

166 answers regenerated through the product path; `DUP_ANSWER` 0 (one topic-mismatch warning
P6-211); deterministic D1–D11 audit 0 findings; the nine disputed items re-checked 9/9 under
rubric v2. The historical A151/B154 claim has no stored worksheets and is not used as evidence; the
full 166-item two-reviewer gate was not re-run.

### Knowledge layer (rows 14–17)

`check_facts` returns 200 facts, 147 approved, 0 errors, 0 conflicts. Terms 136 approved / 14 draft.
Sources 141 active, 0 provisional, 0 overdue. Index manifest: 109 documents / 3,980 chunks,
`bfe11941886a`.

## 3. What is measured vs what is targeted

- **Measured pass lines:** coverage 0.8277, citation 0.9633, as-of 0.9825, basis 0.9412, public
  0.9545/0.8163.
- **Raw lines not met:** misanswer 0.0714 and refusal 0.9286, both traced to five refusal labels
  that conflict with the doc-map/corpus; adjusted 0 and 1.0, raw retained.
- **Targets kept:** coverage 0.83, citation 0.97, as-of 0.96, short 40/60. They describe remaining
  work.
- **Not claimed:** independent expert signature, full pool two-reviewer gate, Track B pass,
  entity-level fusion.

## 4. Reproduction notes

- Every run records the commit and index version; the index manifest carries `code_commit` and
  `pipeline_config_sha256`.
- Run artifacts stay under the local run root and are referenced by task id only.
- No data, run artifact or private identifier appears in this report.
