"""LLM answer arm with per-sentence citations.

The model must return JSON of the form::

    {"sentences": [{"text": "...", "citations": ["<chunk_id>"], "quote": "..."}],
     "gaps": ["..."]}

Every sentence is checked by :mod:`scs_fkb.answer_v3.validate`. A failed answer
is returned with its errors so the caller can fall back to the deterministic
slot arm; the module never drops an unchecked sentence silently.

Wiring into ``AnswerService`` behind ``SCS_FKB_ANSWER_ARM=auto`` is a later
stage; this module is dormant until then.
"""

from __future__ import annotations

from typing import Any

from ..llm import LLMClient, LLMError, parse_json_object

SYSTEM = (
    "你是渔业法规与海洋环境知识助手。只能使用给定证据回答；每个句子必须给出"
    "所依据的 chunk_id 与原文引文；证据不足时在 gaps 中写明缺口，不要编造。\n"
    '只输出 JSON：{"sentences":[{"text":"……","citations":["<chunk_id>"],'
    '"quote":"原文"}],"gaps":["……"]}'
)
MAX_ITEMS = 8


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
    reply = client.chat(messages, max_tokens=1600, stage="cited")
    payload = None
    for attempt in range(2):
        try:
            payload = parse_json_object(reply)
            break
        except LLMError as exc:
            if attempt == 1:
                return {
                    "ok": False,
                    "errors": [f"invalid json: {exc}"],
                    "payload": {},
                    "texts": chunks,
                }
            reply = client.chat(
                messages
                + [
                    {
                        "role": "user",
                        "content": "上一条不是合法 JSON。请只输出合法 JSON，"
                        "字符串内不要使用英文双引号。",
                    }
                ],
                max_tokens=1600,
                stage="cited_repair",
            )
    from .validate import validate_answer

    ok, errors = validate_answer(payload, chunks)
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
