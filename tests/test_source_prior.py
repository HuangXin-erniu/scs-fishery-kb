"""Unit test for the per-source rank prior (retrieval.prior)."""

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2.search import (  # noqa: E402
    SearchHit,
    _apply_metadata_prior,
)


def _hit(source_id: str, score: float) -> SearchHit:
    chunk = SimpleNamespace(source_id=source_id, doc_id=source_id, ingest_tier="official")
    return SearchHit(chunk=chunk, score=score)


def test_prior_multiplies_hit_score() -> None:
    hits = [_hit("A", 1.0), _hit("B", 1.0)]
    adjusted = _apply_metadata_prior(hits, {}, {}, {"A": 0.5})
    by_source = {hit.chunk.source_id: hit.score for hit in adjusted}
    assert by_source["A"] == 0.5
    assert by_source["B"] == 1.0
    assert adjusted[0].chunk.source_id == "B"


def test_missing_prior_defaults_to_one() -> None:
    adjusted = _apply_metadata_prior([_hit("A", 2.0)], {}, {}, None)
    assert adjusted[0].score == 2.0


def test_law_type_gets_the_extra_prior() -> None:
    adjusted = _apply_metadata_prior([_hit("A", 1.0)], {}, {"A": "law"}, None)
    assert adjusted[0].score > 1.0
