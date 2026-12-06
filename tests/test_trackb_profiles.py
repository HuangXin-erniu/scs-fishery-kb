"""Track B profile registry.

The B1 investigation found that the committed production profile is unchanged
and that a 150-dev document-weight screen produced a better compliant profile.
Both facts are pinned here so a later edit has to be deliberate.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _profiles() -> dict:
    config = yaml.safe_load((ROOT / "configs" / "eval-trackb.yaml").read_text(encoding="utf-8"))
    return config["profiles"]


def test_dev_selected_weight_profile_is_declared() -> None:
    profile = _profiles()["maxp_ce_dw1"]
    assert profile["doc_weights"] == [0.7, 0.1, 0.1, 0.1]
    assert profile["ce_weight"] == 0.55
    assert profile["depth"] == 100
    assert profile["ce_top_docs"] == 15


def test_production_profile_is_unchanged() -> None:
    profile = _profiles()["maxp_ce_tuned"]
    assert profile["doc_weights"] == [0.6, 0.15, 0.15, 0.1]
    assert profile["ce_weight"] == 0.55
    assert profile["depth"] == 100
