#!/usr/bin/env python3
"""RAGAS-compatible judge for the deterministic slot arm.

Reference-based metrics (context precision/recall) are reported only for rows
that actually carry a reference answer; empty references are not scored as 0.
Structural labels and question restatements are removed before judging.
Under acceptance-standard-v2, reference sets with fewer than ``--min-confirmed``
confirmed rows (default 20) return ``status="not_run"`` instead of scoring
unreviewed drafts. Setting ``SCS_FKB_LLM_CACHE_ONLY=1`` reads local
``llm-cache`` entries without requiring an API key or calling any network API.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from eval_ragas import (  # noqa: E402
    FAITHFULNESS,
    PRECISION,
    RECALL,
    RELEVANCY,
    _contexts,
    _judge,
    _rows,
    normalize_answer,
)

from scs_fkb.answer_v3.slots import answer_with_slots  # noqa: E402
from scs_fkb.llm import LLMClient, LLMConfig  # noqa: E402
from scs_fkb.rag import LLMCache  # noqa: E402
from scs_fkb.service_v2.answer import build_service  # noqa: E402

DEFAULT_CACHE_MODEL = "deepseek-v4.1-flash"


def _stats(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"mean": None, "range": None, "n": 0}
    return {
        "mean": round(sum(values) / len(values), 4),
        "range": round(max(values) - min(values), 4),
        "n": len(values),
        "unstable": (max(values) - min(values)) > 0.3,
    }


def _cache_only_enabled() -> bool:
    return os.environ.get("SCS_FKB_LLM_CACHE_ONLY", "").strip().lower() in {
        "1",
        "on",
        "true",
        "yes",
    }


def _load_ref_rows(
    refs_path: Path,
    *,
    include_draft: bool = False,
    allow_auto_verified: bool = False,
) -> tuple[list[dict[str, Any]], int, int]:
    all_rows = [
        json.loads(line)
        for line in refs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    with_ref = [row for row in all_rows if str(row.get("reference_answer") or "").strip()]
    if include_draft:
        return with_ref, len(with_ref), len(all_rows)
    allowed = {"confirmed", "auto_verified"} if allow_auto_verified else {"confirmed"}
    confirmed = [
        row for row in with_ref if str(row.get("review_status") or "").strip().lower() in allowed
    ]
    return confirmed, len(confirmed), len(all_rows)


def _citations_valid(result: Any, indexed_docs: set[str]) -> bool:
    citations = list(getattr(result, "citations", []) or [])
    if getattr(result, "abstained", False):
        return all(str(getattr(item, "doc_id", "")) in indexed_docs for item in citations)
    if not citations:
        return False
    return all(str(getattr(item, "doc_id", "")) in indexed_docs for item in citations)


_METRIC_KEYS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def _variant_summary(per_row: list[dict[str, Any]], repeat: int) -> dict[str, Any]:
    """C6: per-row range across judge variants, over rows that have all variants."""
    complete = [
        row
        for row in per_row
        if all(int((row.get(key) or {}).get("n") or 0) == repeat for key in _METRIC_KEYS)
    ]
    ranges = [
        float((row.get(key) or {}).get("range"))
        for row in complete
        for key in _METRIC_KEYS
        if isinstance((row.get(key) or {}).get("range"), (int, float))
    ]
    return {
        "variant_complete_rows": len(complete),
        "judge_range_max": round(max(ranges), 4) if ranges else None,
        "judge_range_mean": round(sum(ranges) / len(ranges), 4) if ranges else None,
    }


def _c5_stats(rows: list[tuple[str, list[str]]], indexed_docs: set[str]) -> dict[str, Any]:
    """C5: share of LLM cited-arm answers whose citations all resolve."""
    attempts = len(rows)
    traceable = 0
    fallbacks = 0
    reasons: dict[str, int] = {}
    for reason, citations in rows:
        if reason != "cited_llm" or not citations:
            fallbacks += 1
            key = reason if reason != "cited_llm" else "fallback:empty_citations"
            reasons[key] = reasons.get(key, 0) + 1
            continue
        if all(doc in indexed_docs for doc in citations):
            traceable += 1
        else:
            fallbacks += 1
            reasons["fallback:unresolved_citation"] = (
                reasons.get("fallback:unresolved_citation", 0) + 1
            )
    return {
        "llm_attempts": attempts,
        "llm_traceable": traceable,
        "fallbacks": fallbacks,
        "llm_fallback_reasons": reasons,
        "citation_validity": round(traceable / attempts, 4) if attempts else None,
    }


def _measure_llm_arm(svc: Any, rows: list[dict[str, Any]]) -> list[tuple[str, list[str]]]:
    """Run the optional LLM cited arm; a crashed or rejected arm counts as a fallback."""
    previous_arm = os.environ.get("SCS_FKB_ANSWER_ARM")
    previous_cache = os.environ.get("SCS_FKB_ANSWER_CACHE")
    os.environ["SCS_FKB_ANSWER_ARM"] = "auto"
    os.environ["SCS_FKB_ANSWER_CACHE"] = "off"
    results: list[tuple[str, list[str]]] = []
    detailed = getattr(svc, "cited_answer_detailed", None)
    try:
        for row in rows:
            question = str(row.get("question") or "")
            try:
                if callable(detailed):
                    result, status = detailed(question)
                else:
                    result = svc.cited_answer(question)
                    status = "cited_llm" if result is not None else "fallback"
            except Exception:  # noqa: BLE001 - a crashed arm is a fallback, not a run failure
                results.append(("fallback:exception", []))
                continue
            if result is None:
                results.append((status or "fallback", []))
                continue
            answer = getattr(result, "answer", None)
            results.append(
                (
                    "cited_llm",
                    [
                        str(getattr(item, "doc_id", ""))
                        for item in getattr(answer, "citations", []) or []
                    ],
                )
            )
    finally:
        if previous_arm is None:
            os.environ.pop("SCS_FKB_ANSWER_ARM", None)
        else:
            os.environ["SCS_FKB_ANSWER_ARM"] = previous_arm
        if previous_cache is None:
            os.environ.pop("SCS_FKB_ANSWER_CACHE", None)
        else:
            os.environ["SCS_FKB_ANSWER_CACHE"] = previous_cache
    return results


def _resolve_judge_client(
    cache_dir: Path,
) -> tuple[LLMClient | None, LLMCache | None, str, str | None]:
    if _cache_only_enabled():
        cache = LLMCache(cache_dir) if cache_dir.is_dir() else None
        model = os.environ.get("LLM_MODEL", "").strip() or DEFAULT_CACHE_MODEL
        return None, cache, model, None
    try:
        client = LLMClient(LLMConfig.from_env())
    except Exception as exc:  # noqa: BLE001 - report not_run cleanly when unconfigured
        return None, None, "", f"{type(exc).__name__}: {exc}"
    return client, LLMCache(cache_dir), client.config.model, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--sample", type=int, default=12)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--refs", default="", help="JSONL with id/question/reference_answer rows")
    parser.add_argument("--min-confirmed", type=int, default=20)
    parser.add_argument("--include-draft", action="store_true")
    parser.add_argument("--allow-auto-verified", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.data_root)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.refs:
        refs_path = Path(args.refs)
        rows, n_confirmed, n_total = _load_ref_rows(
            refs_path,
            include_draft=args.include_draft,
            allow_auto_verified=args.allow_auto_verified,
        )
        if not args.include_draft and n_confirmed < args.min_confirmed:
            report = {
                "arm": "slot",
                "status": "not_run",
                "reason": f"confirmed reference rows {n_confirmed} < {args.min_confirmed}",
                "refs": str(refs_path),
                "n_confirmed": n_confirmed,
                "n_total": n_total,
                "n_reference": 0,
                "citation_validity": None,
                "metrics": {},
            }
            out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
            print(json.dumps(report, ensure_ascii=False))
            return 0
    else:
        rows = _rows(ROOT / "configs" / "eval-public.yaml")
        references = [row for row in rows if row.get("reference_answer")]
        plain = [row for row in rows if not row.get("reference_answer")]
        keep_refs = references[: max(1, min(3, args.sample // 4))]
        rows = (plain[: args.sample - len(keep_refs)] + keep_refs)[: args.sample]

    client, cache, model_name, client_err = _resolve_judge_client(root / "llm-cache")
    if client_err is not None:
        report = {
            "arm": "slot",
            "status": "not_run",
            "reason": f"judge client unavailable: {client_err}",
            "refs": args.refs or "configs/eval-public.yaml",
            "provenance": "auto_verified" if args.allow_auto_verified else "human_or_instrument",
            "n_reference": 0,
            "citation_validity": None,
            "metrics": {},
        }
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False))
        return 0

    svc = build_service(data_root=root)
    indexed_docs = {chunk.doc_id for chunk in getattr(svc.retriever, "chunks", []) or []}
    scores: dict[str, list[float]] = {
        "faithfulness": [],
        "answer_relevancy": [],
        "context_precision": [],
        "context_recall": [],
    }
    n_reference = 0
    valid_citations = 0
    cache_misses = 0
    per_row: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        question = str(row.get("question") or "")
        result = answer_with_slots(question, svc.retriever)
        if _citations_valid(result, indexed_docs):
            valid_citations += 1
        answer = normalize_answer(result.text, drop_gap=True, question=question)
        contexts = _contexts(svc, result)
        reference = str(row.get("reference_answer") or "")
        has_reference = bool(reference.strip())
        n_reference += int(has_reference)
        row_values: dict[str, Any] = {"id": row.get("id"), "has_reference": has_reference}
        for key, prompt_kind, prompt_sys in (
            ("faithfulness", "faithfulness", FAITHFULNESS),
            ("answer_relevancy", "relevancy", RELEVANCY),
        ):
            values = []
            for variant in range(1, args.repeat + 1):
                value = _judge(
                    client,
                    cache,
                    prompt_kind,
                    prompt_sys,
                    question,
                    answer,
                    contexts,
                    variant=f"v{variant}",
                    model_name=model_name,
                )
                if value is not None:
                    values.append(value)
                elif client is None:
                    cache_misses += 1
            scores[key].extend(values)
            row_values[key] = _stats(values)
        if has_reference:
            for key, prompt_kind, prompt_sys in (
                ("context_precision", "precision", PRECISION),
                ("context_recall", "recall", RECALL),
            ):
                values = []
                for variant in range(1, args.repeat + 1):
                    value = _judge(
                        client,
                        cache,
                        prompt_kind,
                        prompt_sys,
                        question,
                        reference,
                        contexts,
                        variant=f"v{variant}",
                        model_name=model_name,
                    )
                    if value is not None:
                        values.append(value)
                    elif client is None:
                        cache_misses += 1
                scores[key].extend(values)
                row_values[key] = _stats(values)
        per_row.append(row_values)
        print(index, row.get("id"), row_values, flush=True)

    slot_citation_validity = round(valid_citations / len(rows), 4) if rows else None
    c5 = (
        _c5_stats(_measure_llm_arm(svc, rows), indexed_docs)
        if client is not None
        else {
            "llm_attempts": 0,
            "llm_traceable": 0,
            "fallbacks": 0,
            "citation_validity": None,
        }
    )
    variant = _variant_summary(per_row, args.repeat)
    all_empty = all(not values for values in scores.values())
    status = (
        "not_run" if (client is None and all_empty) else ("draft" if args.include_draft else "ok")
    )
    report = {
        "arm": "slot",
        "status": status,
        "reason": (
            f"cache-only mode had 0 hits ({cache_misses} misses)" if status == "not_run" else ""
        ),
        "rows": len(rows),
        "n_reference": n_reference,
        "repeat": args.repeat,
        "cache_only": client is None,
        "cache_misses": cache_misses,
        "citation_validity": slot_citation_validity,
        "slot_citation_validity": slot_citation_validity,
        "llm_citation_validity": c5["citation_validity"],
        "llm_attempts": c5["llm_attempts"],
        "llm_traceable": c5["llm_traceable"],
        "fallbacks": c5["fallbacks"],
        "llm_fallback_reasons": c5.get("llm_fallback_reasons") or {},
        "judge_range_max": variant["judge_range_max"],
        "judge_range_mean": variant["judge_range_mean"],
        "variant_complete_rows": variant["variant_complete_rows"],
        "normalization": "strip labels/question echo; gap lines excluded from judging",
        "metrics": {key: _stats(values) for key, values in scores.items()},
        "per_row": per_row,
        "refs": args.refs or "configs/eval-public.yaml",
        "provenance": "auto_verified" if args.allow_auto_verified else "human_or_instrument",
    }
    report.update({f"ragas_{key}": value["mean"] for key, value in report["metrics"].items()})
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "per_row"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
