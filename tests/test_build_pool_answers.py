"""Pool answer builder: the slot mode must use the slot arm."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_pool_answers import _slot_record, main  # noqa: E402


def test_slot_record_shape() -> None:
    answer = SimpleNamespace(
        text="结论：第一条 示例。 [DOC-1 §第一条]",
        citations=[SimpleNamespace(doc_id="DOC-1", section="第一条")],
        abstained=False,
        reason="slot_compose",
    )
    record = _slot_record("P6-001", "pool-166", "示例问题？", answer)
    assert record["id"] == "P6-001"
    assert record["visible_answer"].startswith("结论：")
    assert record["citations"] == [{"doc_id": "DOC-1", "section": "第一条"}]
    assert record["reason"] == "slot_compose"
    assert record["abstained"] is False


def test_slot_mode_uses_slot_arm(tmp_path, monkeypatch) -> None:
    import scs_fkb.answer_v3.slots as slots
    import scs_fkb.service_v2.answer as answer_mod

    monkeypatch.setattr(
        answer_mod,
        "build_service",
        lambda **kwargs: SimpleNamespace(retriever="retriever"),
    )
    monkeypatch.setattr(
        slots,
        "answer_with_slots",
        lambda question, retriever: SimpleNamespace(
            text="结论：示例。",
            citations=[SimpleNamespace(doc_id="DOC-1", section="第一条")],
            abstained=False,
            reason="slot_compose",
        ),
    )
    questions = tmp_path / "pool.csv"
    questions.write_text("id,question\nP6-001,示例问题？\n", encoding="utf-8")
    out = tmp_path / "answers.jsonl"
    code = main(
        [
            "--questions",
            str(questions),
            "--out",
            str(out),
            "--data-root",
            str(tmp_path),
            "--answer-mode",
            "slot",
        ]
    )
    assert code == 0
    record = json.loads(out.read_text(encoding="utf-8").strip())
    assert record["reason"] == "slot_compose"
    assert record["citations"] == [{"doc_id": "DOC-1", "section": "第一条"}]
