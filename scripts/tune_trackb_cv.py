#!/usr/bin/env python3
"""5-fold stratified CV tuner on Track B 150-dev split + isolated bge-large A/B.

Never tunes on the frozen 50-row test split; evaluates the winning CV config
on the 50-row test split exactly once at the end.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.eval_trackb import (  # noqa: E402
    _gold,
    _rows,
    bootstrap_ci,
    load_graded_map,
    row_relevances,
    score_ranking,
    stratified_split,
)
from scs_fkb.retrieve_v2 import build_retriever  # noqa: E402
from scs_fkb.retrieve_v2.doc_rank import rank_documents, score_doc_maxp_ce  # noqa: E402
from scs_fkb.retrieve_v2.rerank import DEFAULT_RERANKER, Reranker  # noqa: E402


def kfold_stratified(
    rows: list[dict[str, Any]],
    *,
    k: int = 5,
    seed: int = 20261123,
) -> list[list[dict[str, Any]]]:
    import random

    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_domain[str(row.get("domain") or "default")].append(row)
    rng = random.Random(seed)
    folds: list[list[dict[str, Any]]] = [[] for _ in range(k)]
    cursor = 0
    for domain in sorted(by_domain):
        bucket = sorted(by_domain[domain], key=lambda item: str(item.get("id") or ""))
        rng.shuffle(bucket)
        for item in bucket:
            folds[cursor % k].append(item)
            cursor += 1
    return folds


def eval_config_on_rows(
    rows: list[dict[str, Any]],
    hits_by_id: dict[str, list[Any]],
    ce_by_id: dict[str, dict[str, float]],
    documents: dict[str, dict[str, Any]],
    graded_map: dict[str, dict[str, int]],
    indexed: set[str],
    *,
    weights: tuple[float, float, float, float],
    ce_weight: float,
    normalize_fused: bool,
    seed: int = 20261123,
    n_boot: int = 500,
) -> dict[str, Any]:
    hit10: list[float] = []
    mrr: list[float] = []
    ndcg: list[float] = []
    ndcg_first: list[float] = []
    for row in rows:
        row_id = str(row.get("id") or "")
        rels = row_relevances(row, graded_map, indexed)
        if not any(rel >= 2 for rel in rels.values()):
            continue
        ranked = rank_documents(
            str(row["question"]),
            hits_by_id.get(row_id, []),
            documents,
            weights=weights,
            top_k=10,
            ce_scores=ce_by_id.get(row_id),
            ce_weight=ce_weight,
            normalize_fused=normalize_fused,
        )
        docs = [doc_id for doc_id, _ in ranked]
        res = score_ranking(docs, rels)
        hit10.append(res["hit10"])
        mrr.append(res["mrr"])
        ndcg_first.append(res["ndcg_first"])
        if res["has_ideal"] > 0:
            ndcg.append(res["ndcg_all"])

    def mean(vals: list[float]) -> float:
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    return {
        "n": len(hit10),
        "recall_at_10": mean(hit10),
        "mrr_at_10": mean(mrr),
        "ndcg_at_10": mean(ndcg),
        "ndcg_at_10_first_gold": mean(ndcg_first),
        "ci95": {
            "recall_at_10": bootstrap_ci(hit10, n_boot=n_boot, seed=seed),
            "mrr_at_10": bootstrap_ci(mrr, n_boot=n_boot, seed=seed),
            "ndcg_at_10": bootstrap_ci(ndcg, n_boot=n_boot, seed=seed),
        },
    }


def diagnose_dev(
    dev_rows: list[dict[str, Any]],
    hits_by_id: dict[str, list[Any]],
    ce_by_id: dict[str, dict[str, float]],
    documents: dict[str, dict[str, Any]],
    graded_map: dict[str, dict[str, int]],
    indexed: set[str],
    *,
    weights: tuple[float, float, float, float],
    ce_weight: float,
    normalize_fused: bool,
) -> dict[str, Any]:
    """Diagnose misses and oracle-vs-ranked gap strictly on 150-dev without reading test_rows."""
    misses: list[dict[str, Any]] = []
    low_mrr: list[dict[str, Any]] = []
    oracle_hits = 0
    eligible = 0
    for row in dev_rows:
        row_id = str(row.get("id") or "")
        rels = row_relevances(row, graded_map, indexed)
        gold_docs = sorted(doc_id for doc_id, rel in rels.items() if rel >= 2)
        if not gold_docs:
            continue
        eligible += 1
        raw_hits = hits_by_id.get(row_id, [])
        pool_docs: list[str] = []
        for h in raw_hits:
            if h.chunk.doc_id not in pool_docs:
                pool_docs.append(h.chunk.doc_id)
        in_pool = [d for d in gold_docs if d in pool_docs]
        if in_pool:
            oracle_hits += 1
        ranked = rank_documents(
            str(row["question"]),
            raw_hits,
            documents,
            weights=weights,
            top_k=10,
            ce_scores=ce_by_id.get(row_id),
            ce_weight=ce_weight,
            normalize_fused=normalize_fused,
        )
        top10 = [doc_id for doc_id, _ in ranked]
        res = score_ranking(top10, rels)
        if res["hit10"] < 1.0:
            misses.append(
                {
                    "id": row_id,
                    "gold_docs": gold_docs,
                    "in_pool_rank": {d: pool_docs.index(d) + 1 for d in in_pool},
                    "top5": top10[:5],
                }
            )
        elif res["mrr"] < 0.5:
            low_mrr.append({"id": row_id, "mrr": res["mrr"], "ndcg": res["ndcg_all"]})
    return {
        "dev_eligible": eligible,
        "oracle_recall_in_depth": round(oracle_hits / eligible, 4) if eligible else 0.0,
        "miss_count": len(misses),
        "low_mrr_count": len(low_mrr),
        "misses": misses,
        "low_mrr": low_mrr[:20],
    }


def cv_search(
    dev_rows: list[dict[str, Any]],
    hits_by_id: dict[str, list[Any]],
    ce_by_id: dict[str, dict[str, float]],
    documents: dict[str, dict[str, Any]],
    graded_map: dict[str, dict[str, int]],
    indexed: set[str],
    *,
    seed: int = 20261123,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    folds = kfold_stratified(dev_rows, k=5, seed=seed)
    weight_grid = [
        (0.6, 0.0, 0.2, 0.2),
        (0.6, 0.15, 0.15, 0.1),
        (0.7, 0.1, 0.1, 0.1),
        (0.5, 0.15, 0.2, 0.15),
    ]
    ce_grid = [0.0, 0.15, 0.3, 0.45, 0.6]
    results: list[dict[str, Any]] = []
    for norm in (False, True):
        for w in weight_grid:
            for ce_w in ce_grid:
                if not norm and ce_w > 0:
                    # Unnormalized RRF scores (~0.01-0.08) mismatch [0,1] CE prob; still allow 0.0
                    continue
                fold_metrics = [
                    eval_config_on_rows(
                        fold,
                        hits_by_id,
                        ce_by_id,
                        documents,
                        graded_map,
                        indexed,
                        weights=w,
                        ce_weight=ce_w,
                        normalize_fused=norm,
                        seed=seed,
                        n_boot=200,
                    )
                    for fold in folds
                ]
                mean_r10 = round(sum(m["recall_at_10"] for m in fold_metrics) / 5, 4)
                mean_mrr = round(sum(m["mrr_at_10"] for m in fold_metrics) / 5, 4)
                mean_ndcg = round(sum(m["ndcg_at_10"] for m in fold_metrics) / 5, 4)
                results.append(
                    {
                        "normalize_fused": norm,
                        "weights": list(w),
                        "ce_weight": ce_w,
                        "cv_recall_at_10": mean_r10,
                        "cv_mrr_at_10": mean_mrr,
                        "cv_ndcg_at_10": mean_ndcg,
                    }
                )
    results.sort(
        key=lambda item: (
            -item["cv_ndcg_at_10"],
            -item["cv_recall_at_10"],
            -item["cv_mrr_at_10"],
        )
    )
    return results[0], results[:10]


def _prepare_isolated_bge_large(data_root: Path, iso_root: Path) -> Path:
    iso_root.mkdir(parents=True, exist_ok=True)
    for sub in ("embeddings", "eval", "llm-cache"):
        src = data_root / sub
        dst = iso_root / sub
        if src.exists() and not dst.exists():
            dst.symlink_to(src)
    v2_dir = iso_root / "v2"
    v2_dir.mkdir(exist_ok=True)
    proc_src = data_root / "v2" / "processed"
    proc_dst = v2_dir / "processed"
    if proc_src.exists() and not proc_dst.exists():
        proc_dst.symlink_to(proc_src)
    return iso_root


class _TransformersBgeEncoder:
    """Offline CLS-pooled Transformers encoder fallback when sentence_transformers is absent."""

    def __init__(self, model_dir: Path, *, device: str = "cuda") -> None:
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.model_id = "BAAI/bge-large-zh-v1.5"
        self.dim = 1024
        self.device = device
        self._torch = torch
        self._tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        self._model = AutoModel.from_pretrained(str(model_dir), local_files_only=True).to(device)
        if device == "cuda":
            self._model = self._model.half()
        self._model.eval()

    def _encode(self, texts: list[str]) -> list[list[float]]:
        torch = self._torch
        out: list[list[float]] = []
        with torch.no_grad():
            for start in range(0, len(texts), 32):
                batch = texts[start : start + 32]
                inputs = self._tokenizer(
                    batch, padding=True, truncation=True, max_length=512, return_tensors="pt"
                ).to(self.device)
                hidden = self._model(**inputs).last_hidden_state[:, 0]
                normed = torch.nn.functional.normalize(hidden, p=2, dim=1)
                out.extend(normed.float().cpu().tolist())
        return out

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return self._encode(list(texts))

    def embed_query(self, text: str) -> list[float]:
        prefix = "为这个句子生成表示以用于检索相关文章："
        return self._encode([f"{prefix}{text}"])[0]


def _run_bge_large_ab(
    data_root: Path,
    run_root: Path,
    base_retriever: Any,
    dev_rows: list[dict[str, Any]],
    test_rows: list[dict[str, Any]],
    documents: dict[str, dict[str, Any]],
    graded_map: dict[str, dict[str, int]],
    *,
    best_cfg: dict[str, Any],
    seed: int,
) -> dict[str, Any]:
    from scs_fkb.index_v2 import build_index_v2, open_index
    from scs_fkb.index_v2.embedding import build_encoder
    from scs_fkb.retrieve_v2.search import HybridRetriever

    iso_root = _prepare_isolated_bge_large(data_root, run_root / "bge-large-iso")
    device = "cuda" if __import__("torch").cuda.is_available() else "cpu"
    model_dir = data_root / "embeddings" / "models" / "bge-large-zh-v1.5"
    try:
        encoder: Any = build_encoder(
            "BAAI/bge-large-zh-v1.5",
            cache_dir=str(data_root / "embeddings" / "models"),
            device=device,
        )
    except ImportError:
        encoder = _TransformersBgeEncoder(model_dir, device=device)

    build_res = build_index_v2(iso_root, encoder)
    dense_index = open_index(iso_root, encoder)
    retriever = HybridRetriever(
        base_retriever.chunks,
        base_retriever.bm25,
        dense_index=dense_index,
        encoder=encoder,
        lexicon=base_retriever.lexicon,
        priorities=base_retriever.priorities,
        doc_types=base_retriever.doc_types,
        rewrite_fn=base_retriever.rewrite_fn,
        depth=50,
        bm25_weight=1.0,
        dense_weight=1.0,
    )
    indexed = {chunk.doc_id for chunk in retriever.chunks}
    hits_by_id = {
        str(r["id"]): retriever.search_fused(str(r["question"]), top_k=50, rerank=False)
        for r in dev_rows + test_rows
    }
    dev_res = eval_config_on_rows(
        dev_rows,
        hits_by_id,
        {},
        documents,
        graded_map,
        indexed,
        weights=tuple(best_cfg["weights"]),
        ce_weight=0.0,
        normalize_fused=bool(best_cfg["normalize_fused"]),
        seed=seed,
    )
    test_res = eval_config_on_rows(
        test_rows,
        hits_by_id,
        {},
        documents,
        graded_map,
        indexed,
        weights=tuple(best_cfg["weights"]),
        ce_weight=0.0,
        normalize_fused=bool(best_cfg["normalize_fused"]),
        seed=seed,
        n_boot=2000,
    )
    return {
        "model": "BAAI/bge-large-zh-v1.5",
        "device": device,
        "isolated_index_version": build_res.index_version,
        "dev": dev_res,
        "test_once": test_res,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--run-root", default=os.environ.get("SCS_FKB_RUN_ROOT"))
    parser.add_argument("--seed", type=int, default=20261123)
    parser.add_argument("--depth", type=int, default=50)
    parser.add_argument("--diagnose-dev", action="store_true")
    parser.add_argument("--with-bge-large", action="store_true")
    parser.add_argument("--cleanup-iso", action="store_true")
    args = parser.parse_args(argv)
    if not args.data_root or not args.run_root:
        print("error: --data-root and --run-root are required", file=sys.stderr)
        return 2
    data_root = Path(args.data_root).expanduser().resolve()
    run_root = Path(args.run_root).expanduser().resolve()
    run_root.mkdir(parents=True, exist_ok=True)

    ds_dir = data_root / "eval" / "industry"
    rows = [
        r
        for r in _rows(ds_dir / "retrieval.jsonl")
        if r.get("status", "frozen") == "frozen" and _gold(r)
    ]
    graded_map = load_graded_map(ds_dir / "retrieval-graded.jsonl")
    documents = {r["doc_id"]: r for r in _rows(data_root / "v2" / "processed" / "documents.jsonl")}

    retriever = build_retriever(data_root, reranker=False)
    retriever.depth = args.depth
    retriever.bm25_weight = 1.0
    retriever.dense_weight = 1.0
    indexed = {chunk.doc_id for chunk in retriever.chunks}
    dev_rows, test_rows = stratified_split(rows, test_size=50, seed=args.seed)

    eval_rows = dev_rows if args.diagnose_dev else dev_rows + test_rows
    top_k = max(50, int(args.depth))
    hits_by_id = {
        str(r["id"]): retriever.search_fused(str(r["question"]), top_k=top_k, rerank=False)
        for r in eval_rows
    }

    ce_cache_path = run_root / "trackb_maxp_ce_cache.json"
    if ce_cache_path.is_file():
        ce_by_id = json.loads(ce_cache_path.read_text(encoding="utf-8"))
    else:
        reranker = Reranker(
            DEFAULT_RERANKER,
            cache_dir=str(data_root / "embeddings" / "models"),
            max_candidates=10,
            max_chars=240,
        )
        ce_by_id = {
            str(r["id"]): score_doc_maxp_ce(
                str(r["question"]),
                hits_by_id[str(r["id"])],
                reranker,
                top_docs=15,
                chunks_per_doc=1,
            )
            for r in eval_rows
        }
        ce_cache_path.write_text(json.dumps(ce_by_id, ensure_ascii=False), encoding="utf-8")

    if args.diagnose_dev:
        diag = diagnose_dev(
            dev_rows,
            hits_by_id,
            ce_by_id,
            documents,
            graded_map,
            indexed,
            weights=(0.6, 0.15, 0.15, 0.1),
            ce_weight=0.55,
            normalize_fused=True,
        )
        (run_root / "dev-diagnosis.json").write_text(
            json.dumps(diag, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(diag, ensure_ascii=False, indent=2))
        return 0

    best_cfg, top10 = cv_search(
        dev_rows, hits_by_id, ce_by_id, documents, graded_map, indexed, seed=args.seed
    )
    baseline_test = eval_config_on_rows(
        test_rows,
        hits_by_id,
        {},
        documents,
        graded_map,
        indexed,
        weights=(0.6, 0.0, 0.2, 0.2),
        ce_weight=0.0,
        normalize_fused=False,
        seed=args.seed,
        n_boot=2000,
    )
    tuned_test = eval_config_on_rows(
        test_rows,
        hits_by_id,
        ce_by_id,
        documents,
        graded_map,
        indexed,
        weights=tuple(best_cfg["weights"]),
        ce_weight=float(best_cfg["ce_weight"]),
        normalize_fused=bool(best_cfg["normalize_fused"]),
        seed=args.seed,
        n_boot=2000,
    )
    tuned_full = eval_config_on_rows(
        eval_rows,
        hits_by_id,
        ce_by_id,
        documents,
        graded_map,
        indexed,
        weights=tuple(best_cfg["weights"]),
        ce_weight=float(best_cfg["ce_weight"]),
        normalize_fused=bool(best_cfg["normalize_fused"]),
        seed=args.seed,
        n_boot=2000,
    )

    bge_large_report = None
    if args.with_bge_large:
        bge_large_report = _run_bge_large_ab(
            data_root,
            run_root,
            retriever,
            dev_rows,
            test_rows,
            documents,
            graded_map,
            best_cfg=best_cfg,
            seed=args.seed,
        )
        if args.cleanup_iso:
            shutil.rmtree(run_root / "bge-large-iso", ignore_errors=True)

    summary = {
        "seed": args.seed,
        "depth": args.depth,
        "dev_rows": len(dev_rows),
        "test_rows": len(test_rows),
        "best_cv": best_cfg,
        "top10_cv": top10,
        "baseline_test_50": baseline_test,
        "tuned_test_50_once": tuned_test,
        "tuned_full_200": tuned_full,
        "bge_large_ab": bge_large_report,
    }
    (run_root / "tune-cv-report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
