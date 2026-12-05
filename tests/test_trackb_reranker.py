"""Track B must load the reranker when a selected profile uses CE."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_trackb import _needs_reranker  # noqa: E402


def test_needs_reranker_for_positive_ce_weight() -> None:
    profiles = {"tuned": {"ce_weight": 0.55}, "plain": {"ce_weight": 0}}
    assert _needs_reranker(["tuned"], profiles) is True


def test_does_not_need_reranker_without_ce() -> None:
    profiles = {"tuned": {"ce_weight": 0.55}, "plain": {"ce_weight": 0}}
    assert _needs_reranker(["plain"], profiles) is False
    assert _needs_reranker([], profiles) is False


def test_unknown_profile_is_treated_as_no_ce() -> None:
    assert _needs_reranker(["missing"], {}) is False
