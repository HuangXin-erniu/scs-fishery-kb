"""Sentence-level checks for LLM answers that must stay traceable to evidence.

The module is intentionally pure: it takes the parsed LLM payload and a
``{chunk_id: chunk_text}`` map, and returns ``(ok, errors)``. The service wires
it behind ``SCS_FKB_ANSWER_ARM=auto`` in a later stage; until then the module is
exercised only by tests and must not be imported by the slot arm.
"""

from __future__ import annotations

import re
from typing import Any

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
#: Punctuation that OCR, markdown and model formatting routinely add or drop.
#: It is ignored when matching a quote so that a verbatim quote still verifies.
_QUOTE_NOISE = re.compile(r"[\s，,。.！!？?：:；;、“”‘’\"'（）()《》〈〉【】\[\]{}<>—\-…·~`|｜]")


def normalize(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def normalize_quote(text: str) -> str:
    """Drop punctuation so a verbatim quote still matches after formatting drift."""
    return _QUOTE_NOISE.sub("", text or "")


def numbers(text: str) -> set[str]:
    return set(_NUMBER_RE.findall(text or ""))


def validate_answer(payload: dict[str, Any], chunks: dict[str, str]) -> tuple[bool, list[str]]:
    """Return ``(ok, errors)`` for a parsed ``{sentences:[...]}`` payload."""
    errors: list[str] = []
    sentences = payload.get("sentences") or []
    if not isinstance(sentences, list) or not sentences:
        return False, ["no sentences"]
    for index, sentence in enumerate(sentences, start=1):
        if not isinstance(sentence, dict):
            errors.append(f"sentence {index}: not an object")
            continue
        text = str(sentence.get("text") or "").strip()
        citations = [str(item) for item in sentence.get("citations") or [] if str(item).strip()]
        quote = str(sentence.get("quote") or "").strip()
        if not text:
            errors.append(f"sentence {index}: empty text")
        if not citations:
            errors.append(f"sentence {index}: no citation")
            continue
        unknown = [item for item in citations if item not in chunks]
        if unknown:
            errors.append(f"sentence {index}: unknown citations {unknown}")
            continue
        cited = " ".join(chunks[item] for item in citations)
        if not quote:
            errors.append(f"sentence {index}: no quote")
        elif normalize_quote(quote) not in normalize_quote(cited):
            errors.append(f"sentence {index}: quote not found in cited text")
        ungrounded = [number for number in numbers(text) if number not in numbers(cited)]
        if ungrounded:
            errors.append(f"sentence {index}: numbers not grounded {ungrounded}")
    return (not errors), errors
