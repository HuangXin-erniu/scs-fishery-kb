"""Lightweight document-level reranking for Track B evaluation."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any

DEFAULT_WEIGHTS = (0.6, 0.0, 0.2, 0.2)
_DIGIT_RE = re.compile(r"\d+")


def _bigrams(text: str) -> set[str]:
    return {text[i : i + 2] for i in range(len(text) - 1)} - {"  "}


def _jaccard(left: str, right: str) -> float:
    a, b = _bigrams(left), _bigrams(right)
    return len(a & b) / len(a | b) if a | b else 0.0


def sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-min(value, 60.0)))
    exp_v = math.exp(max(value, -60.0))
    return exp_v / (1.0 + exp_v)


def score_doc_maxp_ce(
    question: str,
    hits: list[Any],
    reranker: Any,
    *,
    top_docs: int = 15,
    chunks_per_doc: int = 1,
    max_chars: int = 240,
) -> dict[str, float]:
    """Compute document-level MaxP Cross-Encoder probabilities for top fused docs."""
    if reranker is None or not hits:
        return {}
    grouped: dict[str, list[Any]] = defaultdict(list)
    for hit in hits:
        grouped[hit.chunk.doc_id].append(hit)
    doc_order = sorted(
        grouped.items(),
        key=lambda item: -sum(h.score for h in sorted(item[1], key=lambda x: -x.score)[:3]),
    )[: max(1, top_docs)]
    texts: list[str] = []
    slices: list[tuple[str, int, int]] = []
    for doc_id, doc_hits in doc_order:
        doc_hits.sort(key=lambda hit: -hit.score)
        start = len(texts)
        for hit in doc_hits[: max(1, chunks_per_doc)]:
            sec = str(getattr(hit.chunk, "section", "") or "")
            txt = str(getattr(hit.chunk, "text", "") or "")[:max_chars]
            texts.append(f"{sec}: {txt}" if sec else txt)
        slices.append((doc_id, start, len(texts)))
    if not texts:
        return {}
    raw_scores = reranker.score_pairs(question, texts)
    return {
        doc_id: sigmoid(max(raw_scores[start:end])) for doc_id, start, end in slices if end > start
    }


def rank_documents(
    question: str,
    hits: list[Any],
    documents: dict[str, dict[str, Any]] | None = None,
    *,
    weights: tuple[float, float, float, float] = DEFAULT_WEIGHTS,
    top_k: int = 10,
    ce_scores: dict[str, float] | None = None,
    ce_weight: float = 0.0,
    normalize_fused: bool = False,
) -> list[tuple[str, float]]:
    """Aggregate chunks to documents and rank by fused/section/number/MaxP-CE features."""
    if not hits:
        return []
    grouped: dict[str, list[Any]] = defaultdict(list)
    for hit in hits:
        grouped[hit.chunk.doc_id].append(hit)
    documents = documents or {}
    digits = _DIGIT_RE.findall(question)
    raw_fused: dict[str, float] = {}
    for doc_id, doc_hits in grouped.items():
        doc_hits.sort(key=lambda hit: -hit.score)
        raw_fused[doc_id] = sum(hit.score for hit in doc_hits[:3])
    max_fused = max(raw_fused.values()) if (normalize_fused and raw_fused) else 1.0
    if max_fused <= 0:
        max_fused = 1.0

    ce_map = ce_scores or {}
    scored: list[tuple[str, float]] = []
    for doc_id, doc_hits in grouped.items():
        fused = raw_fused[doc_id] / max_fused if normalize_fused else raw_fused[doc_id]
        meta = documents.get(doc_id, {})
        title = str(meta.get("title_zh") or meta.get("title") or "")
        title_score = _jaccard(question, title)
        section_score = max(
            (_jaccard(question, hit.chunk.section) for hit in doc_hits), default=0.0
        )
        body = " ".join(hit.chunk.text for hit in doc_hits[:3])
        number_score = 1.0 if digits and any(token in body for token in digits) else 0.0
        ce_score = float(ce_map.get(doc_id, 0.0))
        score = (
            weights[0] * fused
            + weights[1] * title_score
            + weights[2] * section_score
            + weights[3] * number_score
            + ce_weight * ce_score
        )
        scored.append((doc_id, score))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[:top_k]


__all__ = ["DEFAULT_WEIGHTS", "rank_documents", "score_doc_maxp_ce", "sigmoid"]
