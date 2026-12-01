#!/usr/bin/env python3
"""Cross-domain fusion probe: operation + environment evidence across 20 probes."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2 import build_retriever  # noqa: E402

DEFAULT_CONFIG = ROOT / "configs" / "eval-fusion.yaml"

ENV = {
    "POL-OBS-072",
    "POL-MOA-FORECAST-227",
    "POL-CMA-ENSO-221",
    "STAT-ECO-073",
    "STAT-DIS-074",
    "STAT-SEALEVEL-217",
    "STAT-SEALEVEL-219",
    "POL-LAW-098",
}


def load_probe_config(path: Path) -> tuple[list[dict[str, Any]], set[str]]:
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    env_docs = {str(item) for item in payload.get("environment_docs") or [] if item} or set(ENV)
    probes = [dict(item) for item in payload.get("probes") or [] if item.get("question")]
    return probes, env_docs


def classify_doc(doc_id: str, env_docs: set[str] | None = None) -> str:
    env_set = env_docs if env_docs is not None else ENV
    if doc_id in env_set:
        return "environment"
    if doc_id.startswith(("POL-", "STD-", "OPS-", "STAT-", "DICT-")):
        return "operation"
    return "other"


def _citations_resolvable(
    env_items: list[dict[str, str]],
    op_items: list[dict[str, str]],
    indexed_pairs: set[tuple[str, str]],
    indexed_docs: set[str],
) -> bool:
    if not env_items or not op_items:
        return False
    for item in env_items + op_items:
        doc_id = str(item.get("doc_id") or "")
        section = str(item.get("section") or "")
        if not doc_id or doc_id not in indexed_docs:
            return False
        if section and (doc_id, section) not in indexed_pairs:
            return False
    return True


def evaluate_probes(
    retriever: Any,
    probes: list[dict[str, Any]],
    env_docs: set[str],
    *,
    top_k: int = 20,
    original_count: int = 10,
) -> dict[str, Any]:
    chunks = getattr(retriever, "chunks", []) or []
    indexed_docs = {chunk.doc_id for chunk in chunks}
    indexed_pairs = {(chunk.doc_id, chunk.section) for chunk in chunks}
    rows: list[dict[str, Any]] = []
    for index, probe in enumerate(probes, start=1):
        question = str(probe["question"])
        probe_id = str(probe.get("id") or f"F-{index:02d}")
        hits = retriever.search_fused(question, top_k=top_k, rerank=False)
        env = [hit for hit in hits if classify_doc(hit.chunk.doc_id, env_docs) == "environment"]
        op = [hit for hit in hits if classify_doc(hit.chunk.doc_id, env_docs) == "operation"]
        if not env:
            env = [
                hit
                for hit in retriever.search_fused(
                    question + " 海洋环境 生态 预警", top_k=top_k, rerank=False
                )
                if classify_doc(hit.chunk.doc_id, env_docs) == "environment"
            ]
        if not op:
            op = [
                hit
                for hit in retriever.search_fused(
                    question + " 渔船 作业 捕捞 许可", top_k=top_k, rerank=False
                )
                if classify_doc(hit.chunk.doc_id, env_docs) == "operation"
            ]
        env_cites = [{"doc_id": hit.chunk.doc_id, "section": hit.chunk.section} for hit in env[:2]]
        op_cites = [{"doc_id": hit.chunk.doc_id, "section": hit.chunk.section} for hit in op[:2]]
        fused = bool(env and op)
        dual_valid = _citations_resolvable(env_cites, op_cites, indexed_pairs, indexed_docs)
        rows.append(
            {
                "id": probe_id,
                "status": str(probe.get("status") or "draft"),
                "question": question,
                "fused": fused,
                "dual_citation_valid": dual_valid,
                "classes": sorted({classify_doc(hit.chunk.doc_id, env_docs) for hit in env + op}),
                "environment": env_cites,
                "operation": op_cites,
            }
        )
    fused_flags = [row["fused"] for row in rows]
    orig = fused_flags[:original_count]
    new = fused_flags[original_count:]
    passed_rows = [row for row in rows if row["fused"]]
    dual_validity = (
        round(sum(1 for row in passed_rows if row["dual_citation_valid"]) / len(passed_rows), 4)
        if passed_rows
        else 0.0
    )
    return {
        "n": len(rows),
        "fused": sum(fused_flags),
        "original_fused": sum(orig),
        "new_fused": sum(new) if new else None,
        "dual_citation_validity": dual_validity,
        "probes": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--out", default="")
    parser.add_argument("--top-k", type=int, default=20)
    args = parser.parse_args(argv)
    if not args.data_root:
        print("set SCS_FKB_DATA_ROOT", file=sys.stderr)
        return 2
    probes, env_docs = load_probe_config(Path(args.config))
    retriever = build_retriever(Path(args.data_root), reranker=False)
    report = evaluate_probes(retriever, probes, env_docs, top_k=args.top_k)
    print(
        json.dumps(
            {
                "n": report["n"],
                "fused": report["fused"],
                "original_fused": report["original_fused"],
                "new_fused": report["new_fused"],
                "dual_citation_validity": report["dual_citation_validity"],
            }
        )
    )
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
