#!/usr/bin/env python3
"""Screen the v0.1 self-check task set against the curated captain cards.

This is a development-set coverage check for a curated surface, not an
independent holdout, a real-captain evaluation or an acceptance gate result.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb.captain_cards import card_text, load_cards, rank_cards  # noqa: E402

WS_RE = re.compile(r"\s+")


def normalize(text: str) -> str:
    return WS_RE.sub("", text or "").lower()


def check_groups(text: str, groups: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    normalized = normalize(text)
    details: list[dict[str, Any]] = []
    for group in groups or []:
        hits: list[str] = []
        for alternative in group.get("any") or []:
            needle = normalize(str(alternative))
            if needle and needle in normalized:
                hits.append(str(alternative))
        min_hits = int(group.get("min_hits", 1))
        details.append(
            {
                "name": group.get("name", ""),
                "hit": len(hits) >= min_hits,
                "hits": hits,
                "min_hits": min_hits,
            }
        )
    return details


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tasks", default=str(ROOT / "configs" / "captain-selfcheck" / "tasks.yaml")
    )
    parser.add_argument(
        "--cards", default=str(ROOT / "configs" / "captain-selfcheck" / "cards.yaml")
    )
    parser.add_argument("--out", default=None)
    parser.add_argument("--top", type=int, default=3)
    args = parser.parse_args(argv)
    tasks = list(
        (yaml.safe_load(Path(args.tasks).read_text(encoding="utf-8")) or {}).get("tasks") or []
    )
    cards = load_cards(args.cards)
    rows: list[dict[str, Any]] = []
    for task in tasks:
        ranked = rank_cards(task["question"], cards=cards)
        top = ranked[: max(1, args.top)]
        combined = "\n".join(card_text(card) for _, card in top)
        expected = task.get("expected") or {}
        groups = check_groups(combined, expected.get("required_groups"))
        top_docs = {
            str(ev.get("doc_id"))
            for _, card in top
            for ev in card.get("evidence") or []
            if isinstance(ev, dict) and ev.get("doc_id")
        }
        expected_docs = [str(item) for item in expected.get("expected_docs") or []]
        expected_doc_hit = (
            bool(set(expected_docs) & top_docs) if expected_docs else None
        )
        groups_ok = bool(groups) and all(item["hit"] for item in groups)
        screened_pass = bool(top) and groups_ok and expected_doc_hit is not False
        rows.append(
            {
                "id": task.get("id"),
                "category": task.get("category"),
                "question": task.get("question"),
                "top_cards": [
                    {
                        "id": card.get("id"),
                        "title": card.get("title"),
                        "score": score,
                    }
                    for score, card in top
                ],
                "groups": groups,
                "groups_ok": groups_ok,
                "expected_doc_hit": expected_doc_hit,
                "screened_pass": screened_pass,
            }
        )
        missing = [item["name"] for item in groups if not item["hit"]]
        print(
            f"{task.get('id')} {'PASS' if screened_pass else 'FAIL'} "
            f"top={[card.get('id') for _, card in top]} "
            f"docs={expected_doc_hit} missing={missing}"
        )
    passed = sum(1 for row in rows if row["screened_pass"])
    summary = {
        "tasks": len(rows),
        "screened_pass": passed,
        "pass_rate": round(passed / len(rows), 4) if rows else None,
        "top_n": args.top,
        "cards": len(cards),
        "note": "development-set coverage screen; not independent or human validation",
    }
    document = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "tasks_file": str(args.tasks),
        "cards_file": str(args.cards),
        "summary": summary,
        "results": rows,
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
