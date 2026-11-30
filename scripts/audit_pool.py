#!/usr/bin/env python3
"""Rule-based A/B lens over a pool answer batch (see acceptance standard v2 §4.4).

A lens: the D1-D11 audit (citation resolvable, numbers grounded, ...).
B lens: question-term coverage in the visible answer.
The verdict is deterministic and can be reproduced from the two input files.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.audit.detectors import run_all  # noqa: E402
from scs_fkb.audit.schema import AuditRecord  # noqa: E402
from scs_fkb.registry import load_registry  # noqa: E402
from scs_fkb.text import tokenize  # noqa: E402

ACCEPT = 0.35
PARTIAL = 0.15
STOPWORDS = {
    "什么",
    "怎么",
    "如何",
    "是否",
    "哪些",
    "多少",
    "可以",
    "需要",
    "应该",
    "规定",
    "要求",
    "情况",
    "问题",
}


def _rows(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _chunk_index(path: Path) -> dict[str, list[tuple[str, str]]]:
    index: dict[str, list[tuple[str, str]]] = defaultdict(list)
    if not path.is_file():
        return {}
    for row in _rows(path):
        section = str(row.get("section", ""))
        page = row.get("page")
        if not section and page:
            section = f"p.{page}"
        index[str(row["doc_id"])].append((section, str(row.get("text", ""))))
    return dict(index)


def _doc_meta() -> dict[str, dict[str, Any]]:
    registry = load_registry()
    out: dict[str, dict[str, Any]] = {}
    for doc_id, entry in registry.items():
        effective = entry.get("effective") or {}
        out[doc_id] = {
            "level": entry.get("level", ""),
            "effective_from": effective.get("from", ""),
            "effective_to": effective.get("to", ""),
            "year": entry.get("year", ""),
            "publisher": entry.get("publisher", ""),
        }
    return out


def _record(raw: dict[str, Any]) -> AuditRecord:
    return AuditRecord(
        **{key: raw.get(key) for key in AuditRecord.__dataclass_fields__ if key in raw}
    )


def coverage(question: str, answer: str) -> float:
    wanted = [token for token in tokenize(question) if token not in STOPWORDS and len(token) > 1]
    if not wanted:
        return 1.0
    seen = set(tokenize(answer))
    return len([token for token in wanted if token in seen]) / len(wanted)


def verdict(record: AuditRecord, findings: list[Any], factor: float) -> dict[str, Any]:
    s1 = [finding for finding in findings if finding.severity == "S1"]
    if record.abstained or not str(record.visible_answer or "").strip():
        return {
            "id": record.id,
            "verdict": "gap",
            "coverage": round(factor, 4),
            "s1": len(s1),
            "reason": "abstained or empty",
        }
    if s1:
        return {
            "id": record.id,
            "verdict": "defect",
            "coverage": round(factor, 4),
            "s1": len(s1),
            "reason": s1[0].detector,
        }
    if factor >= ACCEPT:
        return {
            "id": record.id,
            "verdict": "accept",
            "coverage": round(factor, 4),
            "s1": 0,
            "reason": "",
        }
    if factor >= PARTIAL:
        return {
            "id": record.id,
            "verdict": "partial",
            "coverage": round(factor, 4),
            "s1": 0,
            "reason": "coverage below accept line",
        }
    return {
        "id": record.id,
        "verdict": "gap",
        "coverage": round(factor, 4),
        "s1": 0,
        "reason": "coverage below partial line",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", required=True)
    parser.add_argument("--answers", required=True)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)

    data_root = Path(args.data_root).expanduser().resolve()
    questions = {row["id"]: str(row["question"]) for row in _rows(Path(args.questions))}
    answers = {row["id"]: row for row in _rows(Path(args.answers))}
    chunk_index = _chunk_index(data_root / "v2" / "processed" / "chunks.jsonl")
    doc_meta = _doc_meta()

    results: list[dict[str, Any]] = []
    counts = {"accept": 0, "partial": 0, "gap": 0, "defect": 0}
    factors: list[float] = []
    for row_id, question in questions.items():
        raw = answers.get(row_id)
        if raw is None:
            results.append(
                {
                    "id": row_id,
                    "verdict": "gap",
                    "coverage": 0.0,
                    "s1": 0,
                    "reason": "missing answer",
                }
            )
            counts["gap"] += 1
            factors.append(0.0)
            continue
        record = _record({**raw, "question": raw.get("question") or question})
        findings = run_all(record, chunk_index, doc_meta)
        factor = coverage(record.question, record.visible_answer)
        row = verdict(record, findings, factor)
        results.append(row)
        counts[row["verdict"]] += 1
        factors.append(factor)

    payload = {
        "schema_version": 1,
        "questions": str(Path(args.questions)),
        "answers": str(Path(args.answers)),
        "rows": len(results),
        "accept": counts["accept"],
        "partial": counts["partial"],
        "gap": counts["gap"],
        "defect": counts["defect"],
        "accept_rate": round(counts["accept"] / len(results), 4) if results else 0.0,
        "coverage_mean": round(sum(factors) / len(factors), 4) if factors else 0.0,
        "thresholds": {"accept": ACCEPT, "partial": PARTIAL},
        "results": results,
    }
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows_n = payload["rows"]
    print(
        f"pool rows={rows_n} accept={payload['accept']} partial={payload['partial']} "
        f"gap={payload['gap']} defect={payload['defect']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
