#!/usr/bin/env python3
"""Track B retrieval evaluation aligned with acceptance-standard-v2.

Evaluates the 200 frozen industry retrieval rows with optional graded
relevance (0-3) from ``retrieval-graded.jsonl``, stratified 150/50 split,
2,000x bootstrap 95% CI, and the five-tier ablation (bm25 -> dense -> rrf
-> ce -> ltr/doc_rank). No network calls and no register writes.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2 import build_retriever  # noqa: E402
from scs_fkb.retrieve_v2.doc_rank import DEFAULT_WEIGHTS, rank_documents, score_doc_maxp_ce  # noqa: E402
from scs_fkb.retrieve_v2.rerank import DEFAULT_RERANKER, Reranker  # noqa: E402


def _rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise SystemExit(f"missing Track B rows: {path}")
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _gold(row: dict[str, Any]) -> set[str]:
    return {str(item.get("doc_id")) for item in row.get("gold_docs") or [] if item.get("doc_id")}


def load_graded_map(path: Path | None) -> dict[str, dict[str, int]]:
    if path is None or not path.is_file():
        return {}
    mapping: dict[str, dict[str, int]] = defaultdict(dict)
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        row_id = str(item.get("id") or "")
        doc_id = str(item.get("doc_id") or "")
        if not row_id or not doc_id:
            continue
        try:
            rel = max(0, min(3, int(item.get("relevance"))))
        except (TypeError, ValueError):
            continue
        mapping[row_id][doc_id] = rel
    return dict(mapping)


def row_relevances(
    row: dict[str, Any],
    graded_map: dict[str, dict[str, int]],
    indexed: set[str] | None = None,
) -> dict[str, int]:
    rels: dict[str, int] = {doc_id: 3 for doc_id in _gold(row)}
    row_id = str(row.get("id") or "")
    for doc_id, rel in (graded_map.get(row_id) or {}).items():
        rels[doc_id] = rel
    if indexed is not None:
        return {doc_id: rel for doc_id, rel in rels.items() if doc_id in indexed}
    return rels


def stratified_split(
    rows: list[dict[str, Any]],
    *,
    test_size: int = 50,
    seed: int = 20261123,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not rows:
        return [], []
    target_test = min(test_size, max(1, round(len(rows) * 0.25))) if len(rows) >= 4 else 0
    if len(rows) == 200 and test_size == 50:
        target_test = 50
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_domain[str(row.get("domain") or "default")].append(row)
    rng = random.Random(seed)
    quotas: list[tuple[str, int, float]] = []
    assigned = 0
    for domain in sorted(by_domain):
        bucket = sorted(by_domain[domain], key=lambda item: str(item.get("id") or ""))
        rng.shuffle(bucket)
        by_domain[domain] = bucket
        exact = len(bucket) * target_test / len(rows) if target_test else 0.0
        base = int(math.floor(exact))
        quotas.append((domain, base, exact - base))
        assigned += base
    remainder = target_test - assigned
    quotas.sort(key=lambda item: (-item[2], item[0]))
    test_counts = {domain: base for domain, base, _ in quotas}
    for domain, _base, _frac in quotas[: max(0, remainder)]:
        test_counts[domain] += 1
    dev: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    for domain in sorted(by_domain):
        bucket = by_domain[domain]
        cut = test_counts.get(domain, 0)
        test.extend(bucket[:cut])
        dev.extend(bucket[cut:])
    return dev, test


def bootstrap_ci(
    values: list[float],
    *,
    n_boot: int = 2000,
    seed: int = 20261123,
) -> list[float] | None:
    if not values:
        return None
    rng = random.Random(seed)
    n = len(values)
    means = sorted(
        sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(max(1, n_boot))
    )
    low = means[int(0.025 * (len(means) - 1))]
    high = means[int(0.975 * (len(means) - 1))]
    return [round(low, 4), round(high, 4)]


def score_ranking(docs: list[str], rels: dict[str, int]) -> dict[str, float]:
    relevant = {doc_id for doc_id, rel in rels.items() if rel >= 2}
    hit5 = 1.0 if any(doc in relevant for doc in docs[:5]) else 0.0
    hit10 = 1.0 if any(doc in relevant for doc in docs[:10]) else 0.0
    rank10 = next((idx for idx, doc in enumerate(docs[:10], start=1) if doc in relevant), None)
    mrr = (1.0 / rank10) if rank10 else 0.0
    first_rel = next((rel for doc, rel in ((d, rels.get(d, 0)) for d in docs[:10]) if rel >= 2), 0)
    ndcg_first = (
        ((2**first_rel - 1) / math.log2(rank10 + 1)) / (2**3 - 1)
        if rank10 and first_rel > 0
        else 0.0
    )
    dcg = sum(
        ((2 ** rels.get(doc, 0)) - 1) / math.log2(idx + 1)
        for idx, doc in enumerate(docs[:10], start=1)
        if rels.get(doc, 0) > 0
    )
    ideal_rels = sorted((rel for rel in rels.values() if rel > 0), reverse=True)[:10]
    idcg = sum(((2**rel) - 1) / math.log2(idx + 1) for idx, rel in enumerate(ideal_rels, start=1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0
    return {
        "hit5": hit5,
        "hit10": hit10,
        "mrr": mrr,
        "ndcg_first": ndcg_first,
        "ndcg_all": ndcg,
        "has_ideal": 1.0 if idcg > 0 else 0.0,
    }


def _rank_from_hits(
    question: str,
    hits: list[Any],
    *,
    doc_rerank: bool = False,
    documents: dict[str, dict[str, Any]] | None = None,
    doc_weights: tuple[float, ...] = DEFAULT_WEIGHTS,
    ce_scores: dict[str, float] | None = None,
    ce_weight: float = 0.0,
    normalize_fused: bool = False,
) -> list[str]:
    if doc_rerank:
        ranked = rank_documents(
            question,
            hits,
            documents,
            weights=doc_weights,
            top_k=10,
            ce_scores=ce_scores,
            ce_weight=ce_weight,
            normalize_fused=normalize_fused,
        )
        return [doc_id for doc_id, _score in ranked]
    scores: dict[str, float] = {}
    for hit in hits:
        scores[hit.chunk.doc_id] = scores.get(hit.chunk.doc_id, 0.0) + float(hit.score)
    return [doc_id for doc_id, _score in sorted(scores.items(), key=lambda item: -item[1])[:10]]


def _environment() -> dict[str, Any]:
    """Record the timing host; an absent GPU probe is reported as an empty string."""
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        gpu = "; ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    except Exception:  # noqa: BLE001 - optional hardware probe
        gpu = ""
    return {"python": sys.version.split()[0], "gpu": gpu}


def _warmup(
    retriever: Any, rows: list[dict[str, Any]], profile: dict[str, Any], count: int = 5
) -> None:
    """Warm the GPU/encoder before timed passes (standard v2 section 4.6)."""
    retriever.depth = int(profile["depth"])
    for row in rows[:count]:
        try:
            retriever.search_fused(
                str(row["question"]), top_k=max(50, int(profile["depth"])), rerank=False
            )
        except Exception:  # noqa: BLE001 - warmup must never fail the run
            return


def _aggregate_scores(
    rows: list[dict[str, Any]],
    frozen_count: int,
    graded: dict[str, dict[str, int]],
    indexed: set[str],
    rankings: dict[str, list[str]],
    latencies: list[float],
    *,
    seed: int,
    n_boot: int,
) -> dict[str, Any]:
    hit5_list: list[float] = []
    hit10_list: list[float] = []
    mrr_list: list[float] = []
    ndcg_first_list: list[float] = []
    ndcg_all_list: list[float] = []
    for row in rows:
        row_id = str(row.get("id") or "")
        rels = row_relevances(row, graded, indexed)
        row_scores = score_ranking(rankings.get(row_id, []), rels)
        hit5_list.append(row_scores["hit5"])
        hit10_list.append(row_scores["hit10"])
        mrr_list.append(row_scores["mrr"])
        ndcg_first_list.append(row_scores["ndcg_first"])
        if row_scores["has_ideal"] > 0:
            ndcg_all_list.append(row_scores["ndcg_all"])

    count = len(rows)
    sorted_lat = sorted(latencies)

    def mean(vals: list[float]) -> float | None:
        return round(sum(vals) / len(vals), 4) if vals else None

    return {
        "rows": frozen_count,
        "reachable": count,
        "graded_queries": sum(1 for row in rows if str(row.get("id") or "") in graded),
        "recall_at_5": mean(hit5_list),
        "recall_at_10": mean(hit10_list),
        "mrr_at_10": mean(mrr_list),
        "ndcg_at_10": mean(ndcg_all_list),
        "ndcg_at_10_first_gold": mean(ndcg_first_list),
        "ndcg_at_10_all_gold": mean(ndcg_all_list),
        "oracle_recall_at_10": round(count / frozen_count, 4) if frozen_count else None,
        "oracle_ndcg_at_10": 1.0 if ndcg_all_list else None,
        "ci95": {
            "recall_at_10": bootstrap_ci(hit10_list, n_boot=n_boot, seed=seed),
            "mrr_at_10": bootstrap_ci(mrr_list, n_boot=n_boot, seed=seed),
            "ndcg_at_10": bootstrap_ci(ndcg_all_list, n_boot=n_boot, seed=seed),
        },
        "p50_ms": round(sorted_lat[len(sorted_lat) // 2], 1) if sorted_lat else None,
        "p95_ms": (
            round(sorted_lat[min(len(sorted_lat) - 1, int(len(sorted_lat) * 0.95))], 1)
            if sorted_lat
            else None
        ),
    }


def _collect_hits(
    retriever: Any,
    rows: list[dict[str, Any]],
    profile: dict[str, Any],
    *,
    mode: str = "rrf",
    cached_rrf: dict[str, tuple[list[Any], float]] | None = None,
) -> tuple[dict[str, list[Any]], list[float]]:
    retriever.depth = int(profile["depth"])
    retriever.bm25_weight = float(profile["bm25_weight"])
    retriever.dense_weight = float(profile["dense_weight"])
    hits_by_id: dict[str, list[Any]] = {}
    latencies: list[float] = []
    for row in rows:
        row_id = str(row.get("id") or "")
        question = str(row["question"])
        if cached_rrf is not None and row_id in cached_rrf and mode in {"rrf", "ltr"}:
            hits, elapsed = cached_rrf[row_id]
        elif mode == "ce" and cached_rrf is not None and row_id in cached_rrf:
            base_hits, base_ms = cached_rrf[row_id]
            started = time.perf_counter()
            hits = retriever.reranker.rerank(question, base_hits, top_k=50)
            elapsed = base_ms + (time.perf_counter() - started) * 1000
        else:
            started = time.perf_counter()
            if mode == "bm25":
                hits = retriever.bm25.search(question, top_k=50, sensitivity_ceiling="public")
            elif mode == "dense":
                hits = retriever._dense_hits(question, "public", depth=50)
            else:
                hits = retriever.search_fused(
                    question, top_k=max(50, int(profile["depth"])), rerank=False
                )
            elapsed = (time.perf_counter() - started) * 1000
            if cached_rrf is not None and mode == "rrf":
                cached_rrf[row_id] = (hits, elapsed)
        hits_by_id[row_id] = hits
        latencies.append(elapsed)
    return hits_by_id, latencies


def _measure(
    retriever: Any,
    rows: list[dict[str, Any]],
    profile: dict[str, Any],
    documents: dict[str, dict[str, Any]] | None = None,
    *,
    graded_map: dict[str, dict[str, int]] | None = None,
    mode: str = "rrf",
    seed: int = 20261123,
    n_boot: int = 2000,
    cached_rrf: dict[str, tuple[list[Any], float]] | None = None,
    latency_repeats: int = 1,
    subset_rows: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    indexed = {chunk.doc_id for chunk in getattr(retriever, "chunks", []) or []}
    frozen_rows = [row for row in rows if row.get("status", "frozen") == "frozen" and _gold(row)]
    graded = graded_map or {}
    reachable = [
        row
        for row in frozen_rows
        if any(rel >= 2 for rel in row_relevances(row, graded, indexed).values())
    ]
    hits_by_id, latencies = _collect_hits(
        retriever, reachable, profile, mode=mode, cached_rrf=cached_rrf
    )
    if latency_repeats > 1 and reachable:
        # Standard v2 section 4.6: report the median over timed passes, not one pass.
        passes = [latencies]
        for _ in range(latency_repeats - 1):
            _, extra = _collect_hits(retriever, reachable, profile, mode=mode, cached_rrf=None)
            passes.append(extra)
        latencies = [statistics.median(values) for values in zip(*passes, strict=True)]
    doc_rerank = bool(profile.get("doc_rerank")) or mode == "ltr"
    doc_weights = tuple(profile.get("doc_weights") or DEFAULT_WEIGHTS)
    ce_weight = float(profile.get("ce_weight") or 0.0)
    normalize_fused = bool(profile.get("normalize_fused"))
    ce_top_docs = int(profile.get("ce_top_docs") or 15)
    ce_chunks = int(profile.get("ce_chunks_per_doc") or 1)
    rankings: dict[str, list[str]] = {}
    for row in reachable:
        row_id = str(row.get("id") or "")
        question = str(row["question"])
        row_hits = hits_by_id[row_id]
        ce_scores = (
            score_doc_maxp_ce(
                question,
                row_hits,
                getattr(retriever, "reranker", None),
                top_docs=ce_top_docs,
                chunks_per_doc=ce_chunks,
            )
            if (doc_rerank and ce_weight > 0.0)
            else None
        )
        rankings[row_id] = _rank_from_hits(
            question,
            row_hits,
            doc_rerank=doc_rerank,
            documents=documents,
            doc_weights=doc_weights,
            ce_scores=ce_scores,
            ce_weight=ce_weight,
            normalize_fused=normalize_fused,
        )
    full = _aggregate_scores(
        reachable,
        len(frozen_rows),
        graded,
        indexed,
        rankings,
        latencies,
        seed=seed,
        n_boot=n_boot,
    )
    subset_result = None
    if subset_rows is not None:
        subset_ids = {str(r.get("id") or "") for r in subset_rows}
        sub_reach = [row for row in reachable if str(row.get("id") or "") in subset_ids]
        sub_lats = [
            lat
            for row, lat in zip(reachable, latencies, strict=True)
            if str(row.get("id") or "") in subset_ids
        ]
        subset_result = _aggregate_scores(
            sub_reach,
            len(subset_rows),
            graded,
            indexed,
            rankings,
            sub_lats,
            seed=seed,
            n_boot=n_boot,
        )
    return full, subset_result


def _run_ablation(
    retriever: Any,
    root: Path,
    rows: list[dict[str, Any]],
    base_profile: dict[str, Any],
    documents: dict[str, dict[str, Any]],
    *,
    graded_map: dict[str, dict[str, int]],
    seed: int,
    n_boot: int,
    cached_rrf: dict[str, tuple[list[Any], float]],
) -> dict[str, Any]:
    ablation: dict[str, Any] = {}
    for tier in ("bm25", "dense", "rrf", "ce", "ltr"):
        if tier == "ce" and retriever.reranker is None:
            try:
                reranker = Reranker(
                    DEFAULT_RERANKER,
                    cache_dir=str(root / "embeddings" / "models"),
                    max_candidates=10,
                )
                reranker.score_pairs("测试", ["测试"])
                retriever.reranker = reranker
            except Exception as exc:  # noqa: BLE001 - offline CE fallback
                ablation["ce"] = {"status": "not_run", "reason": f"{type(exc).__name__}: {exc}"}
                continue
        tier_metrics, _ = _measure(
            retriever,
            rows,
            base_profile,
            documents,
            graded_map=graded_map,
            mode=tier,
            seed=seed,
            n_boot=n_boot,
            cached_rrf=cached_rrf,
        )
        ablation[tier] = tier_metrics
    return ablation


def _needs_reranker(names: list[str], profiles: dict[str, Any]) -> bool:
    """A profile with a positive CE weight cannot be measured without a reranker."""
    return any(float((profiles.get(name) or {}).get("ce_weight") or 0.0) > 0.0 for name in names)


def main(argv: list[str] | None = None) -> int:
    from scs_fkb.resources import peak_rss_mb
    from scs_fkb.resources import start as start_resources

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--config", default="configs/eval-trackb.yaml")
    parser.add_argument("--graded", default="")
    parser.add_argument("--run-root", default=os.environ.get("SCS_FKB_RUN_ROOT"))
    parser.add_argument("--profile", action="append", default=[])
    parser.add_argument("--seed", type=int, default=20261123)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument(
        "--latency-repeats",
        type=int,
        default=1,
        help="timed retrieval passes per query; acceptance uses 3 and reports the median",
    )
    parser.add_argument("--ablation", action="store_true")
    parser.add_argument(
        "--force",
        action="store_true",
        help="run even when the shared host is above its load or memory guardrail",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    try:
        resources = start_resources("eval-trackb", force=args.force)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    root = Path(args.data_root).expanduser().resolve()
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    dataset = config.get("dataset") or {}
    ds_dir = root / str(dataset.get("dir") or "eval/industry")
    rows = _rows(ds_dir / str(dataset.get("file") or "retrieval.jsonl"))
    graded_path = Path(args.graded) if args.graded else (ds_dir / "retrieval-graded.jsonl")
    graded_map = load_graded_map(graded_path)
    profiles = config.get("profiles") or {}
    selected = args.profile or list(profiles)
    unknown = [name for name in selected if name not in profiles]
    if unknown:
        print(f"error: unknown profiles: {unknown}", file=sys.stderr)
        return 2
    retriever = build_retriever(root, reranker=_needs_reranker(selected, profiles))
    documents = {row["doc_id"]: row for row in _rows(root / "v2" / "processed" / "documents.jsonl")}
    frozen = [row for row in rows if row.get("status", "frozen") == "frozen" and _gold(row)]
    dev_rows, test_rows = stratified_split(frozen, test_size=50, seed=args.seed)
    primary_name = selected[0]
    primary_profile = profiles[primary_name]
    if args.latency_repeats < 1:
        print("error: --latency-repeats must be >= 1", file=sys.stderr)
        return 2
    if args.latency_repeats > 1:
        _warmup(retriever, frozen, primary_profile)

    cached_rrf: dict[str, tuple[list[Any], float]] = {}
    profile_reports: dict[str, Any] = {}
    test_report: dict[str, Any] | None = None
    for name in selected:
        prof = profiles[name]
        can_reuse = (
            prof.get("depth") == primary_profile.get("depth")
            and prof.get("bm25_weight") == primary_profile.get("bm25_weight")
            and prof.get("dense_weight") == primary_profile.get("dense_weight")
        )
        cache_dict = cached_rrf if can_reuse else None
        full, sub = _measure(
            retriever,
            frozen,
            prof,
            documents,
            graded_map=graded_map,
            mode="rrf",
            seed=args.seed,
            n_boot=args.bootstrap,
            cached_rrf=cache_dict,
            latency_repeats=args.latency_repeats,
            subset_rows=test_rows if name == primary_name else None,
        )
        profile_reports[name] = full
        if name == primary_name:
            test_report = sub

    report: dict[str, Any] = {
        "dataset": str(dataset.get("dir") or "eval/industry"),
        "graded_file": str(graded_path) if graded_path.is_file() else "",
        "graded_entries": sum(len(items) for items in graded_map.values()),
        "target_recall_at_10": dataset.get("target_recall_at_10"),
        "split": {"seed": args.seed, "dev_rows": len(dev_rows), "test_rows": len(test_rows)},
        "environment": _environment(),
        "latency_repeats": args.latency_repeats,
        "profiles": profile_reports,
        "test_split": test_report,
    }
    if args.ablation:
        ablation_profile = dict(profiles.get("deep_rerank") or primary_profile)
        same_base = (
            ablation_profile.get("depth") == primary_profile.get("depth")
            and ablation_profile.get("bm25_weight") == primary_profile.get("bm25_weight")
            and ablation_profile.get("dense_weight") == primary_profile.get("dense_weight")
        )
        report["ablation"] = _run_ablation(
            retriever,
            root,
            frozen,
            ablation_profile,
            documents,
            graded_map=graded_map,
            seed=args.seed,
            n_boot=args.bootstrap,
            cached_rrf=cached_rrf if same_base else {},
        )
    report["resources"] = {**resources, "peak_rss_mb": peak_rss_mb()}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.run_root:
        directory = Path(args.run_root).expanduser().resolve() / "P26-PHASE4"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "trackb-profiles.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        lines = ["# Track B retrieval profiles", ""]
        for name, values in report["profiles"].items():
            lines += [
                f"## {name}",
                "",
                f"- recall@5: {values['recall_at_5']}",
                f"- recall@10: {values['recall_at_10']} (CI95: {values['ci95']['recall_at_10']})",
                f"- MRR@10: {values['mrr_at_10']} (CI95: {values['ci95']['mrr_at_10']})",
                f"- nDCG@10 (graded): {values['ndcg_at_10']} "
                f"(CI95: {values['ci95']['ndcg_at_10']})",
                f"- p50/p95: {values['p50_ms']}/{values['p95_ms']} ms",
                "",
            ]
        (directory / "trackb-profiles.md").write_text("\n".join(lines), encoding="utf-8")
        print(f"report: {directory / 'trackb-profiles.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
