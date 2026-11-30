import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_crossdomain import judge  # noqa: E402


def _hit(doc_id: str):
    return SimpleNamespace(chunk=SimpleNamespace(doc_id=doc_id, section="第一条"))


def test_judge_requires_both_classes():
    assert judge([_hit("STAT-ECO-073")], [_hit("POL-LAW-009")]) == (True, "")
    ok, reason = judge([], [_hit("POL-LAW-009")])
    assert not ok and "environment" in reason
    ok, reason = judge([_hit("STAT-ECO-073")], [])
    assert not ok and "operation" in reason


def test_config_has_twenty_probes():
    payload = yaml.safe_load((ROOT / "configs" / "eval-fusion.yaml").read_text(encoding="utf-8"))
    probes = payload["probes"]
    assert len(probes) == 20
    assert len({probe["id"] for probe in probes}) == 20
