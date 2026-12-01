#!/usr/bin/env python3
"""Validate and idempotently apply review bundle edits with honest provenance."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
VALID_REVIEW_STATUSES = {"draft", "auto_verified", "confirmed"}


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _backup(path: Path, stamp: str) -> None:
    if path.is_file():
        shutil.copy2(path, path.with_name(f"{path.name}.bak-{stamp}"))


def apply_bundle(
    bundle_dir: Path,
    data_root: Path,
    *,
    fusion_config: Path = ROOT / "configs" / "eval-fusion.yaml",
    apply: bool = False,
) -> dict[str, Any]:
    errors: list[str] = []
    stamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")

    # 1. Track B graded labels
    graded_csv = _read_csv(bundle_dir / "01-trackb-graded-todo.csv")
    graded_path = data_root / "eval" / "industry" / "retrieval-graded.jsonl"
    existing_graded = _read_jsonl(graded_path)
    graded_map: dict[tuple[str, str], dict[str, Any]] = {
        (str(r.get("id") or ""), str(r.get("doc_id") or "")): dict(r) for r in existing_graded
    }
    trackb_updates = 0
    for idx, row in enumerate(graded_csv, start=2):
        r_status = str(row.get("review_status") or "").strip().lower()
        if r_status not in {"confirmed", "auto_verified"}:
            continue
        row_id = str(row.get("id") or "").strip()
        doc_id = str(row.get("doc_id") or "").strip()
        raw_rel = str(row.get("confirmed_rel") or "").strip()
        if not row_id or not doc_id or not raw_rel:
            errors.append(f"01-trackb-graded-todo.csv line {idx}: missing id/doc_id/confirmed_rel")
            continue
        try:
            rel = int(raw_rel)
        except ValueError:
            errors.append(
                f"01-trackb-graded-todo.csv line {idx}: non-integer relevance {raw_rel!r}"
            )
            continue
        if rel not in (0, 1, 2, 3):
            errors.append(f"01-trackb-graded-todo.csv line {idx}: relevance {rel} not in 0..3")
            continue
        key = (row_id, doc_id)
        entry: dict[str, Any] = {"id": row_id, "doc_id": doc_id, "relevance": rel}
        if r_status == "auto_verified":
            entry["review_status"] = "auto_verified"
            rtype = str(row.get("reviewer_type") or "automated").strip()
            entry["reviewer_type"] = rtype or "automated"
            if row.get("provenance"):
                entry["provenance"] = str(row["provenance"]).strip()
        elif row.get("reviewer_type"):
            entry["reviewer_type"] = str(row["reviewer_type"]).strip()
        if graded_map.get(key) != entry:
            trackb_updates += 1
        graded_map[key] = entry

    # 2. RAGAS 30-row references
    ragas_csv = _read_csv(bundle_dir / "02-ragas-ref-30-review.csv")
    ragas_path = data_root / "eval" / "ragas-ref-30.jsonl"
    ragas_rows = _read_jsonl(ragas_path)
    ragas_by_id = {str(r.get("id") or ""): dict(r) for r in ragas_rows}
    ragas_confirmed = 0
    ragas_auto_verified = 0
    ragas_updates = 0
    for idx, row in enumerate(ragas_csv, start=2):
        row_id = str(row.get("id") or "").strip()
        status = str(row.get("review_status") or "draft").strip().lower()
        if status not in VALID_REVIEW_STATUSES:
            errors.append(
                f"02-ragas-ref-30-review.csv line {idx}: invalid review_status {status!r}"
            )
            continue
        if row_id not in ragas_by_id:
            errors.append(f"02-ragas-ref-30-review.csv line {idx}: unknown id {row_id!r}")
            continue
        target = ragas_by_id[row_id]
        revised = str(row.get("revised_reference_answer") or "").strip()
        new_ref = revised or str(row.get("reference_answer") or "").strip()
        if status in {"confirmed", "auto_verified"} and not new_ref:
            errors.append(f"02-ragas-ref-30-review.csv line {idx}: verified row empty reference")
            continue
        if status == "confirmed":
            ragas_confirmed += 1
        elif status == "auto_verified":
            ragas_auto_verified += 1
        reviewer_type = str(row.get("reviewer_type") or "").strip()
        if status == "auto_verified" and not reviewer_type:
            reviewer_type = "automated"
        prov = str(row.get("provenance") or "").strip()
        if (
            target.get("review_status") != status
            or target.get("reference_answer") != new_ref
            or (reviewer_type and target.get("reviewer_type") != reviewer_type)
        ):
            ragas_updates += 1
        target["review_status"] = status
        if new_ref:
            target["reference_answer"] = new_ref
        if reviewer_type:
            target["reviewer_type"] = reviewer_type
        if prov:
            target["provenance"] = prov

    # 3. Fusion probes
    fusion_csv = _read_csv(bundle_dir / "03-fusion-probes-review.csv")
    fusion_payload = (
        yaml.safe_load(fusion_config.read_text(encoding="utf-8")) or {}
        if fusion_config.is_file()
        else {}
    )
    fusion_by_id = {str(item.get("id") or ""): item for item in fusion_payload.get("probes") or []}
    fusion_updates = 0
    for idx, row in enumerate(fusion_csv, start=2):
        probe_id = str(row.get("id") or "").strip()
        status = str(row.get("status") or "draft").strip().lower()
        if status not in VALID_REVIEW_STATUSES:
            errors.append(f"03-fusion-probes-review.csv line {idx}: invalid status {status!r}")
            continue
        if probe_id not in fusion_by_id:
            errors.append(f"03-fusion-probes-review.csv line {idx}: unknown probe {probe_id!r}")
            continue
        question = str(row.get("question") or "").strip()
        reviewer_type = str(row.get("reviewer_type") or "").strip()
        if status == "auto_verified" and not reviewer_type:
            reviewer_type = "automated"
        item = fusion_by_id[probe_id]
        if (
            item.get("status") != status
            or (question and item.get("question") != question)
            or (reviewer_type and item.get("reviewer_type") != reviewer_type)
        ):
            fusion_updates += 1
        item["status"] = status
        if question:
            item["question"] = question
        if reviewer_type:
            item["reviewer_type"] = reviewer_type

    if apply and not errors:
        if trackb_updates and graded_path.parent.is_dir():
            _backup(graded_path, stamp)
            ordered = [graded_map[k] for k in sorted(graded_map)]
            graded_path.write_text(
                "\n".join(json.dumps(item, ensure_ascii=False) for item in ordered) + "\n",
                encoding="utf-8",
            )
        if ragas_updates and ragas_rows:
            _backup(ragas_path, stamp)
            ordered_ragas = [ragas_by_id[str(r.get("id") or "")] for r in ragas_rows]
            ragas_path.write_text(
                "\n".join(json.dumps(item, ensure_ascii=False) for item in ordered_ragas) + "\n",
                encoding="utf-8",
            )
        if fusion_updates and fusion_config.is_file():
            fusion_config.write_text(
                yaml.safe_dump(fusion_payload, allow_unicode=True, sort_keys=False),
                encoding="utf-8",
            )

    return {
        "ok": not errors,
        "applied": bool(apply and not errors),
        "errors": errors,
        "trackb_updates": trackb_updates,
        "trackb_total": len(graded_map),
        "ragas_updates": ragas_updates,
        "ragas_confirmed": ragas_confirmed,
        "ragas_auto_verified": ragas_auto_verified,
        "fusion_updates": fusion_updates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle-dir", required=True)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--fusion-config", default=str(ROOT / "configs" / "eval-fusion.yaml"))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    result = apply_bundle(
        Path(args.bundle_dir).expanduser().resolve(),
        Path(args.data_root).expanduser().resolve(),
        fusion_config=Path(args.fusion_config).expanduser().resolve(),
        apply=bool(args.apply and not args.check),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
