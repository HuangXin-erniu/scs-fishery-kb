from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import (  # noqa: E402
    apply_review_bundle,
    auto_verify_review_bundle,
    eval_ragas_slot,
    review_provenance,
    tune_trackb_cv,
)
from scs_fkb.retrieve_v2.doc_rank import rank_documents  # noqa: E402


def test_auto_verify_never_marks_human_provenance(tmp_path: Path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    fusion_csv = bundle / "03-fusion-probes-review.csv"
    with fusion_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["id", "group", "status", "question", "live_fused", "dual_citation_valid"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "id": "F-01",
                "group": "original",
                "status": "draft",
                "question": "q",
                "live_fused": "True",
                "dual_citation_valid": "True",
            }
        )
    res = auto_verify_review_bundle.verify_fusion_bundle(bundle)
    assert res["auto_verified"] == 1
    assert res["reviewer_type"] == "automated"
    with fusion_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["status"] == "auto_verified"
    assert row["reviewer_type"] == "automated"
    is_human, _ = review_provenance.check_human(row)
    assert is_human is False


def test_map_multi_signal_grade_bounds():
    g3, _ = auto_verify_review_bundle.map_multi_signal_grade(0.9, 0.8, 0.9)
    g2, _ = auto_verify_review_bundle.map_multi_signal_grade(0.55, 0.35, 0.6)
    g0, _ = auto_verify_review_bundle.map_multi_signal_grade(0.1, 0.1, 0.2)
    assert g3 == 3
    assert g2 == 2
    assert g0 == 0


def test_apply_and_eval_ragas_slot_auto_verified_gate(monkeypatch, tmp_path: Path):
    data_root = tmp_path / "data"
    (data_root / "eval" / "industry").mkdir(parents=True)
    refs_path = data_root / "eval" / "ragas-ref-30.jsonl"
    refs_path.write_text(
        json.dumps(
            {
                "id": "Y-001",
                "question": "q",
                "reference_answer": "ref",
                "review_status": "draft",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    with (bundle / "02-ragas-ref-30-review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "id",
                "reference_answer",
                "revised_reference_answer",
                "review_status",
                "reviewer_type",
                "provenance",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "id": "Y-001",
                "reference_answer": "ref",
                "revised_reference_answer": "",
                "review_status": "auto_verified",
                "reviewer_type": "automated",
                "provenance": "multi_signal_auto_v1",
            }
        )

    res = apply_review_bundle.apply_bundle(bundle, data_root, apply=True)
    assert res["ok"] is True
    assert res["ragas_auto_verified"] == 1
    saved = json.loads(refs_path.read_text(encoding="utf-8").strip())
    assert saved["review_status"] == "auto_verified"
    assert saved["reviewer_type"] == "automated"

    # Without --allow-auto-verified, auto_verified rows must NOT pass confirmed gate
    out_strict = tmp_path / "strict.json"
    eval_ragas_slot.main(
        ["--data-root", str(data_root), "--refs", str(refs_path), "--out", str(out_strict)]
    )
    assert json.loads(out_strict.read_text(encoding="utf-8"))["status"] == "not_run"


def test_doc_rank_ce_scores_and_cv_no_leak():
    def _hit(doc_id: str, section: str, score: float, text: str):
        return SimpleNamespace(
            chunk=SimpleNamespace(doc_id=doc_id, section=section, text=text), score=score
        )

    hits = [
        _hit("DOC-1", "一", 0.05, "一般规定"),
        _hit("DOC-2", "二", 0.03, "直接条款"),
    ]
    ranked = rank_documents(
        "问题",
        hits,
        weights=(0.4, 0.0, 0.0, 0.0),
        ce_scores={"DOC-1": 0.1, "DOC-2": 0.95},
        ce_weight=0.6,
        normalize_fused=True,
    )
    assert ranked[0][0] == "DOC-2"

    rows = [
        {
            "id": f"IR-{i:03d}",
            "domain": "休渔" if i % 2 == 0 else "安全",
            "question": f"问题 {i}",
            "gold_docs": [{"doc_id": "DOC-2"}],
            "status": "frozen",
        }
        for i in range(40)
    ]
    folds = tune_trackb_cv.kfold_stratified(rows, k=5, seed=20261123)
    assert len(folds) == 5
    all_ids = [r["id"] for fold in folds for r in fold]
    assert len(all_ids) == 40
    assert len(set(all_ids)) == 40
