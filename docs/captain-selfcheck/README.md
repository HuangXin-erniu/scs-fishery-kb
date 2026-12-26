# 船长出海前合规自查（产品楔子 v0.1）

日期：2026-12-26 · 状态：**草稿，作者自用验证待完成** · 不进入 512 仪器或 29 项验收门禁

本目录是 SCS-FKB 从“问答库”推进到“可被船长使用的小产品”的第一块楔子：
**船长出海前的休渔与合规自查**。它回答的是“能不能做、要什么条件、怎么办、
依据是什么”，不回答“明天哪里鱼多”，也不做地图、AIS/GFW 轨迹或 Merman 预测接入。

## 先看结论

- **验收线保持冻结**：以 `ACCEPT-FINAL6`（`4e6049a` / 索引 `02dd64e1fb32`）为最终基线，
  27/29、结论条件通过；本产品线不改阈值、评估数据、参考集或判分模型。
- **基线不好看但很重要**：现有默认问答路径在同一套 30 题上，按 v0.1 rubric 的
  AI 初判仅 **11/30 通过**（28 条有引用，1 条拒答）。多数失败不是语料没有条款，
  而是默认回答路径把问题路由到相邻模板、旧规则或缓存，答成“罚则/许可证期限”等
  另一件事，或只答一半；详见 [BASELINE.md](BASELINE.md)。
- **先把已编好的内容做成可用卡片**：新增 21 张“自查卡”和移动端页面 `/captain`，
  由官方法规/通告原文支撑；在**同一开发任务集**上，卡片检索取第 1 名即覆盖
  **30/30** 题的 rubric 要点（这是开发集覆盖筛查，不是独立留出测试，更不是真实
  船长验证）；详见 [PROTOTYPE.md](PROTOTYPE.md)。
- **还差作者第一用户实测**：作者需按 [SELF_USE.md](SELF_USE.md) 用 5 个真实任务
  连续使用并打分。此步完成前，只能称“草稿 + 自动检查”，不能称“船长验证有用”。

## 目录

| 内容 | 位置 |
|---|---|
| 30 个任务（六类各 5 个）、公开来源与每题参考要点 | `configs/captain-selfcheck/tasks.yaml` |
| 评测 rubric、失败分类与 v0.1 目标 | `configs/captain-selfcheck/rubric.yaml` |
| 21 张自查卡（结论/条件/步骤/期限/渠道/原文依据） | `configs/captain-selfcheck/cards.yaml` |
| 现有问答服务的基线脚本 | `scripts/eval_captain_selfcheck.py` |
| 卡片覆盖筛查脚本 | `scripts/eval_captain_cards.py` |
| 卡片加载、检索与 `/captain` 路由 | `src/scs_fkb/captain_cards.py`、`src/scs_fkb/service_v2/api.py` |
| 移动端自查页模板 | `src/scs_fkb/service_v2/templates/captain.html` |
| 基线结果、失败原因与根因 | [BASELINE.md](BASELINE.md) |
| 卡片、路由、测试与覆盖筛查 | [PROTOTYPE.md](PROTOTYPE.md) |
| 作者自用验证协议、待办与 go/no-go | [SELF_USE.md](SELF_USE.md) |

## 楔子范围

- **覆盖**：休渔起止与海域、休渔作业类型与钓具例外、船籍港/异地休渔、捕捞辅助船、
  2026 年专项捕捞（品种、作业类型、申请条件、审批、配套服务）、捕捞许可证条件与
  期限/换发/变更、无证捕捞处罚、渔业船员证书补发/持证/转让/配备与处罚、最小网目
  制度与南海拖网/刺网标准、禁用渔具、小于最小网目处罚、进出港报告责任/时限/内容、
  休渔期违规处罚、休闲渔业许可。
- **不覆盖**：渔获量/CPUE/资源量推断、实时天气海况、去哪里作业、Merman 预测、
  AIS/GFW 轨迹、地图看板、生产级多租户部署。

## 边界与约束

- **模型 API**：项目服务的模型配置为 **Iceman Contributor Free**
  （配置标识 `iceman-contributor-free`）；不调用其他模型。`/captain` 页面是确定性
  卡片与检索，不调用模型；既有 `/v1/query` 契约不变。
- **证据纪律**：卡片每条结论均带原文摘录或“据原表整理”的说明；表格整理与外部
  公开答复会明确标注。33 条逐字摘录已核对确实存在于当前 5098-chunk 语料中。
- **人工复核**：卡片状态为 `draft`，未经负责人逐条复核前不应当作正式执法/办事依据；
  页面和设备均提示“以官方最新发布为准，不构成法律意见”。
- **数据边界**：不把轨迹、个人/船舶标识或运行产物写入公开树；不新增/修改
  512 仪器、30 行参考集或验收阈值。
- **阶段边界**：产品线独立推进；Merman、服务器接入适配和地图留待本楔子经作者
  验证后另议。

## 本地运行与复核

```sh
export SCS_FKB_DATA_ROOT=/path/to/data
export SCS_FKB_RUN_ROOT=/path/to/runs
PYTHONPATH=src python3 scripts/serve_v2.py --host 127.0.0.1 --port 8765
# 浏览器或 curl 打开 http://127.0.0.1:8765/captain
```

```sh
# 自动检查（需要项目 dev 依赖；本地数据根按环境设置）
PYTHONPATH=src python3 -m pytest -q tests/test_captain_selfcheck.py
# 对现有问答服务跑基线（会写入运行根）
PYTHONPATH=src python3 scripts/eval_captain_selfcheck.py \
  --out "$SCS_FKB_RUN_ROOT/captain-selfcheck/baseline-default-final.json"
# 对卡片做开发集覆盖筛查（不写数据根）
PYTHONPATH=src python3 scripts/eval_captain_cards.py --top 1 \
  --out "$SCS_FKB_RUN_ROOT/captain-selfcheck/cards-v0.1-top1.json"
```

## 当前结论

1. 这个楔子不缺“底层条款”，缺的是**围绕船长问法的组织、路由、答复口径和第一用户
   验证**。默认问答路径的 11/30 说明不能直接把 `/v1/query` 端给船长用。
2. 卡片页在开发集上可以稳定给出有出处的结论，可作为下一步**作者自用 + 逐条校稿**
   的载体；它不是“问答能力已解决”的证明。
3. 在作者完成自用验证、至少 2–3 位懂行人员走查并修正卡片后，再决定是否进入
   平台化（Merman/地图/服务器接入）。在此之前，建议把精力放在这里，而不是继续
   追 C2/C4 或先铺平台。
