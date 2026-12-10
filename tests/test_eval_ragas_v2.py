"""Unit tests for the faithful RAGAS helpers (no network, no model)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from eval_ragas_v2 import _cache_key, _cosine, _precision  # noqa: E402


def test_precision_rank_weighted() -> None:
    assert _precision([]) == 0.0
    assert _precision([False, False]) == 0.0
    assert _precision([True]) == 1.0
    assert _precision([True, False]) == 1.0
    assert _precision([False, True]) == 0.5
    assert round(_precision([True, False, True]), 4) == 0.8333


def test_cosine_is_bounded_and_orders_similarity() -> None:
    same = _cosine([1.0, 0.0], [1.0, 0.0])
    orthogonal = _cosine([1.0, 0.0], [0.0, 1.0])
    assert 0.999 <= same <= 1.0
    assert -0.001 <= orthogonal <= 0.001


def test_cache_key_separates_versions_and_variants() -> None:
    a = _cache_key("claims", "text", "m", "v1")
    b = _cache_key("claims", "text", "m", "v2")
    c = _cache_key("support", "text", "m", "v1")
    assert a != b
    assert a != c
