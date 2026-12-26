#!/usr/bin/env python3
"""Run the captain self-check v0.1 task set against the current answer service.

The output is an automated *provisional screen*: it checks that the expected key
groups appear in the answer, that the service did not abstain and that at least
one citation resolves. It is not the final rubric verdict and never claims
real-captain validation. The run artifacts stay under the run root.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.service_v2.answer import build_service  # noqa: E402

WS_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    return WS_RE.sub("", text or "").lower()


def _value(item: Any, key: str, default: Any = "") -> Any:
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def check_groups(text: str, groups: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    normalized = normalize(text)
    details: list[dict[str, Any]] = []
    for group in groups or []:
        alternatives = group.get("any") or []
        min_hits = int(group.get("min_hits", 1))
        hits: list[str] = []
        for alternative in alternatives:
            needle = normalize(str(alternative))
            if needle and needle in normalized:
                hits.append(str(alternative))
        details.append(
            {
                "name": group.get("name", ""),
                "hit": len(hits) >= min_hits,
                "hits": hits,
                "min_hits": min_hits,
            }
        )
    return details


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "-c", "safe.directory=*", "-C", str(ROOT), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tasks", default=str(ROOT / "configs" / "captain-selfcheck" / "tasks.yaml")
    )
    parser.add_argument("--data-root", default=None)
    parser.add_argument("--run-root", default=None)
    parser.add_argument("--out", default=None)
    parser.add_argument(
        "--mode",
        default="",
        help="service answer mode (standard/extractive/dump/short/...); empty = service default",
    )
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args(argv)

    data_root = args.data_root or os.environ.get("SCS_FKB_DATA_ROOT")
    if not data_root:
        parser.error("set SCS_FKB_DATA_ROOT or pass --data-root")
    run_root = args.run_root or os.environ.get("SCS_FKB_RUN_ROOT")
    out = Path(args.out) if args.out else None
    if out is None and run_root:
        out = Path(run_root) / "captain-selfcheck" / "baseline.json"
    if out is None:
        parser.error("set SCS_FKB_RUN_ROOT or pass --out")

    payload = yaml.safe_load(Path(args.tasks).read_text(encoding="utf-8")) or {}
    tasks = list(payload.get("tasks") or [])
    if args.limit:
        tasks = tasks[: args.limit]
    service = build_service(data_root=data_root, run_root=run_root)
    mode = args.mode.strip() or None
    results: list[dict[str, Any]] = []
    for task in tasks:
        started = time.perf_counter()
        response = service.query(task["question"], web="off", mode=mode)
        measured_ms = round((time.perf_counter() - started) * 1000, 1)
        raw = response.model_dump() if hasattr(response, "model_dump") else dict(response)
        citations = []
        for item in raw.get("citations") or []:
            citations.append(
                {
                    "doc_id": _value(item, "doc_id"),
                    "section": _value(item, "section"),
                    "title": _value(item, "title"),
                    "page": _value(item, "page"),
                }
            )
        answer_text = str(raw.get("answer") or "")
        expected = task.get("expected") or {}
        groups = check_groups(answer_text, expected.get("required_groups"))
        cited_docs = [item["doc_id"] for item in citations if item.get("doc_id")]
        expected_docs = list(expected.get("expected_docs") or [])
        expected_doc_hit = (
            bool(set(expected_docs) & set(cited_docs)) if expected_docs else None
        )
        groups_ok = bool(groups) and all(item["hit"] for item in groups)
        provisional_pass = bool(
            not raw.get("abstained") and groups_ok and len(citations) > 0
        )
        row = {
            "id": task.get("id"),
            "category": task.get("category"),
            "question": task.get("question"),
            "answer": answer_text,
            "summary": raw.get("summary"),
            "answerability": raw.get("answerability"),
            "abstained": bool(raw.get("abstained")),
            "reason": raw.get("reason"),
            "mode": raw.get("mode"),
            "summary_source": raw.get("summary_source"),
            "latency_ms": raw.get("latency_ms"),
            "measured_ms": measured_ms,
            "citations": citations,
            "cited_docs": cited_docs,
            "expected_docs": expected_docs,
            "expected_doc_hit": expected_doc_hit,
            "groups": groups,
            "groups_ok": groups_ok,
            "provisional_pass": provisional_pass,
        }
        results.append(row)
        missing = [item["name"] for item in groups if not item["hit"]]
        print(
            f"{row['id']} {'PASS' if provisional_pass else 'FAIL'} "
            f"{row['answerability']}/{row['reason']} "
            f"cites={len(citations)} missing={missing}"
        )

    summary = {
        "tasks": len(results),
        "provisional_pass": sum(1 for row in results if row["provisional_pass"]),
        "abstained": sum(1 for row in results if row["abstained"]),
        "with_citations": sum(1 for row in results if row["citations"]),
        "expected_doc_hits": sum(1 for row in results if row["expected_doc_hit"]),
        "groups_ok": sum(1 for row in results if row["groups_ok"]),
        "median_measured_ms": round(
            sorted(row["measured_ms"] for row in results)[len(results) // 2], 1
        )
        if results
        else None,
    }
    document = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "git_commit": _git_commit(),
        "index_version": getattr(service, "index_version", None),
        "tasks_file": str(args.tasks),
        "tasks_id": payload.get("id"),
        "requested_mode": mode or "(service default)",
        "summary": summary,
        "results": results,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
