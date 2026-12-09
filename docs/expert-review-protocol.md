# 独立评审协议（G7）

**项目**：scs-fishery-kb-public（SCS-FKB）
**生成时间**：2026-12-09
**性质**：可执行的评审协议与材料清单；人工专家组的签字仍属外部项
**依据**：标准 v2 §7.4、§4.9；决策 `D-003`、`D-007`、`D-009`

## 1. 目标与边界

标准 v2 §7.4 要求“独立第三方专家评价”。本协议规定评审对象、抽样、评分维度、一致性与归档方式，使评审可被外部专家直接执行；同时明确：**自动化评审不能替代人工专家签字**，其结论一律标注 `reviewer_type=automated_independent`。

## 2. 评审对象与材料包

材料根：`runs/ACCEPT-FINAL/`

| 材料 | 路径 |
|---|---|
| 正式验收结果 | `pass2/acceptance.json`、`pass2/evidence.json` |
| RAGAS 明细（30 行 × 3 变体） | `pass2/accept/ragas.json` |
| Track B 检索明细与测试集单列 | `pass2/acceptance.json` 的 `metrics.trackb`、`tb23-ce.json` |
| 512 槽位与离线交付 | `pass2/accept/slots.jsonl`、`accept512-slot.json` |
| pool 与跨域 | `pass2/accept/pool-review.json`、`fusion.json` |
| 需求基线与证据矩阵（G1） | `docs/requirements-baseline.md` |
| 整改台账 | `docs/remediation-ledger.md` |
| 主机与运行环境记录 | `host-stability.json`、`baseline.json` |

## 3. 专家组构成

- 3 名外部专家：渔业法规（1）、海上执法/渔业管理（1）、评测方法与统计（1）。
- 独立性：与本项目无雇佣、资助或共同发表关系；签署利益冲突声明。
- 设 1 名非投票秘书负责材料分发、计时与记录。

## 4. 抽样与评分

- 样本：从 512 题仪器分层抽取 30 题（覆盖四类 persona 与主要领域），抽样脚本与随机种子归档；样本对专家盲化（不告知模型版本与历史得分）。
- 维度（每项 1–5 分）：①引用正确性（引用是否支持结论）；②结论正确性；③拒答适当性；④时效/口径声明。
- 双评：每项由 2 名专家独立评分，第三人仲裁分歧；报告 Krippendorff's α 或 Cohen's κ（目标 ≥0.6）。
- 引用支持性判定建议采用 NLI 式 entailment（ALCE 口径），而不是“引用可解析”即视为支持。

## 5. 自动化独立预审（可执行部分）

在人工专家组到位前，执行一次**不同模型/独立上下文**的自动化独立预审，作为旁证：

- 执行者：与判分模型不同的模型/代理；输入为 §2 材料包；输出为逐项发现（问题、证据、严重度）。
- 标注：`reviewer_type=automated_independent`，`status=auto_verified`；材料中不得表述为人工专家意见。
- 局限：不能替代人工；不改变任何门禁结论；发现进入整改台账，由负责人决定是否修复。
- 已执行的第一轮意见见 `docs/expert-review-automated.md`（结论：条件通过不成立，应表述为整改后复评）。

## 6. 执行步骤

1. 负责人确认专家组名单与档期；
2. 秘书分发材料包与评分表（含 30 题逐题表）；
3. 双评 + 仲裁，形成评分表与一致性统计；
4. 出具《独立评审意见》：结论、逐项问题、整改建议、签字页；
5. 归档到 `runs/ACCEPT-FINAL/expert-review/`，并在验收包引用。

## 7. 当前状态

| 项 | 状态 |
|---|---|
| 协议与材料清单 | 已完成（本文档） |
| 自动化独立预审 | 第一轮已完成（`docs/expert-review-automated.md`） |
| 人工专家组 | **未组织**，为外部未关闭项 |

## 8. 参考文献

- Gao et al., *Enabling Large Language Models to Generate Text with Citations* (ALCE), 2023：https://ar5iv.labs.arxiv.org/html/2305.14627
- Es et al., *RAGAS: Automated Evaluation of Retrieval Augmented Generation*, 2023：https://arxiv.org/abs/2309.15217
- *The Coin Flip Judge? Reliability and Bias in LLM-as-a-Judge Evaluation*, 2026：https://aclanthology.org/2026.groundlm-1.64.pdf
- Ru et al., *RAGChecker: A Fine-grained Framework for Diagnosing RAG*, 2024：https://pypi.org/project/ragchecker/
