# South China Sea Nearshore Fishery Knowledge Base (SCS-FKB)
**南海近海渔船作业与渔情知识库（SCS-FKB）**

[English](README.md) | [简体中文](README.zh-CN.md)

[![CI](https://github.com/HuangXin-erniu/scs-fishery-kb/actions/workflows/ci.yml/badge.svg)](https://github.com/HuangXin-erniu/scs-fishery-kb/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Docs: CC BY 4.0](https://img.shields.io/badge/docs-CC%20BY%204.0-lightgrey.svg)](LICENSE-docs)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](pyproject.toml)

A retrieval-augmented knowledge base for **fishing vessel operations** and **fishery conditions** in the nearshore **South China Sea**.

The project turns documents, data dictionaries, product descriptions, fishery bulletins, regulations, standards and research reports into a searchable, citable and evaluable domain knowledge base, and provides retrieval-augmented question answering with traceable evidence.

> **中文简介**：本项目把南海近海渔船作业与渔情相关的公开文档、统计口径、法规标准与产品说明，
> 整理成可检索、可引用、可评测的领域知识库，并提供带出处证据的检索增强问答。
> 当前管线与 512 题私有验收已完成；可选网络证据层默认关闭，只作带标注的线索。
> 仓库不发布任何数据或运行产物；完整中文说明见 [README.zh-CN.md](README.zh-CN.md)。

## Status

**Final acceptance: conditional pass (ACCEPT-FINAL6, re-evaluated 2026-12-16; formally closed 2026-12-26, `D-018`).**

- **Latest formal acceptance**: `ACCEPT-FINAL6` (run commit `4e6049a`, index `02dd64e1fb32`): all 11 steps `ok`, `reproducibility.complete = 1`, 0 guard hits, **27/29 hard gates passed**. The failing hard gates are `C2` (answer relevancy, measured `0.6128`, threshold ≥ 0.65) and `C4` (context recall, measured `0.4403`, threshold ≥ 0.60); `C1 = 0.9278`, `C3 = 0.9110`, `C5 = 1.0000`; report item `C6 = 1.0000` (three-variant range, target ≤ 0.25). Under [acceptance standard v2](docs/acceptance-standard-v2.md) §7 the conclusion is a **conditional pass**, not a pass.
- **Corpus and evidence**: 191 registered sources, 177 documents (172 with chunks) and 5,098 chunks, index `02dd64e1fb32`; see [docs/acceptance.md](docs/acceptance.md), [docs/metrics-report.md](docs/metrics-report.md) and `runs/ACCEPT-FINAL6/`.
- **Open items**: hard gates `C2` and `C4`; report item `C6`; external items `G1` (external initiation/closure documents) and `G7` (independent expert/human review); the 30-row reference set is `auto_verified` without human signatures. The round-3 path-B lexical and semantic evidence-pack attempts both failed and were reverted (`C4` fell to `0.2485`/`0.2789`); see [docs/revaluation-evidence.md](docs/revaluation-evidence.md) §13.
- **Close-out terms**: thresholds, evaluation data and the reference set are unchanged and not superseded; no further C2/C4 experiments are run under the current standard. The subsequent product line (captain compliance self-check) has its own objectives and evaluation and does not change this acceptance baseline.
- **Product wedge v0.1 (draft)**: captain pre-departure compliance self-check page `/captain` (21 cards pending review, 30-task set; see [docs/captain-selfcheck/README.md](docs/captain-selfcheck/README.md)); development-set screen and author self-use preparation only, no change to this acceptance baseline.
- The service is a local single-user interface (default `127.0.0.1:8765`, see [docs/interface.md](docs/interface.md)); the repository publishes no data or run artifacts ([docs/data-policy.md](docs/data-policy.md)).

Phase updates are announced in [GitHub Discussions](https://github.com/HuangXin-erniu/scs-fishery-kb/discussions/12).

### Corpus and acceptance at a glance

| Item | Value |
|---|---|
| Registered sources | 191 |
| Index size | 177 documents (172 with chunks), 5,098 chunks (index `02dd64e1fb32`) |
| Knowledge layer | Approved facts 147 / terms 136 |
| Evaluation instrument | Private 512-question acceptance instrument; 30-row RAGAS reference set (`auto_verified`) |
| Latest acceptance | ACCEPT-FINAL6: 27/29 hard gates passed; conclusion: conditional pass |
| Known gaps | C2/C4 hard gates, C6 report item, external G1/G7; four reference documents have no admissible official full text yet |

This project has no versioned releases: no tags, no GitHub Releases and no semantic versions. `main` is the latest state; cite a commit SHA. Changes are recorded in the [project log](docs/project-log.md).

**No data or run artifacts are published in this repository.** See [docs/data-policy.md](docs/data-policy.md).

## Scope

**In scope**

- Knowledge-layer corpus governance: sources, licences, sensitivity, metadata, versions and hashes.
- Document parsing, structure-aware chunking and table/indicator extraction.
- Hybrid retrieval (BM25 + dense embeddings) with metadata filters and optional reranking.
- Retrieval-augmented answers with citations, abstention and evaluation.
- A `/v1` query interface contract for downstream platform integration (contract only; no data integration).

**Out of scope**

- Training or serving fishery-forecasting models.
- Publishing raw environmental grids, forecast products, or full AIS/VMS tracks.
- Production multi-tenant platform, authentication or monitoring.
- Data integration with downstream platforms; that work is handled separately.

## Framework and plan

| Document | Purpose |
|---|---|
| [Project scope](PROJECT.md) · [中文](PROJECT.zh-CN.md) | Objectives, scope, non-goals and data policy |
| [Architecture](docs/architecture.md) | Layers, components, data flow, data contracts and runtime |
| [Project plan](docs/plan.md) | Work packages, milestones, roles, quality gates and risks |
| [Evaluation](docs/evaluation.md) | Question set, metrics, protocol, targets and reporting |
| [Corpus inventory](docs/corpus.md) | Registered sources, licences, sensitivity and coverage |
| [Project log](docs/project-log.md) | Dated record of material project changes |
| [Governance](GOVERNANCE.md) | Roles, decisions, version policy and boundaries |
| [Glossary](docs/glossary.md) | Bilingual terminology for fishery and retrieval concepts |
| [Architecture decisions](docs/adr/README.md) | Dated records of material project decisions |
| [Style guide](docs/style-guide.md) | Language, links, citations and commit conventions |

## Repository layout

```text
scs-fishery-kb/
├── README.md / README.zh-CN.md
├── PROJECT.md / PROJECT.zh-CN.md
├── GOVERNANCE.md                roles, decisions and boundaries
├── LICENSE / LICENSE-docs       code Apache-2.0; docs CC BY 4.0
├── CITATION.cff
├── .github/                     community files, CI, issue and PR templates
├── configs/                     corpus register and schema
├── docs/                        architecture, plan, evaluation, policy, glossary, ADRs
├── scripts/                     public-tree validation
└── tests/                       config and public-tree tests
```

Data and run artifacts are local-only and never enter the published tree.

## Quick start

For the pinned Linux development and retrieval environment, see [the environment guide](docs/development-environment.md).

```sh
git clone https://github.com/HuangXin-erniu/scs-fishery-kb.git
cd scs-fishery-kb

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

make check
```

`make check` runs lint, format check, tests and the public-tree validation. Dependencies are declared in `pyproject.toml` as a core set plus `rag`, `service` and `dev` extras; the requirements files overlap but are not identical (`requirements.txt` core, `requirements-rag.txt` retrieval, document processing and HTTP service, `requirements-dev.txt` tests and linting); the Linux lock resolves their union with the project extras. CI installs only `requirements-dev.txt` and runs the public checks without a model download. Installable as `pip install -e ".[rag,service]"`; the model client is the `openai` SDK and reads `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_TIMEOUT` and `SCS_FKB_LLM_SESSION`.

The pipeline reads sources from `SCS_FKB_DATA_ROOT` and writes the processed store there; no data and no index enter the repository:

```sh
export SCS_FKB_DATA_ROOT=/path/to/local/data
PYTHONPATH=src python3 scripts/build_v2.py        # parse registered sources into the local store
PYTHONPATH=src python3 scripts/build_index_v2.py  # build the local BM25 + dense index
PYTHONPATH=src python3 -m scs_fkb ask "2026年南海区伏季休渔从什么时候开始？"
PYTHONPATH=src python3 -m scs_fkb ask --full "2026年南海区伏季休渔从什么时候开始？"
PYTHONPATH=src python3 -m scs_fkb serve   # UI at /, demo at /demo, OpenAPI at /docs, metrics at /metrics
```

`ask` prints a short contract summary and the main citations; `--full` prints the
full evidence text. The build commands need the local data root; CI runs
`make check` only, so the public tree stays data-free.

The default answer arm is **clause dump**: each retrieved clause is quoted sentence by sentence with its own `[DOC §section]` citation, the highest-overlap sentence is placed on top, and a deterministic numeric-comparison block renders Chinese numerals, Latin units and table-header units without inventing values. No model call is made for the answer. The arm keeps `SCS_FKB_DUMP_DEPTH=300`, `SCS_FKB_DUMP_MODE=block`, `SCS_FKB_DUMP_HITS=300` and `SCS_FKB_DUMP_CHARS=100000`; `SCS_FKB_ANSWER_MODE=extractive|llm|facet|quotes` switches arms. `SCS_FKB_DUMP_TOPIC` is a diagnostic and stays off.

## Data and artifacts

- Data and run artifacts live outside the repository and are never committed.
- `SCS_FKB_DATA_ROOT` and `SCS_FKB_RUN_ROOT` point to the local data and run roots; see `.env.example`.
- Licences and sensitivity are recorded per source in `configs/corpus.yaml`.
- Sources with `license: unknown` or `sensitivity: unknown` are held and must not be ingested.
- `restricted` sources must stay local and must never be sent to an external model API.
- The public repository contains no data, no indexes and no run outputs.

See [docs/data-policy.md](docs/data-policy.md) for details.

## Roadmap

| Milestone | Deliverable | Status |
|---|---|---|
| M0 | Framework: scope, architecture, plan, evaluation, corpus register, tooling | done |
| M1 | Minimal pipeline: parse, chunk, index, retrieve, answer with citations | done |
| M2 | Retrieval baseline: BM25 / dense / hybrid comparison | done |
| M3 | Evaluation report and service prototype | done |
| M4 | `/v1` query interface contract for downstream integration (data integration is separate) | contract done |

Milestones describe work stages, not releases. M1–M3 are complete; the M4 `/v1` contract is in `docs/interface.md` and `configs/interface.yaml`, and downstream data integration remains separate and outside this project's scope.

## Citation

If you use this project, please cite it using [CITATION.cff](CITATION.cff).

## License

- Code: [Apache License 2.0](LICENSE).
- Documentation: [Creative Commons Attribution 4.0 International](LICENSE-docs).
- Data: not distributed with this repository; see [docs/data-policy.md](docs/data-policy.md).

## Contributing

See [CONTRIBUTING.md](.github/CONTRIBUTING.md), [CODE_OF_CONDUCT.md](.github/CODE_OF_CONDUCT.md), [SECURITY.md](.github/SECURITY.md) and [GOVERNANCE.md](GOVERNANCE.md).
