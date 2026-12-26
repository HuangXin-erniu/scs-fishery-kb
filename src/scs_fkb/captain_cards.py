"""Curated captain self-check cards and lightweight question matching.

The cards are a human-reviewable, citation-bearing surface for the
pre-departure compliance wedge. They are intentionally separate from the
512-question acceptance instrument and from the free-form answer arm.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CARDS = REPO_ROOT / "configs" / "captain-selfcheck" / "cards.yaml"

_WS_RE = re.compile(r"\s+")
_WORD_RE = re.compile(r"[^\w\u4e00-\u9fff]+")


def _norm(text: Any) -> str:
    return _WS_RE.sub("", str(text or "")).lower()


def _bigrams(text: Any) -> set[str]:
    cleaned = _WORD_RE.sub("", _norm(text))
    return {cleaned[index : index + 2] for index in range(max(0, len(cleaned) - 1))}


def load_card_document(
    path: Path | str | None = None,
) -> dict[str, Any]:
    source = Path(path) if path else DEFAULT_CARDS
    return yaml.safe_load(source.read_text(encoding="utf-8")) or {}


def load_cards(path: Path | str | None = None) -> list[dict[str, Any]]:
    return list(load_card_document(path).get("cards") or [])


def load_categories(path: Path | str | None = None) -> list[dict[str, str]]:
    return list(load_card_document(path).get("categories") or [])


def card_text(card: dict[str, Any]) -> str:
    """Return all user-visible knowledge fields of one card for checks/display."""
    parts: list[str] = []
    for key in ("title", "conclusion", "deadline", "channel"):
        value = card.get(key)
        if value:
            parts.append(str(value))
    for key in ("conditions", "steps"):
        values = card.get(key) or []
        if isinstance(values, list):
            parts.extend(str(value) for value in values)
        else:
            parts.append(str(values))
    for evidence in card.get("evidence") or []:
        if not isinstance(evidence, dict):
            parts.append(str(evidence))
            continue
        for key in ("doc_id", "section", "quote", "note", "title", "url"):
            if evidence.get(key):
                parts.append(str(evidence[key]))
    for keyword in card.get("keywords") or []:
        parts.append(str(keyword))
    return "\n".join(parts)


def score_card(question: str, card: dict[str, Any]) -> float:
    q = _norm(question)
    if not q:
        return 0.0
    score = 0.0
    for keyword in card.get("keywords") or []:
        nkw = _norm(keyword)
        if nkw and nkw in q:
            score += 4.0 + min(len(nkw), 8) * 0.6
    title = _norm(card.get("title"))
    ref_bigrams = _bigrams(title)
    q_bigrams = _bigrams(q)
    if title and title in q:
        score += 6.0
    if ref_bigrams and q_bigrams:
        score += len(ref_bigrams & q_bigrams) * 0.45
    conclusion_bigrams = _bigrams(card.get("conclusion"))
    if conclusion_bigrams and q_bigrams:
        score += len(conclusion_bigrams & q_bigrams) * 0.18
    return round(score, 4)


def rank_cards(
    question: str,
    cards: list[dict[str, Any]] | None = None,
    *,
    category: str | None = None,
) -> list[tuple[float, dict[str, Any]]]:
    pool = cards if cards is not None else load_cards()
    if category:
        pool = [card for card in pool if card.get("category") == category]
    ranked = [(score_card(question, card), card) for card in pool]
    ranked = [item for item in ranked if item[0] > 0]
    ranked.sort(key=lambda item: (-item[0], str(item[1].get("id") or "")))
    return ranked


def search_cards(
    question: str,
    cards: list[dict[str, Any]] | None = None,
    *,
    category: str | None = None,
    limit: int = 7,
) -> list[dict[str, Any]]:
    ranked = rank_cards(question, cards=cards, category=category)
    return [card for _, card in ranked[:limit]]


def cards_by_category(
    cards: list[dict[str, Any]] | None = None,
    categories: list[dict[str, str]] | None = None,
    *,
    selected: str | None = None,
) -> list[dict[str, Any]]:
    """Group cards in category order for the browsable page."""
    pool = cards if cards is not None else load_cards()
    category_list = categories if categories is not None else load_categories()
    groups: list[dict[str, Any]] = []
    for item in category_list:
        cid = str(item.get("id") or "")
        if selected and cid != selected:
            continue
        members = [card for card in pool if card.get("category") == cid]
        if members:
            groups.append({"id": cid, "title": item.get("title") or cid, "cards": members})
    return groups


__all__ = [
    "DEFAULT_CARDS",
    "card_text",
    "cards_by_category",
    "load_card_document",
    "load_cards",
    "load_categories",
    "rank_cards",
    "score_card",
    "search_cards",
]
