#!/usr/bin/env python3
"""Build the two expert worksheets required by acceptance standard v2.

* Track B: 200 frozen rows, every gold document plus the top non-gold
  candidates, with a 0-3 relevance column.
* RAGAS: 30 stratified rows with the draft reference answer, for the topic lead
  to confirm or rewrite.

The drafts written under the data root are only defaults: gold documents start
at relevance 3 and everything else at 0 until the expert edits the sheet.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2 import build_retriever  # noqa: E402
from scs_fkb.retrieve_v2.doc_rank import DEFAULT_WEIGHTS, rank_documents  # noqa: E402

HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
HEADER_FONT = Font(bold=True)


def _rows(path: Path) -> list[dict]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _style(sheet, widths: list[int]) -> None:
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cell in sheet[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.freeze_panes = "A2"


def _pick_ragas(dataset: Path, limit: int) -> list[dict]:
    rows = [
        row
        for row in _rows(dataset)
        if str(row.get("answerability") or "") in {"可答", "部分可答"}
        and str(row.get("reference_answer") or "").strip()
    ]
    groups: dict[str, list[dict]] = {}
    for row in rows:
        groups.setdefault(str(row.get("domain") or "其他"), []).append(row)
    for bucket in groups.values():
        bucket.sort(key=lambda item: str(item.get("id")))
    picked: list[dict] = []
    names = sorted(groups)
    cursor = 0
    while len(picked) < limit and names:
        name = names[cursor % len(names)]
        bucket = groups[name]
        if bucket:
            picked.append(bucket.pop(0))
        else:
            names.remove(name)
            continue
        cursor += 1
    return sorted(picked, key=lambda item: str(item.get("id")))


def build(data_root: Path, out_dir: Path, limit: int, ragas_limit: int) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    documents = {
        row["doc_id"]: row for row in _rows(data_root / "v2" / "processed" / "documents.jsonl")
    }
    retriever = build_retriever(data_root, reranker=False)
    retriever.depth = 50
    retriever.bm25_weight = 1.0
    retriever.dense_weight = 1.0

    trackb_rows = [
        row
        for row in _rows(data_root / "eval" / "industry" / "retrieval.jsonl")
        if row.get("status") == "frozen" and row.get("gold_docs")
    ][:limit]

    wb = Workbook()
    notes = wb.active
    notes.title = "说明"
    notes["A1"] = "P03 标注表（验收标准 v2）"
    notes["A1"].font = Font(bold=True, size=14)
    notes["A3"] = "TrackB分级：金标文档默认 3，非金标候选默认 0；请把 0-3 改成你的判断。"
    notes["A4"] = "等级：3=直接回答，2=相关条款，1=背景，0=无关。rel>=2 记为相关。"
    notes["A5"] = "RAGAS30：确认草稿参考答案（是/否），需要改就把全文写进“修改后的参考答案”。"
    notes["A6"] = "未填写的行按默认值计；请在完成后告知执行窗口重新导入。"
    notes.column_dimensions["A"].width = 100

    sheet = wb.create_sheet("TrackB分级")
    sheet.append(["行ID", "问题", "文档", "标题", "是否金标", "现用等级", "建议等级(0-3)", "备注"])
    graded: list[dict] = []
    for row in trackb_rows:
        gold = {
            str(item.get("doc_id")) for item in row.get("gold_docs") or [] if item.get("doc_id")
        }
        hits = retriever.search_fused(str(row["question"]), top_k=50, rerank=False)
        ranked = rank_documents(
            str(row["question"]), hits, documents, weights=DEFAULT_WEIGHTS, top_k=20
        )
        candidates = [doc_id for doc_id, _score in ranked if doc_id not in gold][:5]
        for doc_id in sorted(gold) + candidates:
            title = str(
                (documents.get(doc_id) or {}).get("title_zh")
                or (documents.get(doc_id) or {}).get("title")
                or ""
            )
            is_gold = "是" if doc_id in gold else "否"
            default = 3 if doc_id in gold else 0
            sheet.append([row["id"], row["question"], doc_id, title, is_gold, default, default, ""])
            if doc_id in gold:
                graded.append({"id": row["id"], "doc_id": doc_id, "relevance": 3})
    _style(sheet, [10, 52, 16, 40, 8, 10, 12, 24])

    trackb_path = out_dir / "trackb-labels.xlsx"
    wb.save(trackb_path)

    wb = Workbook()
    notes = wb.active
    notes.title = "说明"
    notes["A1"] = "P03 RAGAS 30 题参考确认表（验收标准 v2）"
    notes["A1"].font = Font(bold=True, size=14)
    notes["A3"] = "确认草稿参考答案（是/否）；需要改就把全文写进“修改后的参考答案”。"
    notes["A4"] = "未确认的行保持 draft，不计入 RAGAS 的 n。"
    notes.column_dimensions["A"].width = 100

    ragas_rows = _pick_ragas(data_root / "eval" / "acceptance" / "dataset.jsonl", ragas_limit)
    ragas_sheet = wb.create_sheet("RAGAS30")
    ragas_sheet.append(
        [
            "行ID",
            "问题",
            "领域",
            "可答性",
            "草稿参考答案",
            "期望文档",
            "确认(是/否)",
            "修改后的参考答案",
            "备注",
        ]
    )
    refs: list[dict] = []
    for row in ragas_rows:
        docs = "；".join(str(item) for item in (row.get("scs_doc_ids") or [])[:4])
        ragas_sheet.append(
            [
                row["id"],
                row["question"],
                row.get("domain", ""),
                row.get("answerability", ""),
                row.get("reference_answer", ""),
                docs,
                "",
                "",
                "",
            ]
        )
        refs.append(
            {
                "id": row["id"],
                "question": row["question"],
                "domain": row.get("domain", ""),
                "answerability": row.get("answerability", ""),
                "reference_answer": row.get("reference_answer", ""),
                "scs_doc_ids": row.get("scs_doc_ids") or [],
                "review_status": "draft",
            }
        )
    _style(ragas_sheet, [10, 52, 14, 10, 60, 30, 10, 60, 20])

    ragas_path = out_dir / "ragas-30.xlsx"
    wb.save(ragas_path)

    graded_path = data_root / "eval" / "industry" / "retrieval-graded.jsonl"
    graded_path.parent.mkdir(parents=True, exist_ok=True)
    graded_path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in graded) + "\n", encoding="utf-8"
    )
    ragas_path_data = data_root / "eval" / "ragas-ref-30.jsonl"
    ragas_path_data.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in refs) + "\n", encoding="utf-8"
    )
    return {
        "trackb_rows": len(trackb_rows),
        "trackb_sheet_rows": sheet.max_row - 1,
        "ragas_rows": len(refs),
        "graded": str(graded_path),
        "ragas": str(ragas_path_data),
        "xlsx": [str(trackb_path), str(ragas_path)],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--ragas-limit", type=int, default=30)
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    result = build(Path(args.data_root), Path(args.out_dir), args.limit, args.ragas_limit)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
