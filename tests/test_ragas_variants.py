"""RAGAS variant and C5 regression tests.

C6 must be the per-row range across judge variants (standard v2 section 3.3),
and C5 must be measured on the LLM cited arm, not on the slot arm.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.eval_ragas import normalize_answer  # noqa: E402
from scripts.eval_ragas_slot import _c5_stats, _variant_summary  # noqa: E402

KEYS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def _row(n: int, value: float) -> dict:
    return {key: {"n": n, "range": value} for key in KEYS}


def test_normalize_answer_strips_slot_echo_without_question_mark() -> None:
    question = "今年休渔还是5月1号中午12点到8月16号中午12点吧？北部湾算不算？"
    text = (
        "结论：今年休渔还是5月1号中午12点到8月16号中午12点吧："
        "（三）北纬26度30分至北纬12度的东海和南海海域为5月1日12时至8月16日12时。"
        " [POL-CLOS-015 §三、休渔时间]"
    )
    normalized = normalize_answer(text, question=question)
    assert "今年休渔还是5月1号" not in normalized
    assert "北纬26度30分" in normalized


def test_normalize_answer_strips_short_interrogative_slot() -> None:
    question = "没有捕捞许可证，无证捕捞罚多少钱？"
    text = "结论：无证捕捞罚多少钱：第八条 没收渔获物。 [POL-PEN-080 §第八条]"
    normalized = normalize_answer(text, question=question)
    assert "无证捕捞罚多少钱：" not in normalized
    assert "第八条 没收渔获物" in normalized


def test_normalize_answer_keeps_unrelated_colon_head() -> None:
    question = "无证捕捞罚多少钱？"
    text = "结论：处罚标准：没收渔获物和违法所得。 [POL-PEN-080 §第八条]"
    normalized = normalize_answer(text, question=question)
    assert "处罚标准" in normalized


def test_normalize_answer_without_question_keeps_old_rule() -> None:
    text = "结论：没有捕捞许可证罚多少钱？：第八条 没收渔获物。 [DOC §第八条]"
    normalized = normalize_answer(text)
    assert "没有捕捞许可证罚多少钱？" not in normalized
    assert "第八条 没收渔获物" in normalized


def test_variant_summary_uses_per_row_ranges_only() -> None:
    per_row = [_row(3, 0.1), _row(3, 0.5), _row(1, 1.0)]
    result = _variant_summary(per_row, 3)
    assert result["variant_complete_rows"] == 2
    assert result["judge_range_max"] == 0.5
    assert result["judge_range_mean"] == 0.3


def test_variant_summary_without_complete_rows() -> None:
    result = _variant_summary([_row(1, 1.0)], 3)
    assert result["variant_complete_rows"] == 0
    assert result["judge_range_max"] is None
    assert result["judge_range_mean"] is None


def test_c5_stats_counts_traceable_and_fallbacks() -> None:
    indexed = {"DOC-1"}
    rows = [
        ("cited_llm", ["DOC-1"]),
        ("cited_llm", ["MISSING"]),
        ("slot", ["DOC-1"]),
        ("fallback", []),
    ]
    result = _c5_stats(rows, indexed)
    assert result["llm_attempts"] == 4
    assert result["llm_traceable"] == 1
    assert result["fallbacks"] == 3
    assert result["citation_validity"] == 0.25


def test_c5_stats_empty_is_null() -> None:
    result = _c5_stats([], set())
    assert result["citation_validity"] is None
    assert result["llm_attempts"] == 0
