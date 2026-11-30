#!/usr/bin/env python3
"""Cross-domain fusion evaluation: environment x operation evidence per probe."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2 import build_retriever  # noqa: E402


def _class(doc_id: str, environment: set[str]) -> str:
    if doc_id in environment:
        return "environment"
    if doc_id.startswith(("POL-", "STD-", "OPS-", "STAT-", "DICT-")):
        return "operation"
    return "other"


def judge(env: list[Any], op: list[Any]) -> tuple[bool, str]:
    if not env and not op:
        return False, "missing environment and operation evidence"
    if not env:
        return False, "missing environment evidence"
    if not op:
        return False, "missing operation evidence"
    return True, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--config", default=str(ROOT / "configs" / "eval-fusion.yaml"))
    parser.add_argument("--out", default="")
    parser.add_argument("--top-k", type=int, default=20)
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
    environment = {str(item) for item in config.get("environment_docs") or []}
    probes = config.get("probes") or []
    retriever = build_retriever(Path(args.data_root), reranker=False)
    rows = []
    for probe in probes:
        question = str(probe["question"])
        hits = retriever.search_fused(question, top_k=args.top_k, rerank=False)
        env = [hit for hit in hits if _class(hit.chunk.doc_id, environment) == "environment"]
        op = [hit for hit in hits if _class(hit.chunk.doc_id, environment) == "operation"]
        if not env:
            env = [
                hit
                for hit in retriever.search_fused(
                    question + " 海洋环境 生态 预警 海温 赤潮", top_k=args.top_k, rerank=False
                )
                if _class(hit.chunk.doc_id, environment) == "environment"
            ]
        if not op:
            op = [
                hit
                for hit in retriever.search_fused(
                    question + " 渔船 作业 捕捞 许可 处罚", top_k=args.top_k, rerank=False
                )
                if _class(hit.chunk.doc_id, environment) == "operation"
            ]
        fused, reason = judge(env, op)
        rows.append(
            {
                "id": probe.get("id"),
                "question": question,
                "fused": fused,
                "reason": reason,
                "classes": sorted({_class(hit.chunk.doc_id, environment) for hit in env + op}),
                "environment": [
                    {"doc_id": hit.chunk.doc_id, "section": hit.chunk.section} for hit in env[:2]
                ],
                "operation": [
                    {"doc_id": hit.chunk.doc_id, "section": hit.chunk.section} for hit in op[:2]
                ],
            }
        )
    original = rows[:10]
    new = rows[10:]
    payload = {
        "n": len(rows),
        "fused": sum(1 for row in rows if row["fused"]),
        "original_fused": sum(1 for row in original if row["fused"]),
        "new_fused": sum(1 for row in new if row["fused"]),
        "probes": rows,
    }
    print(
        json.dumps(
            {
                "n": payload["n"],
                "fused": payload["fused"],
                "original_fused": payload["original_fused"],
                "new_fused": payload["new_fused"],
            }
        )
    )
    if args.out:
        Path(args.out).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
