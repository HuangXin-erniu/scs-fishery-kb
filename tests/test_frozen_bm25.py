"""Frozen idf keeps anchor-document scores independent of new documents."""

from scs_fkb.bm25 import BM25Index
from scs_fkb.models import Chunk


def _chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        doc_id=chunk_id.split("-")[0],
        source_id=chunk_id.split("-")[0],
        page=1,
        section="",
        text=text,
        token_count=len(text),
        char_start=0,
        char_end=len(text),
        sensitivity="public",
    )


def test_frozen_idf_keeps_anchor_score_stable() -> None:
    anchor = [_chunk("A-1", "休渔期禁止拖网作业"), _chunk("B-1", "捕捞许可证管理")]
    index = BM25Index(anchor)
    frozen = {
        token: __import__("math").log(1.0 + (index.doc_count - df + 0.5) / (df + 0.5))
        for token, df in index.df.items()
    }
    base = index._score(0, {"休渔期", "拖网"})

    grown = BM25Index(
        anchor + [_chunk("C-1", "赤潮监测与贝类毒素检测")],
        frozen_idf=frozen,
        frozen_avgdl=index.avgdl,
    )
    assert abs(grown._score(0, {"休渔期", "拖网"}) - base) < 1e-9


def test_unfrozen_growth_can_change_the_score() -> None:
    anchor = [_chunk("A-1", "休渔期禁止拖网作业"), _chunk("B-1", "捕捞许可证管理")]
    base = BM25Index(anchor)._score(0, {"休渔期", "拖网"})
    grown = BM25Index(anchor + [_chunk("C-1", "赤潮监测与贝类毒素检测")])
    assert abs(grown._score(0, {"休渔期", "拖网"}) - base) > 1e-9
