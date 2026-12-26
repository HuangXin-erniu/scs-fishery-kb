from __future__ import annotations

from pathlib import Path

import yaml

from scs_fkb.captain_cards import (
    card_text,
    cards_by_category,
    load_cards,
    load_categories,
    rank_cards,
    search_cards,
)

ROOT = Path(__file__).resolve().parents[1]


def test_cards_schema_and_categories() -> None:
    cards = load_cards()
    categories = load_categories()
    assert len(categories) == 6
    category_ids = {item["id"] for item in categories}
    assert 20 <= len(cards) <= 40
    ids = [card["id"] for card in cards]
    assert len(ids) == len(set(ids))
    for card in cards:
        assert card["id"].startswith("CAP-")
        assert card["category"] in category_ids
        assert card["title"] and card["conclusion"] and card["keywords"]
        assert card.get("evidence")
        for evidence in card["evidence"]:
            assert evidence.get("doc_id") or evidence.get("url") or evidence.get("title")
            assert evidence.get("quote") or evidence.get("note") or evidence.get("title")


def test_card_text_includes_facts_and_evidence() -> None:
    card = next(item for item in load_cards() if item["id"] == "CAP-001")
    text = card_text(card)
    assert "5 月 1 日 12 时" in card["conclusion"]
    assert "POL-GX-CLOSURE-206" in text and "8 月 16 日 12 时" in text


def test_core_question_ranking() -> None:
    expected = {
        "南海区伏季休渔从什么时候开始、到什么时候结束？": "CAP-001",
        "休渔期钓具渔船可以出海吗？": "CAP-002",
        "休渔期间渔船可以跨省、跨市休渔吗？": "CAP-004",
        "我的船籍港在广东，能申请 2026 年伏季休渔期间按作业类型的专项捕捞许可吗？": "CAP-005",
        "海洋渔业捕捞许可证能用几年？": "CAP-007",
        "没有捕捞许可证就出海捕鱼，会怎么处罚？": "CAP-008",
        "有效期内的渔业船员证书损坏或丢失了，该怎么补办？": "CAP-009",
        "南海区拖网网囊的最小网目尺寸是多少？": "CAP-013",
        "南海区刺网的最小网目尺寸是怎么规定的？": "CAP-014",
        "大中型渔船和小型渔船进出渔港报告的时限有什么不同？": "CAP-018",
        "我有海洋捕捞许可证的渔船，可以用鱼竿带游客钓鱼吗？": "CAP-021",
    }
    for question, card_id in expected.items():
        ranked = rank_cards(question)
        assert ranked, question
        assert card_id in [card["id"] for _, card in ranked[:3]], (question, ranked[:3])


def test_search_category_filter_and_empty() -> None:
    cards = search_cards("休渔", category="closure", limit=10)
    assert cards and all(card["category"] == "closure" for card in cards)
    assert search_cards("完全无关的话题xyz", limit=5) == []
    groups = cards_by_category(selected="crew")
    assert len(groups) == 1 and groups[0]["id"] == "crew"
    assert groups[0]["cards"] and all(
        card["category"] == "crew" for card in groups[0]["cards"]
    )


def test_task_and_rubric_files_load() -> None:
    tasks = yaml.safe_load(
        (ROOT / "configs" / "captain-selfcheck" / "tasks.yaml").read_text(encoding="utf-8")
    )
    rubric = yaml.safe_load(
        (ROOT / "configs" / "captain-selfcheck" / "rubric.yaml").read_text(encoding="utf-8")
    )
    assert len(tasks["tasks"]) == 30
    assert tasks["status"] == "draft" and rubric["status"] == "draft"
    assert rubric["evaluation"]["v0_1_targets"]["pass_count_min"] == 27
    assert "不进入 29 项验收门禁" in tasks["scope"]["description"]
