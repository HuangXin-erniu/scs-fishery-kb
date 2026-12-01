#!/usr/bin/env python3
"""Automated technical verification for Stage 2/3 evaluation assets.

Replaces manual worksheet review with reproducible, auditable multi-signal
technical checks while strictly preserving honest provenance:
every automated output is tagged ``reviewer_type="automated"`` and
``review_status="auto_verified"`` (never ``human``).
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.eval_accept.docmap import load_docmap  # noqa: E402
from scs_fkb.registry import load_registry  # noqa: E402
from scs_fkb.retrieve_v2.rerank import DEFAULT_RERANKER, Reranker  # noqa: E402
from scs_fkb.text import tokenize  # noqa: E402

PROVENANCE_TAG = "multi_signal_auto_v1"
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")
_PROVINCES = ("广东", "广西", "海南", "福建", "浙江", "江苏", "山东", "辽宁", "河北", "天津")
_STOPWORDS = {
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


def _sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-min(value, 60.0)))
    exp_v = math.exp(max(value, -60.0))
    return exp_v / (1.0 + exp_v)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _term_coverage(question: str, text: str) -> float:
    wanted = [tok for tok in tokenize(question) if tok not in _STOPWORDS and len(tok) > 1]
    if not wanted:
        return 1.0
    seen = set(tokenize(text))
    return sum(1 for tok in wanted if tok in seen) / len(wanted)


def _select_matched_chunks(
    q_tokens: set[str],
    indexed_chunks: list[tuple[dict[str, Any], set[str]]],
    limit: int = 2,
    semantic_ranks: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    if not indexed_chunks:
        return []
    ranks = semantic_ranks or {}
    ranked = sorted(
        indexed_chunks,
        key=lambda pair: (
            -ranks.get(str(pair[0].get("chunk_id") or ""), 0.0),
            -len(q_tokens & pair[1]),
            int(pair[0].get("chunk_index") or 0),
        ),
    )
    return [pair[0] for pair in ranked[:limit]]


def _anchor_score(
    question: str,
    locations: list[str],
    matched_chunks: list[dict[str, Any]],
) -> float:
    merged = " ".join(f"{c.get('section', '')} {c.get('text', '')}" for c in matched_chunks)
    term_cov = _term_coverage(question, merged)
    q_nums = set(_NUM_RE.findall(question))
    if q_nums:
        m_nums = set(_NUM_RE.findall(merged))
        num_cov = len(q_nums & m_nums) / len(q_nums)
    else:
        loc_tokens = [
            tok
            for loc in locations
            for tok in tokenize(loc)
            if tok not in _STOPWORDS and len(tok) > 1
        ]
        if loc_tokens:
            seen = set(tokenize(merged))
            num_cov = sum(1 for tok in loc_tokens if tok in seen) / len(loc_tokens)
        else:
            num_cov = term_cov
    return 0.65 * term_cov + 0.35 * num_cov


def _hierarchy_score(
    question: str,
    doc_id: str,
    gold_doc_ids: list[str],
    registry: dict[str, dict[str, Any]],
) -> float:
    meta = registry.get(doc_id) or {}
    q_provs = {p for p in _PROVINCES if p in question}
    doc_jurisdiction = str(meta.get("jurisdiction") or "")
    doc_title = str(meta.get("title_zh") or meta.get("title") or "")
    if q_provs:
        if any(p in doc_title or p in doc_jurisdiction for p in q_provs):
            return 1.0
        if doc_jurisdiction == "national":
            return 0.65
        if any(p in doc_title for p in _PROVINCES):
            return 0.1
    gold_types = {
        str((registry.get(gid) or {}).get("type") or "") for gid in gold_doc_ids if gid in registry
    }
    if meta.get("type") and str(meta.get("type")) in gold_types:
        return 0.9
    if doc_jurisdiction == "national":
        return 0.7
    return 0.5


def map_multi_signal_grade(
    ce_prob: float,
    anchor: float,
    hier: float,
) -> tuple[int, float]:
    combined = 0.55 * ce_prob + 0.30 * anchor + 0.15 * hier
    if combined >= 0.62 and ce_prob >= 0.50 and anchor >= 0.25:
        return 3, round(combined, 4)
    if combined >= 0.42 and (ce_prob >= 0.25 or anchor >= 0.45):
        return 2, round(combined, 4)
    if combined >= 0.26:
        return 1, round(combined, 4)
    return 0, round(combined, 4)


def _doc_chunk_scores(retriever: Any, question: str) -> dict[str, float]:
    if retriever is None:
        return {}
    hits = retriever.search_fused(question, top_k=80, rerank=False)
    return {str(hit.chunk.chunk_id): float(hit.score) for hit in hits}


def verify_trackb_candidates(
    data_root: Path,
    bundle_dir: Path,
    reranker: Reranker,
    *,
    retriever: Any | None = None,
    registry: dict[str, dict[str, Any]] | None = None,
    calibrate_sample: int = 80,
) -> dict[str, Any]:
    reg = registry if registry is not None else load_registry()
    retrieval_rows = {
        str(r.get("id") or ""): r
        for r in _read_jsonl(data_root / "eval" / "industry" / "retrieval.jsonl")
        if r.get("status", "frozen") == "frozen"
    }
    chunks_tok: dict[str, list[tuple[dict[str, Any], set[str]]]] = defaultdict(list)
    for chunk in _read_jsonl(data_root / "v2" / "processed" / "chunks.jsonl"):
        doc_id = str(chunk.get("doc_id") or "")
        toks = set(tokenize(f"{chunk.get('section', '')} {chunk.get('text', '')}"))
        chunks_tok[doc_id].append((chunk, toks))

    todo_path = bundle_dir / "01-trackb-graded-todo.csv"
    rows = _read_csv(todo_path)
    if not rows:
        return {"candidates": 0, "distribution": {}, "calibration": {}}

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get("id") or "")].append(row)

    matched_cache: dict[tuple[str, str], list[dict[str, Any]]] = {}
    ce_cache: dict[tuple[str, str], float] = {}
    sem_cache: dict[str, dict[str, float]] = {}
    for row_id, items in grouped.items():
        r_meta = retrieval_rows.get(row_id) or {}
        question = str(r_meta.get("question") or items[0].get("question") or "")
        q_tokens = {tok for tok in tokenize(question) if len(tok) > 1}
        sem_ranks = sem_cache.setdefault(row_id, _doc_chunk_scores(retriever, question))
        all_texts: list[str] = []
        slices: list[tuple[str, int, int]] = []
        for item in items:
            doc_id = str(item.get("doc_id") or "")
            matched = _select_matched_chunks(
                q_tokens,
                chunks_tok.get(doc_id, []),
                limit=2,
                semantic_ranks=sem_ranks,
            )
            matched_cache[(row_id, doc_id)] = matched
            snippets = [
                f"{c.get('section', '')}: {str(c.get('text', ''))[:200]}" for c in matched
            ] or [str(item.get("title") or doc_id)]
            start = len(all_texts)
            all_texts.extend(snippets)
            slices.append((doc_id, start, len(all_texts)))
        if all_texts:
            raw_scores = reranker.score_pairs(question, all_texts)
            for doc_id, start, end in slices:
                max_logit = max(raw_scores[start:end]) if end > start else -10.0
                ce_cache[(row_id, doc_id)] = _sigmoid(max_logit)

    dist: Counter[int] = Counter()
    updated_rows: list[dict[str, Any]] = []
    for row in rows:
        row_id = str(row.get("id") or "")
        doc_id = str(row.get("doc_id") or "")
        r_meta = retrieval_rows.get(row_id) or {}
        question = str(r_meta.get("question") or row.get("question") or "")
        locations = [str(x) for x in r_meta.get("gold_locations") or [] if x]
        gold_ids = [
            str(g.get("doc_id") or "") for g in (r_meta.get("gold_docs") or []) if g.get("doc_id")
        ]
        ce_prob = ce_cache.get((row_id, doc_id), 0.0)
        matched = matched_cache.get((row_id, doc_id), [])
        anchor = _anchor_score(question, locations, matched)
        hier = _hierarchy_score(question, doc_id, gold_ids, reg)
        grade, combined = map_multi_signal_grade(ce_prob, anchor, hier)
        dist[grade] += 1
        out = dict(row)
        out["confirmed_rel"] = str(grade)
        out["review_status"] = "auto_verified"
        out["reviewer_type"] = "automated"
        out["provenance"] = PROVENANCE_TAG
        out["note"] = (
            f"auto: ce={ce_prob:.3f}, anchor={anchor:.3f}, hier={hier:.2f}, score={combined:.3f}"
        )
        updated_rows.append(out)

    fieldnames = list(rows[0].keys())
    for col in ("reviewer_type", "provenance"):
        if col not in fieldnames:
            fieldnames.append(col)
    _write_csv(todo_path, fieldnames, updated_rows)

    gold_checked = 0
    gold_ge2 = 0
    gold_scores: list[float] = []
    for row_id in sorted(retrieval_rows)[:calibrate_sample]:
        r_meta = retrieval_rows[row_id]
        question = str(r_meta.get("question") or "")
        q_tokens = {tok for tok in tokenize(question) if len(tok) > 1}
        locations = [str(x) for x in r_meta.get("gold_locations") or [] if x]
        gold_ids = [
            str(g.get("doc_id") or "") for g in (r_meta.get("gold_docs") or []) if g.get("doc_id")
        ]
        sem_ranks = sem_cache.setdefault(row_id, _doc_chunk_scores(retriever, question))
        for doc_id in gold_ids:
            matched = _select_matched_chunks(
                q_tokens,
                chunks_tok.get(doc_id, []),
                limit=3,
                semantic_ranks=sem_ranks,
            )
            if not matched:
                continue
            snippets = [
                f"{c.get('section', '')}: {str(c.get('text', ''))[:220]}" for c in matched[:2]
            ]
            ce_prob = _sigmoid(max(reranker.score_pairs(question, snippets)))
            anchor = _anchor_score(question, locations, matched)
            hier = _hierarchy_score(question, doc_id, gold_ids, reg)
            grade, combined = map_multi_signal_grade(ce_prob, anchor, hier)
            gold_checked += 1
            if grade >= 2:
                gold_ge2 += 1
            gold_scores.append(combined)

    return {
        "candidates": len(updated_rows),
        "distribution": {str(k): v for k, v in sorted(dist.items())},
        "reviewer_type": "automated",
        "review_status": "auto_verified",
        "calibration": {
            "gold_checked": gold_checked,
            "gold_ge2_rate": round(gold_ge2 / gold_checked, 4) if gold_checked else None,
            "gold_mean_score": round(sum(gold_scores) / len(gold_scores), 4)
            if gold_scores
            else None,
        },
    }


def _resolve_docmap(data_root: Path, docmap_path: Path | None) -> dict[str, list[str]]:
    candidates = [
        docmap_path,
        data_root / "eval" / "acceptance-v6" / "doc-map.yaml",
        data_root / "eval" / "acceptance" / "doc-map.yaml",
    ]
    for path in candidates:
        if path is not None and path.is_file():
            dm = load_docmap(path)
            return {sid: list(entry.docs) for sid, entry in dm.entries.items()}
    return {}


def verify_ragas_bundle(
    data_root: Path,
    bundle_dir: Path,
    reranker: Reranker | None = None,
    *,
    docmap_path: Path | None = None,
) -> dict[str, Any]:
    ragas_csv = bundle_dir / "02-ragas-ref-30-review.csv"
    rows = _read_csv(ragas_csv)
    if not rows:
        return {"total": 0, "auto_verified": 0, "needs_attention": 0}

    chunks_by_doc: dict[str, str] = defaultdict(str)
    for chunk in _read_jsonl(data_root / "v2" / "processed" / "chunks.jsonl"):
        doc_id = str(chunk.get("doc_id") or "")
        chunks_by_doc[doc_id] += " " + str(chunk.get("text") or "")

    docmap = _resolve_docmap(data_root, docmap_path)

    verified = 0
    attention: list[str] = []
    updated: list[dict[str, Any]] = []
    for row in rows:
        row_id = str(row.get("id") or "")
        question = str(row.get("question") or "")
        ref_ans = str(
            row.get("revised_reference_answer") or row.get("reference_answer") or ""
        ).strip()
        scs_ids = [s.strip() for s in str(row.get("scs_doc_ids") or "").split(",") if s.strip()]
        slot_preview = str(row.get("slot_answer_preview") or "")
        slot_cites = str(row.get("slot_citations") or "")

        mapped_docs = [d for sid in scs_ids for d in docmap.get(sid, [])]
        indexed_hits = [d for d in mapped_docs if d in chunks_by_doc]
        q_cov = _term_coverage(question, ref_ans)
        ce_sem = (
            _sigmoid(reranker.score_pairs(question, [ref_ans[:260]])[0])
            if reranker is not None and ref_ans
            else q_cov
        )
        ref_nums = set(_NUM_RE.findall(ref_ans))
        corpus_text = " ".join(chunks_by_doc[d] for d in indexed_hits) + " " + slot_preview
        corpus_nums = set(_NUM_RE.findall(corpus_text))
        num_ok = (not ref_nums) or bool(ref_nums & corpus_nums)
        cite_ok = bool(indexed_hits) or bool(slot_cites.strip()) or not scs_ids
        rel_ok = q_cov >= 0.20 or ce_sem >= 0.45

        out = dict(row)
        out["reviewer_type"] = "automated"
        out["provenance"] = PROVENANCE_TAG
        if ref_ans and rel_ok and num_ok and cite_ok:
            out["review_status"] = "auto_verified"
            out["verification_note"] = (
                f"auto_ok: ce_sem={ce_sem:.2f}, q_cov={q_cov:.2f}, "
                f"num_ok={num_ok}, docs={len(indexed_hits)}"
            )
            verified += 1
        else:
            out["review_status"] = "draft"
            out["verification_note"] = (
                f"needs_attention: ce_sem={ce_sem:.2f}, q_cov={q_cov:.2f}, "
                f"num_ok={num_ok}, cite_ok={cite_ok}"
            )
            attention.append(row_id)
        updated.append(out)

    fieldnames = list(rows[0].keys())
    for col in ("reviewer_type", "provenance", "verification_note"):
        if col not in fieldnames:
            fieldnames.append(col)
    _write_csv(ragas_csv, fieldnames, updated)
    return {
        "total": len(updated),
        "auto_verified": verified,
        "needs_attention": len(attention),
        "attention_ids": attention,
        "reviewer_type": "automated",
    }


def verify_fusion_bundle(bundle_dir: Path) -> dict[str, Any]:
    fusion_csv = bundle_dir / "03-fusion-probes-review.csv"
    rows = _read_csv(fusion_csv)
    if not rows:
        return {"total": 0, "auto_verified": 0}
    verified = 0
    updated: list[dict[str, Any]] = []
    for row in rows:
        fused = str(row.get("live_fused") or "").strip().lower() == "true"
        dual_ok = str(row.get("dual_citation_valid") or "").strip().lower() == "true"
        out = dict(row)
        out["reviewer_type"] = "automated"
        out["provenance"] = PROVENANCE_TAG
        if fused and dual_ok:
            out["status"] = "auto_verified"
            verified += 1
        else:
            out["status"] = "draft"
        updated.append(out)
    fieldnames = list(rows[0].keys())
    for col in ("reviewer_type", "provenance"):
        if col not in fieldnames:
            fieldnames.append(col)
    _write_csv(fusion_csv, fieldnames, updated)
    return {"total": len(updated), "auto_verified": verified, "reviewer_type": "automated"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-trackb", action="store_true")
    parser.add_argument("--calibrate-sample", type=int, default=80)
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    data_root = Path(args.data_root).expanduser().resolve()
    bundle_dir = Path(args.bundle_dir).expanduser().resolve()

    reranker = Reranker(
        DEFAULT_RERANKER,
        cache_dir=str(data_root / "embeddings" / "models"),
        max_candidates=10,
        max_chars=240,
    )
    trackb_res: dict[str, Any] = {"skipped": True}
    if not args.skip_trackb:
        from scs_fkb.retrieve_v2 import build_retriever

        retriever = build_retriever(data_root, reranker=False)
        trackb_res = verify_trackb_candidates(
            data_root,
            bundle_dir,
            reranker,
            retriever=retriever,
            calibrate_sample=args.calibrate_sample,
        )
    ragas_res = verify_ragas_bundle(data_root, bundle_dir, reranker=reranker)
    fusion_res = verify_fusion_bundle(bundle_dir)
    summary = {
        "reviewer_type": "automated",
        "provenance": PROVENANCE_TAG,
        "bundle_dir": str(bundle_dir),
        "trackb": trackb_res,
        "ragas": ragas_res,
        "fusion": fusion_res,
    }
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
