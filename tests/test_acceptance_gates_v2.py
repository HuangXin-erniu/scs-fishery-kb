"""Regression tests for the acceptance-standard-v2 gate set.

Standard v2 defines D2 (dual-class citation completeness) and F2 (document and
public-tree guards) as hard gates. The machine config must carry 29 hard gates
and the 50-question Track B test split must stay report-only.
"""

import inspect
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import accept_all, eval_trackb  # noqa: E402

CONFIG_PATH = ROOT / "configs" / "acceptance-v2.yaml"
STANDARD_PATH = ROOT / "docs" / "acceptance-standard-v2.md"


def _config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def test_hard_gate_set_is_29_and_includes_d2_f2() -> None:
    gates = _config()["gates"]
    hard = [gate for gate in gates if gate["level"] == "gate"]
    hard_ids = {gate["id"] for gate in hard}
    assert len(hard) == 29
    assert {"D2", "F2"} <= hard_ids
    report_ids = {gate["id"] for gate in gates if gate["level"] == "report"}
    assert {"A5", "B1t", "B2t", "B3t", "C6", "E2"} <= report_ids
    assert len(gates) == 35


def test_hard_thresholds_match_standard_doc() -> None:
    by_id = {gate["id"]: gate for gate in _config()["gates"]}
    assert by_id["B1"]["threshold"] == 0.93
    assert by_id["B2"]["threshold"] == 0.65
    assert by_id["B3"]["threshold"] == 0.70
    assert by_id["B4a"]["threshold"] == 0.88
    assert by_id["B4b"]["threshold"] == 0.78
    assert by_id["C1"]["threshold"] == 0.90
    assert by_id["C2"]["threshold"] == 0.65
    assert by_id["C3"]["threshold"] == 0.65
    assert by_id["C4"]["threshold"] == 0.60
    assert by_id["C5"]["threshold"] == 1.0
    assert by_id["D2"]["threshold"] == 1.0
    assert by_id["F2"]["threshold"] == 0
    standard = STANDARD_PATH.read_text(encoding="utf-8")
    for needle in ("≥0.93", "≥0.65", "≥0.70", "≥0.90", "≥0.60"):
        assert needle in standard


def test_guards_step_registered() -> None:
    assert "guards" in accept_all.STEPS
    assert accept_all.STEPS[-1] == "guards"


def test_f2_fails_when_guard_hits_present() -> None:
    config = {
        "gates": [
            {
                "id": "F2",
                "metric": "guards.combined_hits",
                "op": "<=",
                "threshold": 0,
                "level": "gate",
            }
        ]
    }
    passed = {
        row["id"]: row
        for row in accept_all.evaluate_gates(config, {"guards": {"combined_hits": 0}})
    }
    failed = {
        row["id"]: row
        for row in accept_all.evaluate_gates(config, {"guards": {"combined_hits": 2}})
    }
    assert passed["F2"]["passed"] is True
    assert failed["F2"]["passed"] is False


def test_f2_fails_when_guard_metric_missing() -> None:
    config = {
        "gates": [
            {
                "id": "F2",
                "metric": "guards.combined_hits",
                "op": "<=",
                "threshold": 0,
                "level": "gate",
            }
        ]
    }
    rows = {row["id"]: row for row in accept_all.evaluate_gates(config, {})}
    assert rows["F2"]["passed"] is False
    assert "not available" in rows["F2"]["reason"]


def test_d2_reads_fusion_dual_citation_validity() -> None:
    config = {
        "gates": [
            {
                "id": "D2",
                "metric": "fusion.dual_citation_validity",
                "op": ">=",
                "threshold": 1.0,
                "level": "gate",
            }
        ]
    }
    rows = {
        row["id"]: row
        for row in accept_all.evaluate_gates(config, {"fusion": {"dual_citation_validity": 1.0}})
    }
    assert rows["D2"]["passed"] is True


def test_trackb_test_split_rows_are_report_only() -> None:
    by_id = {gate["id"]: gate for gate in _config()["gates"]}
    for gate_id, metric in (
        ("B1t", "trackb.test_split.recall_at_10"),
        ("B2t", "trackb.test_split.ndcg_at_10"),
        ("B3t", "trackb.test_split.mrr_at_10"),
    ):
        assert by_id[gate_id]["level"] == "report"
        assert by_id[gate_id]["metric"] == metric


def test_measure_supports_latency_repeats() -> None:
    assert "latency_repeats" in inspect.signature(eval_trackb._measure).parameters


def test_data_fingerprints_hash_manifest_and_processed(tmp_path) -> None:
    index = tmp_path / "v2" / "index"
    processed = tmp_path / "v2" / "processed"
    index.mkdir(parents=True)
    processed.mkdir(parents=True)
    (index / "current.json").write_text(
        '{"index_version": "abc", "manifest": "versions/abc/manifest.json"}', encoding="utf-8"
    )
    manifest = index / "versions" / "abc" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"chunks": 1}', encoding="utf-8")
    for name in ("documents.jsonl", "chunks.jsonl", "parents.jsonl"):
        (processed / name).write_text(name + "\n", encoding="utf-8")

    fingerprints = accept_all._data_fingerprints(tmp_path)

    assert fingerprints["index_manifest_sha256"] == accept_all._sha256(manifest)
    assert fingerprints["processed_sha256"]
    assert fingerprints["processed_sha256"] != accept_all._sha256(processed / "documents.jsonl")


def test_data_fingerprints_are_null_without_data(tmp_path) -> None:
    assert accept_all._data_fingerprints(tmp_path) == {
        "index_manifest_sha256": None,
        "processed_sha256": None,
    }
