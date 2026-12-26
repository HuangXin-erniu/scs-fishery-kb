#!/usr/bin/env python3
"""Read-only diagnostic for the evidence-pack v2 design (TASK-085).

For each ragas-ref-30 row:
  * current answer_with_slots citations (doc_id + section)
  * candidate pool: per-slot search_queries(_variants(slot), top_k=30)
    + search_fused(question, top_k=30)
  * per-candidate proto features (best _score, facet-term coverage, legal cues)
  * reference-claim lexical match against current contexts vs candidate pool

Writes runs/TASK-085/evidence_pack_diag.{json,md} under the data root's sibling runs dir
(or --out-dir).  No product behaviour is changed.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.answer_v3 import slots as S  # noqa: E402
from scs_fkb.service_v2.answer import build_service  # noqa: E402

LEGAL_CUES = ("应当", "不得", "责令", "罚款", "可以", "必须", "禁止", "没收", "处", "由")
MAX_CLAIM_MATCH = 3


def _norm(text: str) -> str:
    return S._normalize_match_text(text)


def _facet_terms(question: str) -> set[str]:
    """IDF-weightable facet terms: bigrams of the question minus stop bigrams."""
    norm = _norm(question)
    grams = set(S._bigrams(norm))
    stop = getattr(S, "_STOP", set())
    return {g for g in grams if g not in stop}


def _coverage(sentence: str, facet: set[str], idf: dict[str, float]) -> float:
    if not facet:
        return 0.0
    total = sum(idf.get(g, 0.0) for g in facet)
    if total <= 0:
        return 0.0
    hit = sum(idf.get(g, 0.0) for g in facet if g in sentence)
    return hit / total


def _claim_overlap(claim: str, text: str) -> float:
    want = set(S._bigrams(_norm(claim)))
    if not want:
        return 0.0
    return len(want & set(S._bigrams(_norm(text)))) / len(want)


def _contexts(service, result) -> str:
    """Mirror scripts/eval_ragas._contexts (first-5 citation section expansion)."""
    chunks = getattr(service.retriever, "chunks", []) or []
    parts = []
    for citation in result.citations[:5]:
        matches = [
            c
            for c in chunks
            if c.doc_id == citation.doc_id
            and (not citation.section or c.section.startswith(citation.section))
        ]
        if matches:
            text = " ".join(" ".join(c.text.split()) for c in matches)[:1500]
        else:
            text = " ".join(citation.snippet.split())[:500]
        parts.append(text)
    return "\n\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default=None)
    ap.add_argument("--refs", default=None)
    ap.add_argument("--ragas-json", default=None)
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)

    data_root = Path(args.data_root or ROOT / "data").resolve()
    refs_path = Path(args.refs) if args.refs else data_root / "eval" / "ragas-ref-30.jsonl"
    out_dir = Path(args.out_dir) if args.out_dir else ROOT / "runs" / "TASK-085"
    out_dir.mkdir(parents=True, exist_ok=True)

    ragas_path = (
        Path(args.ragas_json)
        if args.ragas_json
        else ROOT / "runs" / "TASK-083" / "ragas-v3-083.json"
    )
    ragas = {}
    if ragas_path.is_file():
        for r in json.loads(ragas_path.read_text(encoding="utf-8")).get("per_row", []):
            ragas[r["id"]] = r

    refs = [
        json.loads(line)
        for line in refs_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit:
        refs = refs[: args.limit]

    service = build_service(data_root=data_root)
    ret = service.retriever
    started = time.time()

    rows_out = []
    for ref in refs:
        rid = ref["id"]
        q = ref["question"]
        rec = {"id": rid, "question": q}
        try:
            ans = S.answer_with_slots(q, ret)
            cites = [
                {"doc_id": c.doc_id, "section": c.section or ""} for c in (ans.citations or [])
            ]
            rec["citations"] = cites
            rec["n_citations"] = len(cites)
            rec["answer_head"] = (ans.text or "")[:300]
            ctx = _contexts(service, ans)
            rec["contexts_len"] = len(ctx)

            slots = S.split_slots(q)
            rec["slots"] = [{"kind": s.kind, "text": s.text[:120]} for s in slots]

            pool: dict[tuple[str, str], dict] = {}

            def _add(
                hit,
                source: str,
                rank: int,
                slot_index: int | None = None,
                _pool: dict[tuple[str, str], dict] = pool,
            ):
                key = (hit.chunk.doc_id, hit.chunk.section or "")
                item = _pool.setdefault(
                    key,
                    {
                        "doc_id": hit.chunk.doc_id,
                        "section": hit.chunk.section or "",
                        "slot_ranks": {},
                        "slot_scores": {},
                        "fused_rank": None,
                        "best_chunk_score": 0.0,
                        "text_head": " ".join((hit.chunk.text or "").split())[:200],
                        "sentences": [],
                    },
                )
                if slot_index is not None:
                    prev = item["slot_ranks"].get(slot_index)
                    if prev is None or rank < prev:
                        item["slot_ranks"][slot_index] = rank
                        item["slot_scores"][slot_index] = round(float(hit.score), 4)
                if source == "fused":
                    if item["fused_rank"] is None or rank < item["fused_rank"]:
                        item["fused_rank"] = rank
                item["best_chunk_score"] = max(item["best_chunk_score"], float(hit.score))
                if not item["sentences"]:
                    item["sentences"] = [
                        " ".join(x.split())
                        for x in S._slot_sentences(hit.chunk.text)
                        if len(x.strip()) >= 8 and not S._is_heading(x)
                    ]

            for si, slot in enumerate(slots):
                try:
                    hits = ret.search_queries(S._variants(slot, ret), top_k=30)
                except Exception:  # noqa: BLE001
                    hits = []
                for rank, h in enumerate(hits, start=1):
                    _add(h, "slot", rank, si)

            try:
                fh = ret.search_fused(q, top_k=30, rerank=False)
            except Exception:  # noqa: BLE001
                fh = []
            for rank, h in enumerate(fh, start=1):
                _add(h, "fused", rank)

            rec["n_pool"] = len(pool)

            # facet terms + idf over candidate sentences
            facet = _facet_terms(q)
            all_sents = [s for it in pool.values() for s in it["sentences"]]
            df: dict[str, int] = {}
            for s in all_sents:
                for g in set(S._bigrams(s)):
                    df[g] = df.get(g, 0) + 1
            n = max(1, len(all_sents))
            idf = {g: math.log(1.0 + n / (1.0 + df.get(g, 0))) for g in facet}

            scored = []
            for it in pool.values():
                if not it["sentences"]:
                    continue
                best = -1.0
                best_sent = ""
                for sent in it["sentences"]:
                    for sl in slots:
                        sc = S._score(sl, sent)
                        if sc > best:
                            best = sc
                            best_sent = sent
                cov = max((_coverage(s, facet, idf) for s in it["sentences"]), default=0.0)
                legal = 1.0 if any(c in best_sent for c in LEGAL_CUES) else 0.0
                proto = 1.0 * best + 1.0 * cov + 0.02 * legal
                scored.append(
                    {
                        "doc_id": it["doc_id"],
                        "section": it["section"],
                        "best_score": round(best, 4),
                        "coverage": round(cov, 4),
                        "legal": legal,
                        "proto": round(proto, 4),
                        "slot_ranks": {str(k): v for k, v in it["slot_ranks"].items()},
                        "fused_rank": it["fused_rank"],
                        "best_sentence": best_sent[:140],
                    }
                )
            scored.sort(key=lambda x: -x["proto"])
            rec["top_proto"] = scored[:12]
            rec["pool_all"] = sorted(
                [
                    {
                        "doc_id": it["doc_id"],
                        "section": it["section"],
                        "slot_rank": min(it["slot_ranks"].values()) if it["slot_ranks"] else None,
                        "fused_rank": it["fused_rank"],
                        "best_chunk_score": round(it["best_chunk_score"], 4),
                    }
                    for it in pool.values()
                ],
                key=lambda x: (x["slot_rank"] or 999, x["fused_rank"] or 999),
            )
            rec["pool_top_cited"] = [
                {
                    "doc_id": s["doc_id"],
                    "section": s["section"],
                    "in_current_citations": any(
                        s["doc_id"] == c["doc_id"]
                        and (not c["section"] or s["section"].startswith(c["section"]))
                        for c in cites
                    ),
                }
                for s in scored[:8]
            ]

            # spot checks from the plan
            def _rank_of(
                doc_sub: str,
                section_pref: str | None = None,
                _pool: dict[tuple[str, str], dict] = pool,
            ):
                best_rank = None
                for it in _pool.values():
                    if doc_sub not in it["doc_id"]:
                        continue
                    if section_pref and not it["section"].startswith(section_pref):
                        continue
                    ranks = [v for v in it["slot_ranks"].values() if v]
                    if ranks:
                        r = min(ranks)
                        best_rank = r if best_rank is None else min(best_rank, r)
                return best_rank

            rec["spot"] = {
                "admcomp_slot_rank": _rank_of("ADM-COMP-237"),
                "crew055_47_slot_rank": _rank_of("CREW-055", "第四十七"),
                "crew055_4_slot_rank": _rank_of("CREW-055", "第四条"),
            }

            # reference-claim lexical match: current contexts vs candidate pool
            r = ragas.get(rid)
            if r:
                rec["c4"] = r.get("scores", {}).get("context_recall")
                rec["c2"] = r.get("scores", {}).get("answer_relevancy")
                rec["c1"] = r.get("scores", {}).get("faithfulness")
                rec["c3"] = r.get("scores", {}).get("context_precision")
                det = r.get("detail") or {}
                claims = det.get("reference_claims") or []
                covered = det.get("reference_covered") or []
                matches = []
                for i, claim in enumerate(claims):
                    cur = _claim_overlap(claim, ctx)
                    best_pool = None
                    for it in pool.values():
                        for s in it["sentences"]:
                            o = _claim_overlap(claim, s)
                            if o > 0.25 and (best_pool is None or o > best_pool[0]):
                                best_pool = (round(o, 3), it["doc_id"], it["section"], s[:110])
                    matches.append(
                        {
                            "claim": claim[:140],
                            "covered_now": bool(covered[i]) if i < len(covered) else None,
                            "cur_overlap": round(cur, 3),
                            "best_pool_match": best_pool,
                        }
                    )
                rec["ref_claim_matches"] = matches
            rows_out.append(rec)
        except Exception as exc:  # noqa: BLE001
            rec["error"] = f"{type(exc).__name__}: {exc}"
            rows_out.append(rec)

    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "seconds": round(time.time() - started, 1),
        "baseline": "main 2ebf34a / index 02dd64e1fb32 / ACCEPT-FINAL6 (C2 .6128, C4 .4403)",
        "rows": rows_out,
    }
    (out_dir / "evidence_pack_diag.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    lines = [
        "# Evidence-pack v2 diagnostic (TASK-085, read-only)",
        "",
        (
            f"generated {payload['generated_at']} in {payload['seconds']}s; "
            f"baseline {payload['baseline']}"
        ),
        "",
        "| id | C1 | C2 | C3 | C4 | #citations | #pool | ADM-COMP slot rank | CREW-055 §47 rank |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for rec in rows_out:
        if rec.get("error"):
            lines.append(f"| {rec['id']} | ERROR {rec['error'][:80]} |")
            continue
        sp = rec.get("spot") or {}
        lines.append(
            "| {id} | {c1} | {c2} | {c3} | {c4} | {nc} | {np} | {adm} | {c47} |".format(
                id=rec["id"],
                c1=rec.get("c1"),
                c2=rec.get("c2"),
                c3=rec.get("c3"),
                c4=rec.get("c4"),
                nc=rec.get("n_citations"),
                np=rec.get("n_pool"),
                adm=sp.get("admcomp_slot_rank"),
                c47=sp.get("crew055_47_slot_rank"),
            )
        )
    lines.append("")
    weak = [r for r in rows_out if r.get("c4") is not None and r.get("c4", 1) < 0.5]
    for rec in weak:
        lines.append(f"## {rec['id']} — C4 {rec.get('c4')} | {rec['question'][:80]}")
        lines.append("")
        lines.append(
            "citations: "
            + "; ".join(f"{c['doc_id']} §{c['section'][:24]}" for c in rec.get("citations", [])[:5])
        )
        lines.append("")
        lines.append("top proto candidates:")
        for s in rec.get("top_proto", [])[:8]:
            lines.append(
                f"  - {s['doc_id']} §{s['section'][:22]} proto={s['proto']} "
                f"score={s['best_score']} cov={s['coverage']} "
                f"fused_rank={s['fused_rank']} | {s['best_sentence'][:100]}"
            )
        for m in rec.get("ref_claim_matches", []):
            bp = m.get("best_pool_match")
            lines.append(
                f"  CLAIM covered={m['covered_now']} cur={m['cur_overlap']} "
                f"pool={bp[0] if bp else None} : {m['claim'][:110]}"
            )
        lines.append("")
    (out_dir / "evidence_pack_diag.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"wrote {out_dir}/evidence_pack_diag.json/.md  rows={len(rows_out)} "
        f"seconds={payload['seconds']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
