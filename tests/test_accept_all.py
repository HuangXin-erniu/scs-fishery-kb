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
