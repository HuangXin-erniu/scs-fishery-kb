"""Deterministic grounded synthesis over AnswerContract slots and clauses."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .contract import AnswerContract

CITATION_RE = re.compile(r"\[[A-Za-z0-9][A-Za-z0-9_-]*(?:\s+[^\]]+)?\]")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


@dataclass(frozen=True)
class SynthesizedAnswer:
    """Coherent, strictly cited synthesis built deterministically from an AnswerContract."""

    answerability: str
    text: str
    conclusion: str
    details: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    channels: tuple[str, ...] = ()
    citations: tuple[str, ...] = ()
    grounded_verified: bool = True
    summary_source: str = "deterministic_synthesis"


def _normalize_clause(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _dedup_key(text: str) -> str:
    stripped = CITATION_RE.sub("", text)
    return re.sub(r"[\s，,。；;：:（）()\[\]“”]+", "", stripped)


def _format_channel_items(contract: AnswerContract) -> tuple[str, ...]:
    items: list[str] = []
    for ch in contract.channel:
        label = f"{ch.name}（{ch.hint}）" if ch.hint else ch.name
        if label and label not in items:
            items.append(label)
    if (contract.answerability == "abstain" or contract.gap) and not items:
        items.append("属地渔业主管部门或渔政渔港监督机构；省级农业农村厅。")
    return tuple(items)


def synthesize_contract(
    contract: AnswerContract,
    *,
    max_details: int = 3,
) -> SynthesizedAnswer:
    """Synthesize a concise grounded summary while preserving every citation and gap."""
    source_parts = [
        contract.conclusion,
        *contract.conditions,
        *(slot.text for slot in contract.slots),
        *(f"{num.value}{num.unit}" for num in contract.numbers),
    ]
    allowed_nums = set(NUMBER_RE.findall(" ".join(source_parts)))

    seen_keys: set[str] = set()
    conclusion = _normalize_clause(contract.conclusion)
    if conclusion and not CITATION_RE.search(conclusion) and contract.slots:
        lead_slot = contract.slots[0]
        if lead_slot.doc_id:
            conclusion = f"{conclusion} {lead_slot.label()}"
    if conclusion:
        seen_keys.add(_dedup_key(conclusion))

    details: list[str] = []
    for cond in contract.conditions:
        cleaned = _normalize_clause(cond)
        key = _dedup_key(cleaned)
        if not cleaned or not key or key in seen_keys or not CITATION_RE.search(cleaned):
            continue
        seen_keys.add(key)
        details.append(cleaned)
        if len(details) >= max_details:
            break

    if len(details) < max_details:
        for slot in contract.slots:
            cleaned = _normalize_clause(slot.text)
            if not cleaned:
                continue
            if slot.doc_id and not CITATION_RE.search(cleaned):
                cleaned = f"{cleaned} {slot.label()}"
            key = _dedup_key(cleaned)
            if not key or key in seen_keys or not CITATION_RE.search(cleaned):
                continue
            seen_keys.add(key)
            details.append(cleaned)
            if len(details) >= max_details:
                break

    lines: list[str] = []
    if contract.answerability == "abstain":
        lines.append("证据不足，无法从已收录语料给出完整结论。")
    elif conclusion:
        lines.append(f"结论：{conclusion}")

    for detail in details:
        lines.append(f"要点：{detail}")

    if contract.as_of and contract.as_of.declared:
        basis = f"（{contract.as_of.basis}）" if contract.as_of.basis else ""
        lines.append(f"时效口径：{contract.as_of.declared}{basis}")

    gaps = tuple(_normalize_clause(g) for g in contract.gap if _normalize_clause(g))
    for gap in gaps:
        lines.append(f"缺口：{gap}")

    channels = _format_channel_items(contract)
    if channels:
        lines.append(f"渠道：{'；'.join(channels)}")

    rendered = "\n".join(lines).strip()
    affirmative = [line for line in (conclusion, *details) if line]
    citations_ok = all(CITATION_RE.search(line) for line in affirmative)
    rendered_nums = set(NUMBER_RE.findall(" ".join(affirmative)))
    nums_ok = rendered_nums.issubset(allowed_nums)
    verified = bool(rendered) and citations_ok and nums_ok
    if not verified and contract.body:
        rendered = contract.body

    all_citations = tuple(dict.fromkeys(CITATION_RE.findall(rendered)))
    return SynthesizedAnswer(
        answerability=contract.answerability,
        text=rendered,
        conclusion=conclusion,
        details=tuple(details),
        gaps=gaps,
        channels=channels,
        citations=all_citations,
        grounded_verified=verified,
    )
