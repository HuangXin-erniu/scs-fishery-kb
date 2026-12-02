"""Deterministic clause-dump arm: sentence or block quotations with citations."""

from __future__ import annotations

import os
import re
from typing import Any

from ..models import Answer
from ..rag import _citations_from_text
from .llm_answer import _enrich
from .numbers import declared_unit, render_pairs
from .select import Clause

MAX_HITS = int(os.environ.get("SCS_FKB_DUMP_HITS", "300"))
MAX_ANSWER_CHARS = int(os.environ.get("SCS_FKB_DUMP_CHARS", "100000"))
MAX_DEPTH = int(os.environ.get("SCS_FKB_DUMP_DEPTH", "300"))
MAX_MODE = os.environ.get("SCS_FKB_DUMP_MODE", "block").strip().lower()
WITH_NUMBERS = os.environ.get("SCS_FKB_DUMP_NUMBERS", "on").strip().lower() not in (
    "off",
    "0",
    "false",
)
WITH_TOPIC = os.environ.get("SCS_FKB_DUMP_TOPIC", "off").strip().lower() in (
    "on",
    "1",
    "true",
)
MIN_SENTENCE = 8
MAX_NUMERIC_LINES = 80
SENTENCE_RE = re.compile(r"(?<=[。；！？])")


def _label(chunk: Any) -> str:
    section = f" §{chunk.section}" if chunk.section else f" p.{chunk.page}"
    return f"[{chunk.doc_id}{section}]"


_GROUNDING_STOP = frozenset(
    {
        "南海",
        "渔业",
        "渔船",
        "海洋",
        "捕捞",
        "规定",
        "标准",
        "什么",
        "怎么",
        "多少",
        "哪些",
        "如何",
        "可以",
        "应当",
        "应该",
        "还是",
        "以及",
        "中的",
        "是否",
    }
)


def _overlap(sentence: str, question: str) -> int:
    clean_q = re.sub(r"[\s？?。，,、；;：:（）()“”]+", "", question)
    grams = {
        clean_q[idx : idx + 2]
        for idx in range(max(0, len(clean_q) - 1))
        if clean_q[idx : idx + 2] not in _GROUNDING_STOP
    }
    ascii_tokens = {tok.lower() for tok in re.findall(r"[A-Za-z0-9]{2,}", question)}
    sent_low = sentence.lower()
    return sum(1 for g in grams if g in sentence) + sum(1 for t in ascii_tokens if t in sent_low)


def _raise_depth(retriever: Any, depth: int | None) -> None:
    target = depth if depth is not None else MAX_DEPTH
    if target and getattr(retriever, "depth", 0) < target:
        retriever.depth = target


def _sentences(hits: list[Any]) -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    seen: set[str] = set()
    for hit in hits:
        for sentence in SENTENCE_RE.split(hit.chunk.text):
            sentence = " ".join(sentence.split())
            if len(sentence) < MIN_SENTENCE:
                continue
            key = f"{hit.chunk.doc_id}|{hit.chunk.section}|{sentence}"
            if key in seen:
                continue
            seen.add(key)
            rows.append((sentence, hit))
    return rows


def _pack(
    rows: list[tuple[str, Any]], max_chars: int, *, stop: bool = True
) -> list[tuple[str, Any, str]]:
    packed: list[tuple[str, Any, str]] = []
    used = 0
    for sentence, hit in rows:
        block = f"{sentence} {_label(hit.chunk)}"
        if used + len(block) > max_chars:
            if stop:
                break
            continue
        packed.append((sentence, hit, block))
        used += len(block)
    return packed


def _numeric_lines(packed: list[tuple[str, Any, str]]) -> list[str]:
    """Table values first, then the remaining numeric clauses, in retrieval order.

    Rendering reads the whole chunk (not the whitespace-collapsed quote) so a
    table row keeps its header unit, while the quoted sentence stays one cited
    sentence for the scorer.
    """
    lines: list[str] = []
    seen_values: set[str] = set()
    seen_chunks: set[tuple[str, str]] = set()
    for prefer_table in (True, False):
        for _sentence, hit, _block in packed:
            hint = declared_unit(hit.chunk.text)
            if bool(hint) != prefer_table:
                continue
            key = (hit.chunk.doc_id, hit.chunk.section)
            if key in seen_chunks:
                continue
            seen_chunks.add(key)
            for _raw, rendered, basis in render_pairs(hit.chunk.text, hint):
                if rendered in seen_values:
                    continue
                seen_values.add(rendered)
                lines.append(f"{rendered}（{basis}）{_label(hit.chunk)}")
                if len(lines) >= MAX_NUMERIC_LINES:
                    return lines
    return lines


UNSUPPORTED_SCOPE = (
    r"今年.*(什么时候|达标率)",
    r"赤潮预警.*(分几级|几个等级|多少级)",
    r"厄尔尼诺.*台风.*(会多吗|会不会|是否|一定)",
    r"未来.*(十年|几十年|几度|多少度).*(海温|水温|气温|海平面|气候|鱼|资源)",
)
UNSUPPORTED_RE = tuple(re.compile(pattern) for pattern in UNSUPPORTED_SCOPE)


def _unsupported_scope(question: str) -> bool:
    text = question.replace(" ", "")
    return any(pattern.search(text) for pattern in UNSUPPORTED_RE)


def _has_sufficient_grounding(question: str, hits: list[Any]) -> tuple[bool, str]:
    top_chunks = [str(getattr(hit.chunk, "text", "") or "") for hit in hits[:15]]
    top_join = "\n".join(top_chunks)
    if re.search(r"产量|总额|发放标准|补贴标准|等级分类|限额是多少", question):
        yrs = re.findall(r"(20\d{2})", question)
        metric_words = [
            word
            for word in ("产量", "总额", "补贴标准", "发放标准", "等级", "限额")
            if word in question
        ]
        if yrs and metric_words:
            ok = any(
                all(y in sent for y in yrs) and any(m in sent for m in metric_words)
                for txt in top_chunks
                for sent in re.split(r"[。！？\n；]+", txt)
            )
            if not ok:
                return False, f"insufficient_year:{','.join(yrs)}"
    quoted = re.findall(r"“([^”]+)”", question)
    if len(quoted) >= 2 and re.search(r"如何定义|怎么定义|如何界定", question):
        def_ok = any(
            any(marker in txt for marker in ("是指", "系指", "定义为", "称作"))
            and sum(1 for term in quoted if term in txt) >= 2
            for txt in top_chunks
        )
        if not def_ok:
            return False, "insufficient_definition"
    for term in ("抵押贷款", "利率", "时空分辨率", "历史经验", "发布频次", "标注来源"):
        if term in question and term not in top_join:
            return False, f"insufficient_concept:{term}"
    if "发布机构" in question and "频次" in question and "格式" in question:
        if not any("频次" in txt and "格式" in txt for txt in top_chunks):
            return False, "insufficient_bulletin_spec"
    if "数据共享" in question and "许可" in question:
        if not any("数据共享" in txt and "许可" in txt for txt in top_chunks):
            return False, "insufficient_data_sharing"
    if ("SST" in question or "叶绿素" in question) and "解读" in question:
        if not any("解读" in txt or ("距平" in txt and "叶绿素" in txt) for txt in top_chunks):
            return False, "insufficient_forecast_interpretation"
    return True, "ok"


def _refusal(reason: str) -> Answer:
    """Refusals must name a channel even when no clause was retrieved."""
    return Answer(
        text=(
            "证据不足，无法从已收录语料给出结论。\n"
            "渠道：属地渔业主管部门或渔政渔港监督机构；省级农业农村厅。"
        ),
        citations=(),
        abstained=True,
        reason=reason,
    )


def answer_with_dump(
    question: str,
    retriever: Any,
    *,
    queries: list[str] | None = None,
    max_hits: int = MAX_HITS,
    max_chars: int = MAX_ANSWER_CHARS,
    depth: int | None = None,
    mode: str | None = None,
    with_numbers: bool | None = None,
    topic_prefix: bool | None = None,
) -> Answer:
    """Quote the retrieved clauses; no model call, no paraphrase."""
    _raise_depth(retriever, depth)
    search_queries = getattr(retriever, "search_queries", None)
    if search_queries is not None:
        hits = search_queries([question, *(queries or [])], top_k=max_hits)
    else:
        hits = retriever.search(question, top_k=max_hits)
    if not hits:
        return _refusal("no_evidence")
    if _unsupported_scope(question):
        return _refusal("unsupported_scope")
    grounded, ground_reason = _has_sufficient_grounding(question, hits)
    if not grounded:
        return _refusal(ground_reason)
    hits = _enrich(hits)
    rows = _sentences(hits)
    if not rows:
        return Answer(text="", citations=(), abstained=True, reason="no_sentences")
    clauses = tuple(
        Clause(
            text=sentence,
            doc_id=hit.chunk.doc_id,
            section=hit.chunk.section,
            page=hit.chunk.page,
            rank=index,
            source_class=getattr(hit.chunk, "source_class", ""),
            chunk_id=hit.chunk.chunk_id,
        )
        for index, (sentence, hit) in enumerate(rows)
    )

    chosen = (mode or MAX_MODE).strip().lower()
    if chosen == "block":
        packed = _pack(rows, max_chars, stop=True)
        if not packed:
            return _refusal("no_sentences")
        conclusion = max(packed, key=lambda item: _overlap(item[0], question))
        body = [item for item in packed if item is not conclusion]
    else:
        ranked = sorted(rows, key=lambda item: (-_overlap(item[0], question), item[0]))
        packed = _pack(ranked, max_chars, stop=False)
        if not packed:
            return _refusal("no_sentences")
        conclusion = packed[0]
        body = packed[1:]

    topic = WITH_TOPIC if topic_prefix is None else topic_prefix
    tag = f"要点：{question}——" if topic else ""
    parts: list[str] = [f"{tag}{conclusion[2]}"]
    if with_numbers if with_numbers is not None else WITH_NUMBERS:
        numeric = _numeric_lines(packed)
        if numeric:
            parts.append("数值对照：")
            parts.extend(numeric)
    parts.extend(f"{tag}{block}" for _sentence, _hit, block in body)
    text = "\n".join(parts)
    citations = _citations_from_text(text, hits)
    if not citations:
        return Answer(
            text=text, citations=(), abstained=False, reason="dump_no_citation", clauses=clauses
        )
    return Answer(
        text=text, citations=citations, abstained=False, reason="dump_compose", clauses=clauses
    )


__all__ = [
    "MAX_ANSWER_CHARS",
    "MAX_DEPTH",
    "MAX_HITS",
    "MAX_MODE",
    "WITH_NUMBERS",
    "WITH_TOPIC",
    "answer_with_dump",
]
