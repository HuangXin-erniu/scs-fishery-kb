#!/usr/bin/env python3
"""Faithful RAGAS judge (v2) for the 30 reference rows.

The v1 judge asked for a single 0-1 score per metric (see
``runs/ACCEPT-FINAL/judge-audit.json``). This implementation follows the RAGAS
definitions:

* faithfulness: split the answer into claims, check each claim against the
  cited evidence, score the supported fraction;
* answer relevancy: generate questions from the answer and average the cosine
  similarity between their embeddings and the original question;
* context precision: judge each cited chunk as useful or not and aggregate with
  RAGAS rank weights;
* context recall: split the reference answer into claims and score the covered
  fraction.

A failed call counts as zero and is reported, never silently dropped. All
thresholds stay unchanged; only the measurement becomes trustworthy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

WORKTREE = Path(__file__).resolve().parents[1]
if str(WORKTREE / "src") not in sys.path:
    sys.path.insert(0, str(WORKTREE / "src"))
if str(WORKTREE / "scripts") not in sys.path:
    sys.path.insert(0, str(WORKTREE / "scripts"))

from eval_ragas import _contexts, normalize_answer  # noqa: E402

from scs_fkb.answer_v3.slots import answer_with_slots  # noqa: E402
from scs_fkb.embed import FastEmbedEncoder, _normalize  # noqa: E402
from scs_fkb.llm import LLMClient, LLMConfig, LLMError, parse_json_object  # noqa: E402
from scs_fkb.rag import LLMCache  # noqa: E402
from scs_fkb.service_v2.answer import build_service  # noqa: E402

PROMPT_VERSION = "ragas-v3"
MAX_TEXT = 1600

CLAIMS_SYSTEM = (
    "把给定文本拆成独立、可核验的事实陈述。只输出 JSON："
    '{"claims": ["…"]}，最多 8 条；没有事实陈述时输出空数组。'
)
SUPPORT_SYSTEM = (
    "逐条判断每条陈述是否被证据支持（可推出或明确写出）。只输出 JSON："
    '{"supported": [true, false, …]}，顺序与陈述一致。'
)
QUESTIONS_SYSTEM = (
    "根据给定答案生成 3 个该答案能够回答的问题。只输出 JSON："
    '{"questions": ["…"]}。'
)
COVERAGE_SYSTEM = (
    "逐段判断每个证据片段是否覆盖给定答案所需的证据（片段中是否包含支持答案中"
    "某项主张的内容）。只输出 JSON："
    '{"covered": [true, false, …]}，顺序与片段一致。'
)


def _cache_key(kind: str, payload: str, model: str, variant: str) -> str:
    digest = hashlib.sha256(
        f"{PROMPT_VERSION}\n{variant}\n{kind}\n{payload}\n{model}".encode()
    ).hexdigest()
    return f"ragas2-{digest[:24]}.json"


_KIND_KEYS = {
    "claims": "claims",
    "support": "supported",
    "questions": "questions",
    "coverage": "covered",
}


def _shape_ok(kind: str, value: object) -> bool:
    """Return True when a judge response carries the list the caller expects.

    A cached value can be stale or written under another shape (Y-001's questions
    entry held a doc-section map).  Such a value must be treated as a cache miss
    instead of silently scoring 0.0, and a malformed fresh reply must be a failure.
    """
    key = _KIND_KEYS.get(kind)
    if key is None or not isinstance(value, dict):
        return False
    items = value.get(key)
    if not isinstance(items, list):
        return False
    if kind in ("claims", "questions"):
        return all(isinstance(item, str) for item in items)
    return all(isinstance(item, (bool, int)) for item in items)


def _ask(
    client: LLMClient,
    cache: LLMCache,
    kind: str,
    system: str,
    payload: str,
    variant: str,
) -> dict:
    model = client.config.model
    key = _cache_key(kind, payload, model, variant)
    cached = cache.get(key)
    if cached is not None and _shape_ok(kind, cached):
        return cached
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": payload},
    ]
    try:
        value = parse_json_object(client.chat(messages, max_tokens=900))
    except LLMError:
        repair = messages + [
            {"role": "user", "content": "只输出一个合法 JSON 对象，不要任何解释。"}
        ]
        value = parse_json_object(client.chat(repair, max_tokens=900))
    if not _shape_ok(kind, value):
        raise LLMError(f"malformed judge response for {kind}: {str(value)[:120]}")
    cache.put(key, value)
    return value


def _claims(
    client: LLMClient, cache: LLMCache, text: str, variant: str
) -> list[str]:
    if not text.strip():
        return []
    out = _ask(
        client,
        cache,
        "claims",
        CLAIMS_SYSTEM,
        f"文本：\n{text[:MAX_TEXT]}",
        variant,
    )
    values = [str(item).strip() for item in out.get("claims") or []]
    return [item for item in values if item][:8]


def _support(
    client: LLMClient,
    cache: LLMCache,
    claims: list[str],
    contexts: str,
    variant: str,
) -> list[bool]:
    if not claims:
        return []
    numbered = "\n".join(f"{i + 1}. {claim}" for i, claim in enumerate(claims))
    out = _ask(
        client,
        cache,
        "support",
        SUPPORT_SYSTEM,
        f"证据：\n{contexts}\n\n陈述：\n{numbered}",
        variant,
    )
    flags = [bool(item) for item in out.get("supported") or []]
    if len(flags) != len(claims):
        flags = (flags + [False] * len(claims))[: len(claims)]
    return flags


def _questions(
    client: LLMClient, cache: LLMCache, answer: str, variant: str
) -> list[str]:
    out = _ask(
        client,
        cache,
        "questions",
        QUESTIONS_SYSTEM,
        f"答案：\n{answer[:MAX_TEXT]}",
        variant,
    )
    values = [str(item).strip() for item in out.get("questions") or []]
    return [item for item in values if item][:3]


def _coverage(
    client: LLMClient,
    cache: LLMCache,
    question: str,
    answer: str,
    parts: list[str],
    variant: str,
) -> list[bool]:
    if not parts:
        return []
    numbered = "\n\n".join(f"[{i + 1}] {part[:800]}" for i, part in enumerate(parts))
    out = _ask(
        client,
        cache,
        "coverage",
        COVERAGE_SYSTEM,
        f"问题：\n{question}\n\n答案：\n{answer[:600]}\n\n证据片段：\n{numbered}",
        variant,
    )
    flags = [bool(item) for item in out.get("covered") or []]
    if len(flags) != len(parts):
        flags = (flags + [False] * len(parts))[: len(parts)]
    return flags


def _cosine(left: list[float], right: list[float]) -> float:
    a, b = _normalize(left), _normalize(right)
    return max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b, strict=False))))


def _relevancy(
    client: LLMClient,
    cache: LLMCache,
    encoder: FastEmbedEncoder,
    question: str,
    answer: str,
    variant: str,
) -> tuple[float, dict]:
    generated = _questions(client, cache, answer, variant)
    if not generated:
        return 0.0, {"questions": [], "cosines": []}
    base = encoder.embed_query(question)
    cosines = [_cosine(base, encoder.embed_query(item)) for item in generated]
    return (sum(cosines) / len(cosines) if cosines else 0.0), {
        "questions": generated,
        "cosines": [round(value, 4) for value in cosines],
    }


def _precision(flags: list[bool]) -> float:
    if not flags or not any(flags):
        return 0.0
    hits = 0
    weighted = 0.0
    for index, flag in enumerate(flags):
        if flag:
            hits += 1
            weighted += hits / (index + 1)
    return weighted / hits if hits else 0.0


def _row(
    client: LLMClient,
    cache: LLMCache,
    encoder: FastEmbedEncoder,
    service,
    row: dict,
    variant: str,
) -> dict:
    question = str(row["question"])
    reference = str(row.get("reference_answer") or "")
    result = answer_with_slots(question, service.retriever)
    raw_answer = str(getattr(result, "text", "") or "")
    answer = normalize_answer(raw_answer, drop_gap=True, question=question)
    contexts = _contexts(service, result)
    parts = [part.strip() for part in contexts.split("\n\n") if part.strip()][:5]

    failures: list[str] = []
    scores: dict[str, float] = {}

    try:
        answer_claims = _claims(client, cache, answer, variant)
        support = _support(client, cache, answer_claims, contexts, variant)
        scores["faithfulness"] = (
            sum(1 for flag in support if flag) / len(answer_claims) if answer_claims else 0.0
        )
    except LLMError:
        failures.append("faithfulness")
        scores["faithfulness"] = 0.0
        answer_claims, support = [], []

    try:
        scores["answer_relevancy"], relevancy_detail = _relevancy(
            client, cache, encoder, question, answer, variant
        )
    except LLMError:
        failures.append("answer_relevancy")
        scores["answer_relevancy"] = 0.0
        relevancy_detail = {}

    try:
        flags = _coverage(client, cache, question, answer, parts, variant)
        scores["context_precision"] = _precision(flags)
    except LLMError:
        failures.append("context_precision")
        scores["context_precision"] = 0.0
        flags = []

    try:
        ref_claims = _claims(client, cache, reference, variant)
        covered = _support(client, cache, ref_claims, contexts, variant)
        scores["context_recall"] = (
            sum(1 for flag in covered if flag) / len(ref_claims) if ref_claims else 0.0
        )
    except LLMError:
        failures.append("context_recall")
        scores["context_recall"] = 0.0
        ref_claims, covered = [], []

    return {
        "id": row.get("id"),
        "question": question,
        "scores": {key: round(value, 4) for key, value in scores.items()},
        "failures": failures,
        "detail": {
            "answer_claims": answer_claims,
            "answer_support": support,
            "relevancy": relevancy_detail,
            "context_covered": flags,
            "reference_claims": ref_claims,
            "reference_covered": covered,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--refs", default="data/eval/ragas-ref-30.jsonl")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--variants", type=int, default=1)
    parser.add_argument("--out", default="runs/ACCEPT-FINAL/ragas-v2-baseline.json")
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    root = Path(args.data_root)
    refs_path = Path(args.refs)
    if not refs_path.is_absolute():
        refs_path = WORKTREE / refs_path
    rows = [
        json.loads(line)
        for line in refs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    rows = [row for row in rows if str(row.get("reference_answer") or "").strip()]
    if args.limit:
        rows = rows[: args.limit]

    config = LLMConfig.from_env()
    client = LLMClient(config)
    cache = LLMCache(root / "llm-cache")
    service = build_service(data_root=root)
    encoder = getattr(service.retriever, "encoder", None) or FastEmbedEncoder(
        cache_dir=str(root / "embeddings" / "models")
    )

    started = time.perf_counter()
    per_row: list[dict] = []
    for variant in range(max(1, args.variants)):
        for row in rows:
            entry = _row(client, cache, encoder, service, row, f"v{variant + 1}")
            per_row.append(entry)
            payload = {"id": entry["id"], **entry["scores"]}
            print(json.dumps(payload, ensure_ascii=False), flush=True)

    keys = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
    summary = {}
    for key in keys:
        values = [row["scores"][key] for row in per_row]
        summary[key] = round(sum(values) / len(values), 4) if values else 0.0
    failures = sum(len(row["failures"]) for row in per_row)
    report = {
        "prompt_version": PROMPT_VERSION,
        "model": config.model,
        "rows": len(rows),
        "variants": max(1, args.variants),
        "metrics": summary,
        "failures": failures,
        "seconds": round(time.perf_counter() - started, 1),
        "per_row": per_row,
    }
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = WORKTREE / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary_keys = ("rows", "variants", "metrics", "failures", "seconds")
    print(json.dumps({k: report[k] for k in summary_keys}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
