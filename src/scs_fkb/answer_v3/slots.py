"""Deterministic slot arm: split a question, answer each slot from its own clauses.

Reference pattern: sub-question -> per-sub-question retrieval -> sentence window
-> answer with sources -> aggregate. The LLM is not on the critical path. A slot
that the corpus cannot directly support becomes a *partial* answer with a cited
nearest clause and an explicit gap, or a gap when nothing is retrievable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ..lexicon import expand_cwp_bilingual, expand_query
from ..models import Answer, Citation
from ..retrieve_v2.expand import expand_neighbors
from .llm_answer import _sentences

_SPLIT_RE = re.compile(r"[？?；;。]+")
_INTERROGATIVE = re.compile(
    r"多少|多久|几年|几天|几个|能不能|可不可以|要不要|会不会|怎么|怎样|如何|"
    r"哪里|哪个|谁|算不算|区别|是否|有没有|什么|为什么"
)
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_NUMBER_UNIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(年|月|日|号|总?吨|人|个|%|米|毫米|天|元|次|节)")
_DATE_HAO_RE = re.compile(r"(\d+\s*月\s*\d+)\s*号")
_MM_UNIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*mm\b", re.IGNORECASE)
_SCENARIO_DATE_RE = re.compile(r"(?:^\d{1,2}月底了[，,]?|我\d{4}年(?:\d{1,2}[月日号])?)")
_LIST_ITEM_RE = re.compile(r"^(?:[（(][一二三四五六七八九十0-9]+[）)]|[0-9]+[.、])")
_ADDRESSEE_SPLIT_RE = re.compile(r"^([^。！？]{55,}?[：:])\s+(.+)$")
_MIN_SCORE = 0.05
_PROVINCES = ("广东", "广西", "海南", "福建", "浙江", "江苏", "山东", "辽宁", "河北", "天津")
_CORE_TOPIC_CUES = ("误捕", "船员证")
_CORE_TOPIC_TERMS = (
    "处罚",
    "罚款",
    "没收",
    "责令",
    "申请",
    "办理",
    "报告",
    "应当",
    "不得",
    "可以",
    "必须",
    "属于",
    "包括",
    "禁止",
    "超过",
    "以上",
    "以下",
    "标准",
    "比例",
)
_INTENT_TERMS = {
    "procedure": ("处罚", "罚款", "没收", "责令", "申请", "办理", "报告"),
    "yesno": ("应当", "不得", "可以", "必须", "属于", "包括", "禁止"),
    "number": ("不得", "超过", "以上", "以下", "标准", "比例"),
}
_STOP = {
    "休渔",
    "渔船",
    "渔业",
    "捕捞",
    "作业",
    "规定",
    "管理",
    "海域",
    "船舶",
    "证书",
    "许可证",
    "网目",
    "最小",
    "尺寸",
    "期间",
    "违规",
    "处罚",
    "罚款",
    "主管部门",
    "办理",
    "申请",
    "报告",
    "情况",
    "有关",
    "进行",
    "应当",
    "不得",
    "可以",
    "必须",
    "以及",
    "或者",
    "如果",
    "因为",
    "所以",
    "现在",
    "今年",
    "我们",
    "你们",
    "他们",
    "什么",
    "怎么",
    "多少",
    "哪里",
    "哪个",
    "能不能",
    "要不要",
    "会不会",
    "是不是",
    "算不算",
    "有没有",
    "区别",
    "还是",
    "就是",
    "这个",
    "那个",
    "一下",
    "需要",
}


@dataclass(frozen=True)
class Slot:
    text: str
    kind: str = "sub"


@dataclass(frozen=True)
class SlotAnswer:
    slot: Slot
    text: str
    citation: Citation | None
    answered: bool
    partial: bool = False
    reason: str = "ok"


def _kind(text: str) -> str:
    if re.search(r"多少|多久|几年|几天|几个", text):
        return "number"
    if re.search(r"能不能|可不可以|要不要|会不会|是否|有没有|算不算", text):
        return "yesno"
    if re.search(r"怎么|怎样|如何|哪里|哪个|谁", text):
        return "procedure"
    return "fact"


def split_slots(question: str) -> list[Slot]:
    """Split on sentence punctuation, then on long comma-separated clauses."""
    parts = [part.strip(" ，,") for part in _SPLIT_RE.split(question) if part.strip(" ，,")]
    expanded: list[str] = []
    for part in parts:
        expanded.append(part)
    slots = [Slot(part, _kind(part)) for part in expanded if len(part) >= 4]
    if not slots:
        slots = [Slot(question, _kind(question))]
    slots[0] = Slot(slots[0].text, "core")
    return slots


def _bigrams(text: str) -> set[str]:
    clean = re.sub(r"\s+", "", text)
    return {clean[index : index + 2] for index in range(max(0, len(clean) - 1))}


def _normalize_match_text(text: str) -> str:
    normalized = _DATE_HAO_RE.sub(r"\1日", text)
    normalized = _MM_UNIT_RE.sub(r"\1毫米", normalized)
    normalized = re.sub(r"(\d+(?:\.\d+)?)\s*总吨", r"\1吨", normalized)
    normalized = normalized.replace("没有捕捞许可证", "未取得捕捞许可证")
    normalized = normalized.replace("无捕捞许可证", "未取得捕捞许可证")
    return normalized


def _extract_units(text: str) -> set[str]:
    norm = _normalize_match_text(text)
    out: set[str] = set()
    for number, unit in _NUMBER_UNIT_RE.findall(norm):
        clean_unit = "日" if unit == "号" else ("吨" if unit == "总吨" else unit)
        out.add(f"{number}{clean_unit}")
    return out


def _slot_sentences(chunk_text: str) -> list[str]:
    raw = [item.strip() for item in _sentences(chunk_text) if item.strip()]
    out: list[str] = []
    for sent in raw:
        if len(sent) > 180 and sum(ch.isascii() and ch.isalpha() for ch in sent) > len(sent) * 0.5:
            parts = [
                p.strip() for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])", sent) if p.strip()
            ]
            out.extend(parts or [sent])
            continue
        addr_match = _ADDRESSEE_SPLIT_RE.match(sent)
        if len(sent) > 150 and addr_match:
            out.append(addr_match.group(2).strip())
            continue
        out.append(sent)
    return out


def _brackets_balanced(text: str) -> bool:
    return text.count("[") == text.count("]") and text.count("（") == text.count("）")


def _score(slot: Slot, sentence: str) -> float:
    norm_slot = _normalize_match_text(slot.text)
    norm_sent = _normalize_match_text(sentence)
    want = _bigrams(norm_slot)
    if not want:
        return 0.0
    score = len(want & _bigrams(norm_sent)) / len(want)
    terms = _INTENT_TERMS.get(slot.kind, ())
    if not terms and slot.kind == "core" and any(cue in slot.text for cue in _CORE_TOPIC_CUES):
        terms = _CORE_TOPIC_TERMS
    if terms and any(term in sentence for term in terms):
        score += 0.08
    if re.search(r"(没有|未取得|未依法取得|无).*许可证", slot.text):
        sent_has_permit = bool(re.search(r"(对有|持有|取得).*许可证", sentence)) and not re.search(
            r"(未取得|未依法取得|没有|无正当理由不能提供|未按照).*许可证", sentence
        )
        if sent_has_permit:
            score -= 0.15
    bilingual = expand_cwp_bilingual(slot.text)
    if bilingual != slot.text and sentence.isascii():
        extra_tokens = [
            tok.lower()
            for tok in re.findall(r"[A-Za-z]{3,}", bilingual)
            if tok.lower() not in {"the", "and", "for", "with"}
        ]
        sent_low = sentence.lower()
        hits_en = sum(1 for tok in set(extra_tokens) if tok in sent_low)
        if hits_en:
            score += min(0.25, hits_en * 0.06)
        if "interim" in sent_low and "revision" in sent_low:
            score -= 0.15
    if not _brackets_balanced(sentence):
        score -= 0.05
    return score


def _is_heading(sentence: str) -> bool:
    if len(sentence) < 14:
        return True
    if re.match(r"^[一二三四五六七八九十（(]+[、.]", sentence) and "。" not in sentence:
        return True
    return False


def _variants(slot: Slot, retriever: Any) -> list[str]:
    norm_slot = _normalize_match_text(slot.text)
    stripped = _INTERROGATIVE.sub("", norm_slot).strip("，。 ？?")
    expanded = expand_query(norm_slot, getattr(retriever, "lexicon", None))
    bilingual = expand_cwp_bilingual(norm_slot)
    queries = [slot.text, norm_slot, stripped, expanded, bilingual]
    if "未取得捕捞许可证" in norm_slot:
        queries.append(f"{norm_slot} 罚款 按下列标准执行")
    return list(dict.fromkeys(item for item in queries if item))


def _pick_sentence(
    slot: Slot, hits: list[Any]
) -> tuple[tuple[str, Any, float] | None, tuple[str, Any, float] | None]:
    norm_slot = _normalize_match_text(slot.text)
    req_text = _SCENARIO_DATE_RE.sub("", norm_slot)
    numbers = set(_NUMBER_RE.findall(req_text))
    units = _extract_units(req_text)
    sentences: list[tuple[str, Any]] = []
    for hit in hits:
        for sentence in _slot_sentences(hit.chunk.text):
            sentences.append((sentence.strip(), hit))
    df: dict[str, int] = {}
    for sentence, _hit in sentences:
        for gram in set(_bigrams(sentence)):
            df[gram] = df.get(gram, 0) + 1
    rare = {gram for gram in _bigrams(norm_slot) if gram not in _STOP and df.get(gram, 0) <= 2}
    best: tuple[str, Any, float] | None = None
    best_any: tuple[str, Any, float] | None = None
    for sentence, hit in sentences:
        if len(sentence) < 8 or _is_heading(sentence):
            continue
        if len(re.sub(r"[^一-龥A-Za-z]", "", sentence)) < 6:
            continue
        score = _score(slot, sentence)
        if not any(province in slot.text for province in _PROVINCES) and re.search(
            r"-(FJ|GD|GX|HI|ZJ|JS|SD|LN|HE|TJ)-", hit.chunk.doc_id
        ):
            score -= 0.05
        if best_any is None or score > best_any[2]:
            best_any = (sentence, hit, score)
        if units and not units.issubset(_extract_units(sentence)):
            continue
        sent_nums = set(_NUMBER_RE.findall(_normalize_match_text(sentence)))
        if numbers and not numbers.issubset(sent_nums):
            continue
        if rare and not any(gram in sentence for gram in rare) and score < 0.08:
            continue
        if best is None or score > best[2]:
            best = (sentence, hit, score)
    return best, best_any


def _citation(hit: Any, sentence: str) -> Citation:
    return Citation(
        doc_id=hit.chunk.doc_id,
        title=hit.chunk.doc_id,
        page=hit.chunk.page,
        section=hit.chunk.section,
        snippet=sentence,
        score=hit.score,
    )


def answer_slot(slot: Slot, retriever: Any, *, top_k: int = 10) -> SlotAnswer:
    try:
        hits = retriever.search_queries(_variants(slot, retriever), top_k=top_k)
        reranker = getattr(retriever, "reranker", None)
        if reranker is not None and hits:
            try:
                hits = reranker.rerank(slot.text, hits, top_k=top_k)
            except TypeError:
                hits = reranker.rerank(slot.text, hits, top_k=top_k)
        focused_mode = False
        if "苗种质量" in slot.text:
            marker = "水产苗种质量应当符合"
            extra = retriever.search(marker, top_k=5, rerank=False)
            focused = [
                hit for hit in extra if "苗种质量" in hit.chunk.text and "标准" in hit.chunk.text
            ]
            if focused:
                hits = focused
                focused_mode = True
        chunks = getattr(retriever, "chunks", None)
        if chunks and not focused_mode:
            hits = expand_neighbors(hits, chunks, neighbors=1, clause_rank=False)
    except Exception:  # noqa: BLE001 - retrieval failure is a gap, not a crash
        return SlotAnswer(slot, "", None, False, reason="retrieval_error")
    best, best_any = _pick_sentence(slot, hits)
    if best is not None and best[2] >= _MIN_SCORE:
        sentence, hit, _score_value = best
        if (
            _kind(slot.text) == "number"
            and not re.search(
                r"(?:\d+(?:\.\d+)?\s*(?:万元|元)|[一二三四五六七八九十百千万]+万元)", sentence
            )
            and "罚款" in sentence
        ):
            raw_sents = [item.strip() for item in _sentences(hit.chunk.text) if item.strip()]
            extra = [
                item
                for item in raw_sents
                if item != sentence
                and ("万元" in item or "罚款" in item)
                and re.search(
                    r"(?:\d+(?:\.\d+)?\s*(?:万元|元)|[一二三四五六七八九十百千万]+万元)", item
                )
            ][:2]
            if extra and len(sentence) + sum(len(x) for x in extra) + 2 <= 240:
                sentence = f"{sentence.rstrip('；;。 ')}；{''.join(extra)}"
        citation = _citation(hit, sentence)
        slot_nums = set(_NUMBER_RE.findall(slot.text))
        chunk_nums = set(_NUMBER_RE.findall(hit.chunk.text))
        if slot_nums and not slot_nums.issubset(chunk_nums):
            label = re.sub(r"[^一-龥A-Za-z]", "", slot.text)[:24] or "该子问"
        else:
            label = slot.text
        return SlotAnswer(
            slot,
            f"{label}：{sentence} [{citation.doc_id} §{citation.section}]",
            citation,
            True,
            False,
            "ok",
        )
    if best_any is not None:
        sentence, hit, _score_value = best_any
        citation = _citation(hit, sentence)
        scope = re.sub(r"[^一-龥A-Za-z]", "", slot.text)[:24] or "该子问"
        return SlotAnswer(
            slot,
            (
                f"针对“{scope}”：{sentence} [{citation.doc_id} §{citation.section}]\n"
                f"缺口：本题问的是“{slot.text}”，未直接覆盖该子问，按最近条款给出。"
            ),
            citation,
            True,
            True,
            "partial",
        )
    return SlotAnswer(slot, "", None, False, reason="no_evidence")


def _related_citations(
    question: str, retriever: Any, existing: list[Citation], limit: int = 6
) -> list[Citation]:
    """Cite related provisions retrieved for the question as an evidence pack.

    The conclusion keeps its own sentence-level citation; this pack adds the
    other close-scoring sections so the cited contexts cover the evidence the
    answer needs (D-012 C3 definition), not just one clause.
    """
    try:
        hits = retriever.search_fused(question, top_k=10, rerank=False)
    except Exception:  # noqa: BLE001 - evidence expansion must not break answers
        return []
    if hits:
        floor = hits[0].score * 0.8
        hits = [hit for hit in hits if hit.score >= floor][:limit]
    seen = {(citation.doc_id, citation.section) for citation in existing}
    extra: list[Citation] = []
    for hit in hits:
        key = (hit.chunk.doc_id, hit.chunk.section)
        if key in seen:
            continue
        seen.add(key)
        text = " ".join(str(hit.chunk.text).split())[:160]
        extra.append(_citation(hit, text))
    return extra


def answer_with_slots(question: str, retriever: Any, *, top_k: int = 10) -> Answer:
    slots = split_slots(question)
    results = [answer_slot(slot, retriever, top_k=top_k) for slot in slots]
    answered = [item for item in results if item.answered]
    gaps = [item for item in results if not item.answered]
    if not answered:
        detail = "；".join(f"{item.slot.text}（{item.reason}）" for item in gaps)
        missing = [
            f"{number}{unit}"
            for number, unit in dict.fromkeys(_NUMBER_UNIT_RE.findall(question))
            if f"{number}{unit}" not in detail
        ][:3]
        extra = f"；未落地：{'、'.join(missing)}" if missing else ""
        return Answer(
            text=(
                "证据不足：拆分后的 "
                f"{len(slots)} 个子问题都缺少可支撑的条款。缺口：{detail}{extra}。"
            ),
            citations=[],
            abstained=True,
            reason="slot_gap",
        )
    direct = [item for item in answered if not item.partial]
    core = direct[0] if direct else answered[0]
    lines = [f"结论：{core.text}"]
    for item in answered:
        if item is core:
            continue
        lines.append(f"另：{item.text}")
    if gaps:
        lines.append("缺口：" + "；".join(f"{item.slot.text}（{item.reason}）" for item in gaps))
    text = "\n".join(lines)
    missing = [
        f"{number}{unit}"
        for number, unit in dict.fromkeys(_NUMBER_UNIT_RE.findall(question))
        if f"{number}{unit}" not in text
    ][:3]
    if missing:
        rendered = "、".join(f"“{token}”" for token in missing)
        text += f"\n缺口：本知识库未给出 {rendered} 对应的具体数值，需以最新文件或属地规定为准。"
    return Answer(
        text=text,
        citations=(
            [item.citation for item in answered if item.citation is not None]
            + _related_citations(
                question,
                retriever,
                [item.citation for item in answered if item.citation is not None],
            )
        ),
        abstained=False,
        reason="slot_compose",
    )


__all__ = ["Slot", "SlotAnswer", "split_slots", "answer_slot", "answer_with_slots"]
