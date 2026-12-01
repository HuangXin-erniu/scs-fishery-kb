#!/usr/bin/env python3
"""Export a unified Chinese human-review bundle for Stage 2 evaluation assets.

Covers:
1. Track B non-gold candidate grading (from graded-top5.xlsx & retrieval-graded.jsonl)
2. RAGAS 30-row reference confirmation (from ragas-ref-30.jsonl, optionally with slot answers)
3. Cross-domain 20 fusion probes confirmation (from configs/eval-fusion.yaml)

Reads local data/runs and writes only into ``--out-dir`` (outside Git tracking).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _export_trackb(
    data_root: Path,
    out_dir: Path,
    graded_xlsx: Path | None,
) -> dict[str, Any]:
    graded_path = data_root / "eval" / "industry" / "retrieval-graded.jsonl"
    existing = {
        (str(r.get("id") or ""), str(r.get("doc_id") or "")): r.get("relevance")
        for r in _read_jsonl(graded_path)
    }
    csv_rows: list[dict[str, Any]] = []
    if graded_xlsx is not None and graded_xlsx.is_file():
        wb = load_workbook(graded_xlsx, read_only=True)
        sheet_name = "非金标候选分级" if "非金标候选分级" in wb.sheetnames else wb.sheetnames[0]
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        for raw in rows[1:]:
            if not raw or len(raw) < 6:
                continue
            seq, row_id, question, doc_id, title, suggested = raw[:6]
            note = raw[6] if len(raw) > 6 else ""
            key = (str(row_id or ""), str(doc_id or ""))
            current_rel = existing.get(key, "")
            csv_rows.append(
                {
                    "seq": seq,
                    "id": key[0],
                    "doc_id": key[1],
                    "title": title or "",
                    "question": question or "",
                    "suggested_rel": "" if suggested is None else suggested,
                    "current_graded_rel": current_rel,
                    "confirmed_rel": current_rel
                    if current_rel != ""
                    else ("" if suggested is None else suggested),
                    "review_status": "confirmed" if current_rel != "" else "pending",
                    "note": note or "",
                }
            )
    fields = [
        "seq",
        "id",
        "doc_id",
        "title",
        "question",
        "suggested_rel",
        "current_graded_rel",
        "confirmed_rel",
        "review_status",
        "note",
    ]
    _write_csv(out_dir / "01-trackb-graded-todo.csv", fields, csv_rows)
    pending = sum(1 for row in csv_rows if row["review_status"] != "confirmed")
    summary_lines = [
        "# Track B 非金标候选分级审核清单",
        "",
        f"- 现有 `retrieval-graded.jsonl` 条目数：{len(existing)}",
        f"- 工作表候选条目数：{len(csv_rows)}（待人工确认：{pending}）",
        "- 填写说明：核对 `01-trackb-graded-todo.csv` 中的 `confirmed_rel`"
        "（0=无关，1=背景，2=相关条款，3=直接回答），并将 `review_status` 改为 `confirmed`。",
        "",
    ]
    (out_dir / "01-trackb-graded-summary.md").write_text("\n".join(summary_lines), encoding="utf-8")
    return {"existing_graded": len(existing), "candidates": len(csv_rows), "pending": pending}


def _export_ragas(
    data_root: Path,
    out_dir: Path,
    retriever: Any | None = None,
) -> dict[str, Any]:
    from scs_fkb.answer_v3.slots import answer_with_slots

    refs_path = data_root / "eval" / "ragas-ref-30.jsonl"
    rows = _read_jsonl(refs_path)
    csv_rows: list[dict[str, Any]] = []
    md_lines = [
        "# RAGAS 30 行参考集审核对照",
        "",
        f"- 来源：`{refs_path}`（总计 {len(rows)} 行）",
        "- 填写说明：在 `02-ragas-ref-30-review.csv` 核对 `reference_answer`"
        "（如需修订填写 `revised_reference_answer`），"
        "将 `review_status` 改为 `confirmed`（>=20 行）。",
        "",
    ]
    for row in rows:
        row_id = str(row.get("id") or "")
        question = str(row.get("question") or "")
        ref_ans = str(row.get("reference_answer") or "")
        status = str(row.get("review_status") or "draft")
        slot_text = ""
        slot_cites = ""
        if retriever is not None and question:
            ans = answer_with_slots(question, retriever)
            slot_text = ans.text
            slot_cites = ", ".join(f"{c.doc_id}§{c.section}" for c in (ans.citations or []))
        csv_rows.append(
            {
                "id": row_id,
                "domain": row.get("domain") or "",
                "answerability": row.get("answerability") or "",
                "scs_doc_ids": ",".join(row.get("scs_doc_ids") or []),
                "question": question,
                "reference_answer": ref_ans,
                "revised_reference_answer": "",
                "slot_answer_preview": slot_text[:400],
                "slot_citations": slot_cites,
                "review_status": status,
            }
        )
        md_lines.extend(
            [
                f"## {row_id}（{row.get('domain', '')} / {status}）",
                "",
                f"- 问题：{question}",
                f"- 参考答案草稿：{ref_ans}",
                f"- 期望文档：{', '.join(row.get('scs_doc_ids') or [])}",
            ]
        )
        if slot_text:
            md_lines.append(f"- 离线 slot 臂输出：{slot_text[:300]}")
            md_lines.append(f"- 离线引用：{slot_cites or '无'}")
        md_lines.append("")

    fields = [
        "id",
        "domain",
        "answerability",
        "scs_doc_ids",
        "question",
        "reference_answer",
        "revised_reference_answer",
        "slot_answer_preview",
        "slot_citations",
        "review_status",
    ]
    _write_csv(out_dir / "02-ragas-ref-30-review.csv", fields, csv_rows)
    (out_dir / "02-ragas-ref-30-review.md").write_text("\n".join(md_lines), encoding="utf-8")
    counts = Counter(row["review_status"] for row in csv_rows)
    return {"total": len(csv_rows), "statuses": dict(counts)}


def _export_fusion(
    fusion_config: Path,
    out_dir: Path,
    retriever: Any | None = None,
) -> dict[str, Any]:
    from scripts.probe_fusion import evaluate_probes, load_probe_config

    probes, env_docs = load_probe_config(fusion_config)
    live_map: dict[str, dict[str, Any]] = {}
    if retriever is not None:
        report = evaluate_probes(retriever, probes, env_docs)
        live_map = {str(item["id"]): item for item in report.get("probes") or []}
    csv_rows: list[dict[str, Any]] = []
    md_lines = [
        "# 跨域融合 20 条探针审核清单",
        "",
        f"- 配置：`{fusion_config}`（共 {len(probes)} 条）",
        "- 填写说明：重点审核 `F-11`–`F-20` 问题表述与双类引用合理性，"
        "确认后将 `03-fusion-probes-review.csv` 的 `status` 改为 `confirmed`。",
        "",
    ]
    for index, probe in enumerate(probes, start=1):
        probe_id = str(probe.get("id") or f"F-{index:02d}")
        live = live_map.get(probe_id, {})
        env_cites = ", ".join(
            f"{c['doc_id']}§{c['section']}" for c in (live.get("environment") or [])
        )
        op_cites = ", ".join(f"{c['doc_id']}§{c['section']}" for c in (live.get("operation") or []))
        csv_rows.append(
            {
                "id": probe_id,
                "group": "original" if index <= 10 else "new",
                "status": str(probe.get("status") or "draft"),
                "question": str(probe.get("question") or ""),
                "live_fused": live.get("fused", ""),
                "dual_citation_valid": live.get("dual_citation_valid", ""),
                "environment_hits": env_cites,
                "operation_hits": op_cites,
            }
        )
        md_lines.extend(
            [
                f"## {probe_id}（{'原10条' if index <= 10 else '新增10条'} / "
                f"{probe.get('status', 'draft')}）",
                "",
                f"- 问题：{probe.get('question', '')}",
                f"- 离线融合：`{live.get('fused', '未运行')}`；"
                f"双类引用校验：`{live.get('dual_citation_valid', '未运行')}`",
                f"- 环境类命中：{env_cites or '无'}",
                f"- 作业类命中：{op_cites or '无'}",
                "",
            ]
        )
    fields = [
        "id",
        "group",
        "status",
        "question",
        "live_fused",
        "dual_citation_valid",
        "environment_hits",
        "operation_hits",
    ]
    _write_csv(out_dir / "03-fusion-probes-review.csv", fields, csv_rows)
    (out_dir / "03-fusion-probes-review.md").write_text("\n".join(md_lines), encoding="utf-8")
    return {"total": len(csv_rows)}


def export_bundle(
    data_root: Path,
    out_dir: Path,
    *,
    graded_xlsx: Path | None = None,
    fusion_config: Path = ROOT / "configs" / "eval-fusion.yaml",
    with_slot_answers: bool = False,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    retriever = None
    if with_slot_answers:
        from scs_fkb.retrieve_v2 import build_retriever

        retriever = build_retriever(data_root, reranker=False)
    if graded_xlsx is None or not graded_xlsx.is_file():
        alt = data_root.parent / "runs" / "P03-KNOW-GRADED-LABELS-435" / "graded-top5.xlsx"
        if alt.is_file():
            graded_xlsx = alt
    trackb_info = _export_trackb(data_root, out_dir, graded_xlsx)
    ragas_info = _export_ragas(data_root, out_dir, retriever=retriever)
    fusion_info = _export_fusion(fusion_config, out_dir, retriever=retriever)
    readme = [
        "# SCS-FKB 阶段二中文人工审核包",
        "",
        "请逐项审核并编辑以下三份 CSV 后，使用 `scripts/apply_review_bundle.py` 回写并校验：",
        "",
        f"1. `01-trackb-graded-todo.csv`（{trackb_info['candidates']} 条候选，"
        f"待确认 {trackb_info['pending']}）",
        f"2. `02-ragas-ref-30-review.csv`（{ragas_info['total']} 条参考，"
        f"当前状态 {ragas_info['statuses']}）",
        f"3. `03-fusion-probes-review.csv`（{fusion_info['total']} 条跨域探针）",
        "",
        "回写命令：",
        "```sh",
        "PYTHONPATH=src python scripts/apply_review_bundle.py "
        f"--bundle-dir {out_dir} --data-root {data_root} --check",
        "PYTHONPATH=src python scripts/apply_review_bundle.py "
        f"--bundle-dir {out_dir} --data-root {data_root} --apply",
        "```",
        "",
    ]
    (out_dir / "README.md").write_text("\n".join(readme), encoding="utf-8")
    return {
        "trackb": trackb_info,
        "ragas": ragas_info,
        "fusion": fusion_info,
        "out_dir": str(out_dir),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--out-dir", required=True)
    parser.add_argument(
        "--graded-xlsx",
        default=str(ROOT / "runs" / "P03-KNOW-GRADED-LABELS-435" / "graded-top5.xlsx"),
    )
    parser.add_argument("--fusion-config", default=str(ROOT / "configs" / "eval-fusion.yaml"))
    parser.add_argument("--with-slot-answers", action="store_true")
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    summary = export_bundle(
        Path(args.data_root).expanduser().resolve(),
        Path(args.out_dir).expanduser().resolve(),
        graded_xlsx=Path(args.graded_xlsx).expanduser() if args.graded_xlsx else None,
        fusion_config=Path(args.fusion_config).expanduser().resolve(),
        with_slot_answers=args.with_slot_answers,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
