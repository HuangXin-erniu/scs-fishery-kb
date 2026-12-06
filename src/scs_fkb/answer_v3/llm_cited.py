"""LLM answer arm with per-sentence citations.

The model must return JSON of the form::

    {"sentences": [{"text": "...", "citations": ["<chunk_id>"], "quote": "..."}],
     "gaps": ["..."]}

Every sentence is checked by :mod:`scs_fkb.answer_v3.validate`. A failed answer
is returned with its errors so the caller can fall back to the deterministic
slot arm; the module never drops an unchecked sentence silently.

The current judge model (``iceman-contributor-free``) is a reasoning model: at a
1600-token budget it spends the whole allowance on hidden reasoning and returns
an empty ``content``. The cited arm therefore asks for ``DEFAULT_MAX_TOKENS`` and
the transport escalates the budget when a completion comes back empty.

Wiring into ``AnswerService`` behind ``SCS_FKB_ANSWER_ARM=auto`` is a later
stage; this module is dormant until then.
"""

from __future__ import annotations

import os
from typing import Any

from ..llm import LLMClient, LLMError, parse_json_object

DEFAULT_MAX_TOKENS = 4096
MIN_MAX_TOKENS = 1024

SYSTEM = (
    "你是渔业法规与海洋环境知识助手。只能使用给定证据回答。\n"
    "硬性要求：\n"
    "1) 每个句子必须给出 citations，且只能逐字使用证据方括号 [] 内原样出现的 "
    "chunk_id，不得改写、不得拼接文档号或页码；\n"
    "2) quote 必须逐字复制所引 chunk 中连续出现的原文（至少 12 个字符），"
    "不得改写、概括或翻译；\n"
    "3) 至少输出一个 sentence；证据不足时先写已确认的句子，再在 gaps 中写明缺口；\n"
    "4) 不得编造证据中不存在的事实、数字或条款编号。\n"
    '只输出 JSON：{"sentences":[{"text":"……","citations":["<chunk_id>"],'
    '"quote":"原文"}],"gaps":["……"]}'
)

MAX_ITEMS = 8


def _max_tokens() -> int:
    """Cited-arm budget; overridable for providers with a different budget."""
    raw = os.environ.get("SCS_FKB_CITED_MAX_TOKENS", "").strip()
    if not raw:
        return DEFAULT_MAX_TOKENS
    try:
        return max(MIN_MAX_TOKENS, int(raw))
    except ValueError:
        return DEFAULT_MAX_TOKENS


def context_block(pack: Any, limit: int = MAX_ITEMS) -> tuple[str, dict[str, str]]:
    """Render the first evidence items and return the chunk-id to text map."""
    lines: list[str] = []
    chunks: dict[str, str] = {}
    for item in list(getattr(pack, "items", []) or [])[:limit]:
        chunk = item.chunk
        chunk_id = str(chunk.chunk_id)
        chunks[chunk_id] = str(chunk.text)
        lines.append(f"[{chunk_id}] {chunk.doc_id} §{chunk.section or chunk.page}: {chunk.text}")
    return "\n".join(lines), chunks


def _parse_reply(
    reply: str,
    client: LLMClient,
    messages: list[dict[str, str]],
    budget: int,
) -> dict[str, Any] | None:
    """Parse the reply, asking once for a JSON-only repair when it is malformed."""
    try:
        return parse_json_object(reply)
    except LLMError:
        pass
    try:
        repaired = client.chat(
            messages
            + [
                {"role": "assistant", "content": reply},
                {
                    "role": "user",
                    "content": "上一条不是合法 JSON。请只输出合法 JSON，"
                    "字符串内不要使用英文双引号。",
                },
            ],
            max_tokens=budget,
            stage="cited_json_repair",
        )
        return parse_json_object(repaired)
    except LLMError:
        return None


def _repair(
    client: LLMClient,
    messages: list[dict[str, str]],
    reply: str,
    errors: list[str],
    chunks: dict[str, str],
    budget: int,
) -> tuple[dict[str, Any], bool, list[str]] | None:
    """Send the validation errors back once and re-validate the correction."""
    from .validate import validate_answer

    detail = "\n".join(f"- {error}" for error in errors[:6])
    try:
        repaired = client.chat(
            messages
            + [
                {"role": "assistant", "content": reply},
                {
                    "role": "user",
                    "content": f"上面的 JSON 未通过校验：\n{detail}\n"
                    "请逐条修正后只输出合法 JSON：citations 只能逐字使用证据 [] 内的 "
                    "chunk_id，quote 必须逐字复制原文，且至少保留一个句子。",
                },
            ],
            max_tokens=budget,
            stage="cited_repair",
        )
        payload = parse_json_object(repaired)
    except LLMError:
        return None
    ok, repaired_errors = validate_answer(payload, chunks)
    return payload, ok, repaired_errors


def answer_with_citations(
    question: str,
    pack: Any,
    client: LLMClient,
    *,
    max_items: int = MAX_ITEMS,
) -> dict[str, Any]:
    """Ask the model for a cited answer and validate it.

    Returns ``{"ok": bool, "errors": [...], "payload": {...}, "texts": {...}}``.
    """
    context, chunks = context_block(pack, max_items)
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"问题：{question}\n\n证据：\n{context}\n\n按 JSON 输出。"},
    ]
    budget = _max_tokens()
    reply = client.chat(messages, max_tokens=budget, stage="cited")
    payload = _parse_reply(reply, client, messages, budget)
    if payload is None:
        return {
            "ok": False,
            "errors": ["invalid json after repair"],
            "payload": {},
            "texts": chunks,
        }

    from .validate import validate_answer

    ok, errors = validate_answer(payload, chunks)
    if not ok:
        repaired = _repair(client, messages, reply, errors, chunks, budget)
        if repaired is not None:
            payload, ok, errors = repaired
    return {"ok": ok, "errors": errors, "payload": payload, "texts": chunks}


def render(payload: dict[str, Any], labels: dict[str, str] | None = None) -> str:
    """Render validated sentences with ``[doc §section]`` citations and gaps."""
    labels = labels or {}
    lines: list[str] = []
    for sentence in payload.get("sentences") or []:
        text = str(sentence.get("text") or "").strip().rstrip("。；;")
        citations = [labels.get(str(item), str(item)) for item in sentence.get("citations") or []]
        suffix = "".join(f"[{citation}]" for citation in citations)
        lines.append(f"{text}{suffix}。")
    for gap in payload.get("gaps") or []:
        lines.append(f"缺口：{gap}")
    return "\n".join(lines)
