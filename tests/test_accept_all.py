import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import accept_all  # noqa: E402

CONFIG = {
    "gates": [
        {
            "id": "A1",
            "metric": "slots.total_coverage",
            "op": ">=",
            "threshold": 0.98,
            "level": "gate",
        },
        {"id": "A3", "metric": "slots.dup_answer", "op": "<=", "threshold": 0, "level": "gate"},
        {
            "id": "C6",
            "metric": "ragas.judge_range_max",
            "op": "<=",
            "threshold": 0.25,
            "level": "report",
        },
    ]
}


def test_dotted_reads_nested_metrics():
    metrics = {"slots": {"total_coverage": 0.99}, "ragas": {"judge_range_max": 1.0}}
    assert accept_all._dotted(metrics, "slots.total_coverage") == 0.99
    assert accept_all._dotted(metrics, "slots.missing") is None


def test_evaluate_gates_marks_pass_and_fail():
    metrics = {
        "slots": {"total_coverage": 0.99, "dup_answer": 0},
        "ragas": {"judge_range_max": 1.0},
    }
    rows = {row["id"]: row for row in accept_all.evaluate_gates(CONFIG, metrics)}
    assert rows["A1"]["passed"] is True
    assert rows["A3"]["passed"] is True
    assert rows["C6"]["passed"] is False
    assert rows["C6"]["level"] == "report"


def test_evaluate_gates_marks_missing_metric_as_not_passed():
    rows = {row["id"]: row for row in accept_all.evaluate_gates(CONFIG, {})}
    assert rows["A1"]["passed"] is False
    assert "not available" in rows["A1"]["reason"]


def test_compare_operators():
    assert accept_all._compare(0.98, ">=", 0.98)
    assert accept_all._compare(0, "<=", 0)
    assert not accept_all._compare(None, ">=", 0)


def test_extract_json_prefers_outermost_object():
    payload = {"a": 1, "b": {"c": 2}}
    text = "warning: something\n" + json.dumps(payload, indent=2) + "\nreport: x\n"
    assert accept_all._extract_json(text) == payload


def test_sha256_matches_known_value(tmp_path: Path):
    path = tmp_path / "x.txt"
    path.write_text("abc", encoding="utf-8")
    assert accept_all._sha256(path) == (
        "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    )


def test_index_version_reads_current_pointer(tmp_path: Path):
    index = tmp_path / "v2" / "index"
    index.mkdir(parents=True)
    (index / "current.json").write_text(json.dumps({"index_version": "abc123"}), encoding="utf-8")
    assert accept_all._index_version(tmp_path) == "abc123"


def test_ragas_values_uses_faithful_metrics_and_keeps_slot_c5_c6():
    payload = {
        "metrics": {
            "faithfulness": {"mean": 0.1},
            "answer_relevancy": {"mean": 0.2},
            "context_precision": {"mean": 0.3},
            "context_recall": {"mean": 0.4},
        },
        "judge_range_max": 0.06,
        "judge_range_mean": 0.02,
        "variant_complete_rows": 30,
        "n_reference": 30,
        "llm_citation_validity": 1.0,
    }
    faithful = {
        "metrics": {
            "faithfulness": 0.9,
            "answer_relevancy": 0.5,
            "context_precision": 0.8,
            "context_recall": 0.35,
        },
        "rows": 30,
        "failures": 0,
    }
    values = accept_all._ragas_values(payload, faithful)["ragas"]
    assert values["faithfulness"] == 0.9
    assert values["answer_relevancy"] == 0.5
    assert values["context_precision"] == 0.8
    assert values["context_recall"] == 0.35
    assert values["legacy_faithfulness"] == 0.1
    assert values["judge"] == "ragas-v3"
    assert values["judge_range_max"] == 0.06
    assert values["citation_validity"] == 1.0
    assert values["faithfulness_n"] == 30
    assert values["faithful_failures"] == 0


def test_state_roundtrip_and_fingerprint_guard(tmp_path: Path):
    path = tmp_path / "accept-state.json"
    steps = {
        "public": {
            "status": "ok",
            "artifacts": ["a.json"],
            "values": {"public": {"recall_at_5": 0.9}},
        }
    }
    accept_all._save_state(path, "fp1", steps)
    assert accept_all._load_state(path, "fp1") == steps
    assert accept_all._load_state(path, "fp2") == {}
    path.write_text("not json", encoding="utf-8")
    assert accept_all._load_state(path, "fp1") == {}


def test_reusable_step_requires_ok_and_existing_artifacts(tmp_path: Path):
    artifact = tmp_path / "a.json"
    artifact.write_text("{}", encoding="utf-8")
    recorded = {"status": "ok", "artifacts": [str(artifact)], "values": {}}
    assert accept_all._reusable_step(recorded, True)
    assert not accept_all._reusable_step(recorded, False)
    assert not accept_all._reusable_step({**recorded, "status": "failed"}, True)
    assert not accept_all._reusable_step(
        {**recorded, "artifacts": [str(tmp_path / "missing.json")]}, True
    )


def test_run_fingerprint_changes_with_config(tmp_path: Path):
    config = tmp_path / "acceptance.yaml"
    config.write_text("gates: []\n", encoding="utf-8")
    first = accept_all._run_fingerprint(tmp_path, config)
    config.write_text("gates: [x]\n", encoding="utf-8")
    second = accept_all._run_fingerprint(tmp_path, config)
    assert first != second
