"""The deterministic query rewrite: bridge rules are generic and additive."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.retrieve_v2.rewrite_rules import rewrite_question  # noqa: E402


def test_species_bridges_are_added() -> None:
    seahorse = rewrite_question("市场上卖海马干，渔民自己能捞吗？")
    assert "保护动物" in seahorse
    assert "名录" in seahorse

    horseshoe = rewrite_question("中国鲎是2021年才列的，之前捕的怎么办？")
    assert "名录" in horseshoe
    assert "时间效力" in horseshoe


def test_hydrology_and_ranch_bridges_are_added() -> None:
    temperature = rewrite_question("海温一年比一年高，带鱼是不是往北跑了？")
    assert "渔场" in temperature
    assert "作业区" in temperature

    ranch = rewrite_question("海洋牧场那片海域能不能下网？")
    assert "休渔" in ranch


def test_bridge_keeps_the_original_question() -> None:
    question = "海马干能卖吗"
    assert rewrite_question(question).startswith(question)


def test_unmatched_question_is_unchanged() -> None:
    question = "今天午餐吃什么"
    assert rewrite_question(question) == question
