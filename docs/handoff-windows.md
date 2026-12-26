# 交接说明（Windows 端继续执行）

日期：2026-12-13。Mac 端会话在此暂停，后续由 Windows 端独立推进。

## 1. 当前状态

| 项 | 值 |
|---|---|
| 主分支 / 远端 | `ca458f3`（TASK-061，CE 重排） |
| 语料 | 171 docs / 4946 chunks，索引 `1a6c0ac96418` |
| 未完成任务 | 无（TASK-062 已取消） |

### 确定性门禁（全绿）

| 指标 | 值 | 阈值 |
|---|---|---|
| A2 direct | 0.9062（609/672） | ≥0.90 |
| B4a / B4b | 0.9333 / 0.7841 | 0.88 / 0.78 |
| B1 / B2 / B3 | 0.935 / 0.6704 / 0.7261 | 0.93 / 0.65 / 0.70 |
| A9 检索 p95 | 154 ms | ≤700 ms |
| 512 p95（CE 重排开启） | 256 ms | ≤700 ms |

### 忠实 RAGAS（ragas-v3，30 行，CE 重排开启）

| 指标 | 值 | 阈值 | 状态 |
|---|---|---|---|
| C1 | 0.9500 | 0.90 | 通过 |
| C2 | 0.6184 | 0.65 | 差 0.032 |
| C3 | 0.9124 | 0.65 | 通过 |
| C4 | 0.3683 | 0.60 | 差 0.232 |

运行文件：`runs/ACCEPT-FINAL/ragas-v3-ce.json`；另有一次在重建后语料上的最终复跑，日志 `/tmp/ragas-v3-final.log`、输出 `runs/ACCEPT-FINAL/ragas-v3-final.json`（若已完成，以它为准）。

## 2. 已生效的机制（不要回退）

1. **D-012 / ADR-0014**：C3 口径为“引用是否覆盖答案所需”（阈值仍 0.65），`PROMPT_VERSION=ragas-v3`。
2. **冻结 IDF**（`data/v2/index/bm25_frozen.json`）：BM25 的 idf/avgdl 固化在锚定语料，新增文档不再破坏公开集排序。
3. **样板文过滤**（`src/scs_fkb/ingest_v2/chunking.py`）：丢弃导航/封面/目录 chunk，C4 +0.015。
4. **CE 重排**（`src/scs_fkb/answer_v3/slots.py`）：仅在 `SCS_FKB_RERANK=on` 时生效；C1/C2/C3 提升，512 p95 256ms。**正式评测必须带上该环境变量**，否则指标回落。
5. **检索配置接线**（`build_retriever` 读取 `configs/pipeline.yaml` 的 bm25/dense/fusion/title 权重）。
6. **白名单结构**：`configs/web-sources.yaml` 的条目必须写在 `allowlist:` 列表内、`timeout_seconds` 之前。

## 3. 环境要点

- 主机：`RS_server`（43.139.69.203:4001，user `hx`，key `~/.ssh/rs_server_ed25519`）。
- 工作区与 worktree：见 `project.json` 的 `execution.repository` 与 `execution.worktree_root`（权威端集中式工作区；绝对路径不入公开树）。
- venv：权威端项目虚拟环境 `venv/bin/python`（torch 2.15.0、sentence-transformers 6.3.0 已装；绝对路径按 `project.json` 与运维指引使用，不入公开树）。
- 运行前：`unset HTTPS_PROXY HTTP_PROXY ALL_PROXY https_proxy http_proxy all_proxy`；`PYTHONPATH=src`。
- 串行：`OMP_NUM_THREADS=8 SCS_FKB_THREADS=8`，`setsid nohup` 后台运行；主机偶发断连/重启，长任务务必分离运行并落日志。
- AgentHub：`./client.sh`（Mac）/ `client.ps1`（Windows）；任务经 `post → claim → submit → review → close`。

## 4. 待办（按优先级）

1. **读取最终 RAGAS**：`runs/ACCEPT-FINAL/ragas-v3-final.json`（或等后台跑完）。
2. **重跑正式 pass**：`runs/ACCEPT-RERANK/acceptance.json` 是基于旧语料索引（`7d95be45b6c6`，多两篇未登记文档）的，不能用于结题。需在当前语料（`1a6c0ac96418`）上重跑：
   `SCS_FKB_RERANK=on PYTHONPATH=src python scripts/accept_all.py --data-root data --run-root runs/ACCEPT-FINAL2`
3. **C2**：差 0.032。已试过短答案/去问句回声/去引用标记，均伤 C1/C3；可选方向是更自然的作答措辞（需逐次回归）。
4. **C4**：差 0.232，属结构性缺口（口语问句 ↔ 法条语义）。已否决 bge-large（B4b 0.7563）、多查询/兄弟章节证据包、prior 调整。有效方向是补“科普/业务说明”类语料（样板文过滤 + 冻结 IDF 下每篇约 +0.01–0.02）。
5. 收口（若决定“整改后复评”）：把最终指标与边界写入 `docs/acceptance.md`、`acceptance.yaml`、`docs/revaluation-evidence.md` 并推送。

## 5. 相关文档

- `docs/revaluation-evidence.md`（第 6–8 节：全部实验矩阵与结论）
- `docs/adr/0014-c3-citation-coverage.md`（C3 口径修订）
- `runs/ACCEPT-FINAL/ragas-v3-*.json`（各轮忠实评测）

## 6. 纪律

不降阈值、不改评估数据、不伪造评审；任何失败实验立即回退；每批改动必须过 A2/B4b 与忠实 RAGAS 回归。

## 7. Windows 端完成情况（2026-12-15）

- `TASK-064` 完成结题收口：正式验收在重建语料 `1a6c0ac96418`（提交 `d137af4`）重跑，11 步全部 `ok`、`reproducibility.complete = 1`，综合 **`24/29 PASS`**（旧判分 `C1–C4`，口径说明见 `docs/acceptance.md`）；按 D-012 口径 **`26/29`**（未闭合 `B1`、`C2`、`C4`）。
- 忠实 RAGAS（`ragas-v3`，`iceman-contributor-free`）：CE 关闭 `0.9389/0.5821/0.8705/0.3684`（正式）；CE 开启 `0.9500/0.6142/0.9124/0.3638`（对照，512 p95 `4336ms` 违反 `A10`，不部署）。
- 第 4 节 todo 已处理：①终跑已读取并用干净复跑替代；②正式 pass 已在当前语料重跑；③`C2`/`C4` 按用户决策如实披露、不追加实验；④收口文档已更新并推送。
- 决策：`D-013`；整改：`docs/remediation-ledger.md` 第 6 节。
- **最终复评（2026-12-15，`D-014`/`D-015`）**：`ACCEPT-FINAL4`（`81ce532` / 索引 `5a9d2583459b`）**27/29 PASS**（仅 `C2 = 0.5852`、`C4 = 0.4117` 未闭合；`B1 = 0.935`），按披露结题，结论 **条件通过**；`TASK-066`–`TASK-071` 整改链见 `docs/remediation-ledger.md` §6、`docs/revaluation-evidence.md` §10。
- **路径 B 复评（2026-12-16，`D-016`）**：`ACCEPT-FINAL5`（`eccfaca` / 索引 `02dd64e1fb32`）**27/29 PASS**：`C1–C4 = 0.9278/0.6059/0.9110/0.4307`、`B1/B2/B3 = 0.935/0.6599/0.7053`；`C2`、`C4` 仍未闭合；详见 `docs/revaluation-evidence.md` §11。
- **路径 B 第二轮（2026-12-16，`D-017`）**：`ACCEPT-FINAL6`（`4e6049a` / 索引 `02dd64e1fb32`）**27/29 PASS**：`C1–C4 = 0.9278/0.6128/0.9110/0.4403`、`B1/B2/B3 = 0.935/0.6604/0.7079`；`C2`、`C4` 仍未闭合；详见 `docs/revaluation-evidence.md` §12。
- **最终收口（2026-12-26，`D-018`）**：以 `ACCEPT-FINAL6` 为最终验收基线，结论**条件通过**；不再追加 C2/C4 实验，产品化推进另立任务。本交接说明的历史状态不再更新。
