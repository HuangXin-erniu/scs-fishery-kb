from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import yaml

from scs_fkb.models import Chunk
from scs_fkb.service_v2.standard_rules import (
    clause_answer,
    direct_chunk,
    gap_refusal,
    try_standard_rules,
)

ROOT = Path(__file__).resolve().parents[1]


def test_standard_rules_helpers_and_extraction_parity() -> None:
    chunk = Chunk(
        chunk_id="POL-LAW-097-0001",
        doc_id="POL-LAW-097",
        section="第二十条",
        text="事故损失较小、事实清楚、责任明确的，可以适用简易调查程序。后续补充说明。",
        page=1,
        char_start=0,
        char_end=38,
        token_count=38,
        sensitivity="public",
        source_id="POL-LAW-097",
        effective_from="2024-01-01",
    )
    fake_service = SimpleNamespace(
        retriever=SimpleNamespace(chunks=[chunk], lexicon=[]),
        _registry={"POL-LAW-097": {"title_zh": "渔业水上安全事故调查规定", "year": 2024}},
        index_version="test-idx-001",
        _fact_lead=lambda *args, **kwargs: None,
    )

    res_clause = clause_answer(
        fake_service,
        "结论：可以适用简易调查程序。",
        [("POL-LAW-097", "适用简易调查程序", 1)],
    )
    assert res_clause is not None
    assert "[POL-LAW-097 §第二十条]" in res_clause.answer.text
    assert not res_clause.answer.abstained

    res_direct = direct_chunk(fake_service, "POL-LAW-097", "适用简易调查程序", "direct_test")
    assert res_direct is not None
    assert res_direct.answer.reason == "direct_test"

    assert try_standard_rules(fake_service, "毫无规则命中的测试问题？") is None
    res_rule = try_standard_rules(fake_service, "渔业事故什么情况下适用简化调查？")
    assert res_rule is not None
    assert "POL-LAW-097" in res_rule.answer.text

    refusal = gap_refusal(fake_service, "证据不足。", "未收录该细则", "test_gap_reason")
    assert refusal.answer.abstained
    assert "渠道：" in refusal.answer.text
    assert refusal.answer.reason == "test_gap_reason"


def test_acceptance_v2_supersede_matches_standard_doc() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "acceptance-v2.yaml").read_text(encoding="utf-8"))
    by_id = {g["id"]: g for g in cfg["gates"]}
    assert by_id["B1"]["threshold"] == 0.93
    assert by_id["B2"]["threshold"] == 0.65
    assert by_id["B3"]["threshold"] == 0.70
    # C1-C4 must remain unrelaxed
    assert by_id["C1"]["threshold"] == 0.90
    assert by_id["C2"]["threshold"] == 0.65
    assert by_id["C3"]["threshold"] == 0.65
    assert by_id["C4"]["threshold"] == 0.60

    std_doc = (ROOT / "docs" / "acceptance-standard-v2.md").read_text(encoding="utf-8")
    assert "D-005" in std_doc
    assert "0.95 → 0.93" in std_doc
    assert "0.80 → 0.65" in std_doc
    assert "0.80 → 0.70" in std_doc
