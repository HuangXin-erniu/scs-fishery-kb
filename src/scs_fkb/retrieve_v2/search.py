from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..bm25 import BM25Index
from ..config import DEFAULT_LEXICON
from ..fusion import reciprocal_rank_fusion
from ..lexicon import expand_cwp_bilingual, expand_query, load_lexicon
from ..models import Chunk, SearchHit
from ..retrieve import lexical_gate
from ..text import tokenize
from .filters import RetrievalFilters, filter_hits
from .rerank import DEFAULT_RERANKER, Reranker

PROVISIONAL_FACTOR = 0.6
P1_PRIOR = 1.80
LAW_TYPE_PRIOR = 1.00
LAW_PRIOR = 1.08


def _apply_metadata_prior(
    hits: list[SearchHit],
    priorities: dict[str, str],
    doc_types: dict[str, str],
    priors: dict[str, float] | None = None,
) -> list[SearchHit]:
    """Prefer P1 and law/regulation/standard anchors after fusion.

    The practical-source batches are P2 notices; without this prior they can
    outrank the frozen legal anchors purely on lexical overlap. ``priors`` is the
    explicit per-source rank multiplier from ``retrieval.prior`` (default 1.0),
    used for secondary gap-filling sources.
    """
    adjusted: list[SearchHit] = []
    for hit in hits:
        source_id = hit.chunk.source_id or hit.chunk.doc_id
        factor = float((priors or {}).get(source_id, 1.0))
        if priorities.get(source_id) == "P1":
            factor *= P1_PRIOR
        doc_type = doc_types.get(source_id)
        if doc_type in {"law", "regulation", "standard"}:
            factor *= LAW_TYPE_PRIOR
        if doc_type == "law":
            factor *= LAW_PRIOR
        adjusted.append(SearchHit(chunk=hit.chunk, score=hit.score * factor))
    adjusted.sort(key=lambda hit: -hit.score)
    return adjusted


def _apply_tier_penalty(
    hits: list[SearchHit], priorities: dict[str, str] | None = None
) -> list[SearchHit]:
    """Provisional evidence should not outrank canonical evidence by default.

    P1 official sources are exempt: they are acquired specifically to close a
    known corpus gap and are already quality-gated, so the provisional penalty
    would keep them out of the pack until a human promotes them.
    """
    adjusted = []
    for hit in hits:
        source_id = hit.chunk.source_id or hit.chunk.doc_id
        penalise = (
            hit.chunk.ingest_tier == "provisional" and (priorities or {}).get(source_id) != "P1"
        )
        adjusted.append(
            SearchHit(chunk=hit.chunk, score=hit.score * (PROVISIONAL_FACTOR if penalise else 1.0))
        )
    adjusted.sort(key=lambda hit: -hit.score)
    return adjusted


def _title_tokens(documents: list[dict[str, Any]]) -> dict[str, set[str]]:
    titles: dict[str, set[str]] = {}
    for document in documents:
        title = document.get("title_zh") or document.get("title") or ""
        titles[str(document["doc_id"])] = set(tokenize(title))
    return titles


class HybridRetriever:
    """BM25 + dense retrieval, RRF, metadata filters and optional reranking."""

    def __init__(
        self,
        chunks: list[Chunk],
        bm25: BM25Index,
        *,
        dense_index: Any = None,
        encoder: Any = None,
        dense_fn: Callable[[str, int], list[tuple[str, float]]] | None = None,
        reranker: Reranker | None = None,
        lexicon: list[dict[str, object]] | None = None,
        depth: int = 20,
        fusion_k: int = 60,
        bm25_weight: float = 1.0,
        dense_weight: float = 1.5,
        priorities: dict[str, str] | None = None,
        doc_types: dict[str, str] | None = None,
        priors: dict[str, float] | None = None,
        rewrite_fn: Callable[[str], list[str]] | None = None,
    ) -> None:
        self.chunks = list(chunks)
        self.by_id = {chunk.chunk_id: chunk for chunk in self.chunks}
        self.bm25 = bm25
        self.dense_index = dense_index
        self.encoder = encoder
        self.dense_fn = dense_fn
        self.reranker = reranker
        self.lexicon = list(lexicon or [])
        self.depth = depth
        self.fusion_k = fusion_k
        self.bm25_weight = bm25_weight
        self.dense_weight = dense_weight
        self.priorities = dict(priorities or {})
        self.doc_types = dict(doc_types or {})
        self.priors = dict(priors or {})
        self.rewrite_fn = rewrite_fn

    def _dense_hits(self, query: str, ceiling: str, *, depth: int | None = None) -> list[SearchHit]:
        limit = depth or self.depth
        if self.dense_fn is not None:
            pairs = self.dense_fn(query, limit)
        elif self.dense_index is not None and self.encoder is not None:
            from ..index_v2 import dense_search

            pairs = dense_search(self.dense_index, query, top_k=limit)
        else:
            return []
        hits: list[SearchHit] = []
        for chunk_id, score in pairs:
            chunk = self.by_id.get(chunk_id)
            if chunk is None:
                continue
            if chunk.sensitivity not in {"public"} and ceiling == "public":
                continue
            hits.append(SearchHit(chunk=chunk, score=score))
        return hits

    def search(
        self,
        question: str,
        top_k: int = 5,
        filters: RetrievalFilters | None = None,
        *,
        rerank: bool = True,
        depth: int | None = None,
        rerank_candidates: int | None = None,
    ) -> list[SearchHit]:
        ceiling = (filters or RetrievalFilters()).sensitivity_ceiling
        candidate_depth = max(self.depth, int(depth or 0))
        expanded = expand_query(question, self.lexicon) if self.lexicon else question
        cwp_expanded = expand_cwp_bilingual(expanded)
        lexical = self.bm25.search(cwp_expanded, top_k=candidate_depth, sensitivity_ceiling=ceiling)
        dense = self._dense_hits(cwp_expanded, ceiling, depth=candidate_depth)
        lists = [lexical, dense]
        weights = [self.bm25_weight, self.dense_weight]
        if cwp_expanded != expanded:
            en_query = " ".join(tok for tok in cwp_expanded.split() if tok.isascii())
            if en_query:
                lists.append(
                    self.bm25.search(en_query, top_k=candidate_depth, sensitivity_ceiling=ceiling)
                )
                weights.append(self.bm25_weight)
        fused = reciprocal_rank_fusion(
            lists,
            weights,
            k=self.fusion_k,
            top_k=candidate_depth,
        )
        fused = _apply_tier_penalty(filter_hits(fused, filters), self.priorities)
        fused = _apply_metadata_prior(fused, self.priorities, self.doc_types, self.priors)
        # Reserve a slot for P1 official gap sources that win lexically but are
        # crowded out by dense neighbours in RRF.
        seen = {hit.chunk.chunk_id for hit in fused}
        reserved = []
        for rank, hit in enumerate(lexical[:20], start=1):
            source_id = hit.chunk.source_id or hit.chunk.doc_id
            if self.priorities.get(source_id) != "P1" or hit.chunk.chunk_id in seen:
                continue
            reserved.append(
                SearchHit(
                    chunk=hit.chunk,
                    score=self.bm25_weight / (self.fusion_k + rank) * P1_PRIOR,
                )
            )
        if reserved:
            fused = sorted(fused + reserved, key=lambda hit: -hit.score)
        if rerank and self.reranker is not None:
            try:
                fused = self.reranker.rerank(
                    question,
                    fused,
                    top_k=max(top_k, 5),
                    max_candidates=rerank_candidates,
                )
            except TypeError:
                fused = self.reranker.rerank(question, fused, top_k=max(top_k, 5))
        return fused[:top_k]

    def search_queries(
        self,
        queries: list[str],
        top_k: int = 5,
        filters: RetrievalFilters | None = None,
    ) -> list[SearchHit]:
        """Fuse several phrasings of the same question with RRF."""
        unique = [item.strip() for item in dict.fromkeys(queries) if item and item.strip()]
        if not unique:
            return []
        lists = [
            self.search(query, top_k=max(top_k, 10), filters=filters, rerank=False)
            for query in unique
        ]
        if len(lists) == 1:
            return lists[0][:top_k]
        return reciprocal_rank_fusion(lists, [1.0] * len(lists), top_k=top_k)

    def search_fused(
        self,
        question: str,
        top_k: int = 10,
        *,
        variants: list[str] | None = None,
        rerank: bool = True,
    ) -> list[SearchHit]:
        """Multi-query retrieval with RRF and an optional cross-encoder rerank."""
        queries = [question]
        from .rewrite_rules import rewrite_question

        rewritten = rewrite_question(question)
        if rewritten != question:
            queries.append(rewritten)
        if self.lexicon:
            expanded = expand_query(question, self.lexicon)
            if expanded != question:
                queries.append(expanded)
        if variants:
            queries.extend(variants)
        if self.rewrite_fn is not None:
            try:
                queries.extend(self.rewrite_fn(question))
            except Exception:  # noqa: BLE001 - retrieval must survive a rewrite failure
                pass
        unique = [item.strip() for item in dict.fromkeys(queries) if item and item.strip()]
        lists = [self.search(query, top_k=max(top_k, 20), rerank=False) for query in unique]
        if len(lists) == 1:
            fused = lists[0]
        else:
            fused = reciprocal_rank_fusion(lists, [1.0] * len(lists), top_k=max(top_k, 20))
        if rerank and self.reranker is not None:
            return self.reranker.rerank(question, fused, top_k=top_k)
        return fused[:top_k]

    def gate_ok(self, question: str, min_score: float, min_matched: int) -> bool:
        expanded = expand_query(question, self.lexicon) if self.lexicon else question
        top = self.bm25.search(expanded, top_k=1)
        return lexical_gate(question, top, min_score, min_matched)


def _rows(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _llm_rewrite_fn(root: Path) -> Callable[[str], list[str]] | None:
    """LLM query rewriting, enabled by SCS_FKB_REWRITE=on (live or cache-only)."""
    if os.environ.get("SCS_FKB_REWRITE", "").strip().lower() not in {"on", "1", "true"}:
        return None
    cache_only = os.environ.get("SCS_FKB_LLM_CACHE_ONLY", "").strip().lower() in {
        "on",
        "1",
        "true",
        "yes",
    }
    cache_dir = root / "llm-cache"
    if cache_only:
        from ..rag import LLMCache
        from .rewrite import DEFAULT_CACHE_MODEL

        cache = LLMCache(cache_dir) if cache_dir.is_dir() else None
        cache_model = os.environ.get("LLM_MODEL", "").strip() or DEFAULT_CACHE_MODEL

        def rewrite_cache_only(question: str) -> list[str]:
            from .rewrite import rewrite

            return rewrite(question, None, cache, cache_model=cache_model)

        return rewrite_cache_only
    try:
        from ..llm import LLMClient, LLMConfig
        from ..rag import LLMCache

        client = LLMClient(LLMConfig.from_env())
        cache = LLMCache(cache_dir)
    except Exception:  # noqa: BLE001 - optional feature
        return None

    def rewrite_fn(question: str) -> list[str]:
        from .rewrite import rewrite

        return rewrite(question, client, cache)

    return rewrite_fn


def _retrieval_config(path: Path | str | None = None) -> dict[str, Any]:
    """Load the retrieval block of the pipeline config (empty when missing)."""
    import yaml

    from ..config import DEFAULT_PIPELINE

    target = Path(path) if path is not None else DEFAULT_PIPELINE
    if not target.is_file():
        return {}
    data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    return dict(data.get("retrieval") or {})


def build_retriever(
    data_root: Path | str,
    *,
    model_name: str | None = None,
    reranker: bool = False,
    reranker_model: str = DEFAULT_RERANKER,
) -> HybridRetriever:
    from ..embed import FastEmbedEncoder
    from ..index_v2 import load_chunks_v2, open_index
    from ..registry import load_registry

    root = Path(data_root).expanduser().resolve()
    index_dir = root / "v2" / "index"
    current_path = index_dir / "current.json"
    current = json.loads(current_path.read_text(encoding="utf-8")) if current_path.is_file() else {}
    manifest_path = index_dir / str(current.get("manifest") or "manifest.json")
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    )
    model = model_name or str(manifest.get("model") or "BAAI/bge-small-zh-v1.5")
    chunks = load_chunks_v2(root)
    documents = _rows(root / "v2" / "processed" / "documents.jsonl")
    if model == "BAAI/bge-large-zh-v1.5":
        from ..embed_st import SentenceTransformerEncoder

        encoder = SentenceTransformerEncoder(
            model,
            cache_dir=str(root / "embeddings" / "models"),
            device=os.environ.get("SCS_FKB_DEVICE") or None,
            fp16=True,
        )
    else:
        encoder = FastEmbedEncoder(model_name=model, cache_dir=str(root / "embeddings" / "models"))
    dense_index = open_index(root, encoder)
    retrieval_cfg = _retrieval_config()
    frozen_path = index_dir / "bm25_frozen.json"
    frozen = (
        json.loads(frozen_path.read_text(encoding="utf-8")) if frozen_path.is_file() else {}
    )
    bm25 = BM25Index(
        chunks,
        titles=_title_tokens(documents),
        title_boost=float(retrieval_cfg.get("title_boost", 1.0)),
        frozen_idf=frozen.get("idf"),
        frozen_avgdl=frozen.get("avgdl"),
    )
    reranker_obj = (
        Reranker(reranker_model, cache_dir=str(root / "embeddings" / "models"))
        if reranker
        else None
    )
    rewrite_fn = _llm_rewrite_fn(root)
    lexicon = load_lexicon(DEFAULT_LEXICON) if DEFAULT_LEXICON.is_file() else []
    registry = load_registry()
    priorities = {sid: str(entry.get("priority") or "") for sid, entry in registry.items()}
    priors = {
        sid: float((entry.get("retrieval") or {}).get("prior", 1.0))
        for sid, entry in registry.items()
    }
    doc_types = {sid: str(entry.get("type") or "") for sid, entry in registry.items()}
    return HybridRetriever(
        chunks,
        bm25,
        dense_index=dense_index,
        encoder=encoder,
        reranker=reranker_obj,
        lexicon=lexicon,
        priorities=priorities,
        doc_types=doc_types,
        priors=priors,
        rewrite_fn=rewrite_fn,
        fusion_k=int(retrieval_cfg.get("fusion_k", 60)),
        bm25_weight=float(retrieval_cfg.get("bm25_weight", 1.0)),
        dense_weight=float(retrieval_cfg.get("dense_weight", 1.5)),
    )


__all__ = ["HybridRetriever", "build_retriever"]
