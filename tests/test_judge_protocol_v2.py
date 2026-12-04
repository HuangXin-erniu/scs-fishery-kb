"""D-007 judge-model change record."""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_machine_config_names_hy4_flash() -> None:
    config = yaml.safe_load((ROOT / "configs" / "acceptance-v2.yaml").read_text(encoding="utf-8"))
    assert config["protocol"]["ragas"]["judge_model"] == "iceman-contributor-free"
    assert config["protocol"]["ragas"]["repeat"] == 3


def test_standard_records_d007_and_keeps_thresholds() -> None:
    standard = (ROOT / "docs" / "acceptance-standard-v2.md").read_text(encoding="utf-8")
    assert "D-007" in standard
    assert "iceman-contributor-free" in standard
    assert "0.90/0.65/0.65/0.60" in standard or "0.90" in standard
    assert "`C1–C4`（`0.90/0.65/0.65/0.60`）" in standard


def test_thresholds_unchanged_by_d007() -> None:
    config = yaml.safe_load((ROOT / "configs" / "acceptance-v2.yaml").read_text(encoding="utf-8"))
    by_id = {gate["id"]: gate for gate in config["gates"]}
    assert by_id["C1"]["threshold"] == 0.90
    assert by_id["C2"]["threshold"] == 0.65
    assert by_id["C3"]["threshold"] == 0.65
    assert by_id["C4"]["threshold"] == 0.60
    assert by_id["C6"]["threshold"] == 0.25
