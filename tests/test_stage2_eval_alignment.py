from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import (  # noqa: E402
    accept_all,
    apply_review_bundle,
    eval_ragas,
    eval_ragas_slot,
    eval_trackb,
    export_review_bundle,
    probe_fusion,
)
from scs_fkb.models import Chunk, SearchHit  # noqa: E402
from scs_fkb.rag import LLMCache  # noqa: E402
from scs_fkb.retrieve_v2.rewrite import _key as rewrite_cache_key  # noqa: E402
from scs_fkb.retrieve_v2.search import _llm_rewrite_fn  # noqa: E402


def test_accept_all_git_commit_uses_safe_directory(monkeypatch, tmp_path: Path):
    calls: list[list[str]] = []

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        if f"safe.directory={tmp_path}" in cmd:
            raise accept_all.subprocess.CalledProcessError(128, cmd)
        return SimpleNamespace(stdout="abc1234\n")

    monkeypatch.setattr(accept_all.subprocess, "run", fake_run)
    assert accept_all._git_commit(tmp_path) == "abc1234"
    assert calls[0][:3] == ["git", "-c", f"safe.directory={tmp_path}"]
    assert calls[1][:3] == ["git", "-c", "safe.directory=*"]


def test_llm_rewrite_cache_only_reads_local_cache_without_api_key(monkeypatch, tmp_path: Path):
    cache_dir = tmp_path / "llm-cache"
    cache = LLMCache(cache_dir)
    question = "上排修船怎么报备？"
    cache.put(
        rewrite_cache_key(question, "deepseek-v4.1-flash"),
        {"queries": ["渔船维修离港报告", "进出渔港报告"]},
    )
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("SCS_FKB_REWRITE", "on")
    monkeypatch.setenv("SCS_FKB_LLM_CACHE_ONLY", "1")
    monkeypatch.setenv("LLM_MODEL", "deepseek-v4.1-flash")

    fn = _llm_rewrite_fn(tmp_path)
    assert fn is not None
    assert fn(question) == ["渔船维修离港报告", "进出渔港报告"]
    assert fn("没有缓存的普通问题") == []


def test_eval_trackb_graded_ndcg_split_and_bootstrap():
    docs = ["DOC-A", "DOC-B", "DOC-C"]
    rels = {"DOC-B": 3, "DOC-C": 1, "DOC-X": 2}
    scored = eval_trackb.score_ranking(docs, rels)
    assert scored["hit5"] == 1.0
    assert scored["hit10"] == 1.0
    assert scored["mrr"] == 0.5
    assert 0.0 < scored["ndcg_all"] < 1.0

    rows = [
        {"id": f"IR-{i:03d}", "domain": "休渔" if i % 2 == 0 else "网具", "status": "frozen"}
        for i in range(200)
    ]
    dev, test = eval_trackb.stratified_split(rows, test_size=50, seed=20261123)
    assert len(dev) == 150
    assert len(test) == 50
    assert len({r["id"] for r in dev} & {r["id"] for r in test}) == 0

    ci = eval_trackb.bootstrap_ci([1.0, 0.5, 0.8, 0.9], n_boot=200, seed=20261123)
    assert ci is not None and ci[0] <= ci[1]


def test_probe_fusion_loads_20_probes_and_checks_d2():
    probes, env_docs = probe_fusion.load_probe_config(ROOT / "configs" / "eval-fusion.yaml")
    assert len(probes) == 20
    assert "POL-OBS-072" in env_docs

    env_chunk = Chunk("C-1", "POL-OBS-072", "POL-OBS-072", 1, "一", "海洋观测", 4, 0, 4, "public")
    op_chunk = Chunk("C-2", "POL-CLOS-015", "POL-CLOS-015", 1, "三", "休渔时间", 4, 0, 4, "public")
    fake_retriever = SimpleNamespace(
        chunks=[env_chunk, op_chunk],
        search_fused=lambda _q, top_k=20, rerank=False: [
            SearchHit(chunk=env_chunk, score=0.9),
            SearchHit(chunk=op_chunk, score=0.8),
        ],
    )
    report = probe_fusion.evaluate_probes(fake_retriever, probes, env_docs)
    assert report["n"] == 20
    assert report["original_fused"] == 10
    assert report["new_fused"] == 10
    assert report["dual_citation_validity"] == 1.0


def test_eval_ragas_slot_gates_unconfirmed_refs_and_cache_only(monkeypatch, tmp_path: Path):
    refs = tmp_path / "ragas-ref-30.jsonl"
    refs.write_text(
        json.dumps(
            {
                "id": "Y-001",
                "question": "休渔何时开始？",
                "reference_answer": "5月1日12时",
                "review_status": "draft",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    out = tmp_path / "ragas.json"
    rc = eval_ragas_slot.main(
        ["--data-root", str(tmp_path), "--refs", str(refs), "--out", str(out)]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["status"] == "not_run"
    assert payload["n_confirmed"] == 0

    # Cache-only replay with confirmed row
    refs.write_text(
        json.dumps(
            {
                "id": "Y-001",
                "question": "休渔何时开始？",
                "reference_answer": "5月1日12时",
                "review_status": "confirmed",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setenv("SCS_FKB_LLM_CACHE_ONLY", "1")
    monkeypatch.setenv("LLM_MODEL", "deepseek-v4.1-flash")

    chunk = Chunk(
        "C-1", "POL-CLOS-015", "POL-CLOS-015", 1, "三", "5月1日12时休渔。", 8, 0, 8, "public"
    )
    fake_svc = SimpleNamespace(retriever=SimpleNamespace(chunks=[chunk]))
    fake_ans = SimpleNamespace(
        text="5月1日12时开始休渔。 [POL-CLOS-015 §三]",
        citations=[SimpleNamespace(doc_id="POL-CLOS-015", section="三", snippet="5月1日12时")],
        abstained=False,
    )
    monkeypatch.setattr(eval_ragas_slot, "build_service", lambda data_root=None: fake_svc)
    monkeypatch.setattr(eval_ragas_slot, "answer_with_slots", lambda _q, _r: fake_ans)

    cache = LLMCache(tmp_path / "llm-cache")
    contexts = eval_ragas._contexts(fake_svc, fake_ans)
    norm_ans = eval_ragas.normalize_answer(fake_ans.text, drop_gap=True)
    for kind, ans_text in (
        ("faithfulness", norm_ans),
        ("relevancy", norm_ans),
        ("precision", "5月1日12时"),
        ("recall", "5月1日12时"),
    ):
        key = eval_ragas._key(
            kind, "休渔何时开始？", ans_text, contexts, "deepseek-v4.1-flash", "v1"
        )
        cache.put(key, {"score": 1.0})

    out_ok = tmp_path / "ragas-ok.json"
    rc2 = eval_ragas_slot.main(
        [
            "--data-root",
            str(tmp_path),
            "--refs",
            str(refs),
            "--out",
            str(out_ok),
            "--min-confirmed",
            "1",
            "--repeat",
            "1",
        ]
    )
    assert rc2 == 0
    ok_payload = json.loads(out_ok.read_text(encoding="utf-8"))
    assert ok_payload["status"] == "ok"
    assert ok_payload["citation_validity"] == 1.0
    assert ok_payload["ragas_faithfulness"] == 1.0


def test_export_and_apply_review_bundle_roundtrip(tmp_path: Path):
    data_root = tmp_path / "data"
    (data_root / "eval" / "industry").mkdir(parents=True)
    graded_path = data_root / "eval" / "industry" / "retrieval-graded.jsonl"
    graded_path.write_text(
        json.dumps({"id": "IR-001", "doc_id": "DOC-1", "relevance": 3}) + "\n", encoding="utf-8"
    )
    ragas_path = data_root / "eval" / "ragas-ref-30.jsonl"
    ragas_path.write_text(
        json.dumps(
            {
                "id": "Y-001",
                "question": "q1",
                "reference_answer": "ans1",
                "review_status": "draft",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    fusion_cfg = tmp_path / "eval-fusion.yaml"
    fusion_cfg.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "environment_docs": ["POL-OBS-072"],
                "probes": [{"id": "F-01", "question": "q", "status": "draft"}],
            },
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    bundle_dir = tmp_path / "bundle"
    summary = export_review_bundle.export_bundle(
        data_root, bundle_dir, graded_xlsx=None, fusion_config=fusion_cfg, with_slot_answers=False
    )
    assert summary["ragas"]["total"] == 1
    assert summary["fusion"]["total"] == 1

    # Simulate human confirmation in CSVs
    ragas_csv = bundle_dir / "02-ragas-ref-30-review.csv"
    with ragas_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
        fields = list(rows[0].keys())
    rows[0]["review_status"] = "confirmed"
    rows[0]["revised_reference_answer"] = "ans1-revised"
    with ragas_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    res = apply_review_bundle.apply_bundle(
        bundle_dir, data_root, fusion_config=fusion_cfg, apply=True
    )
    assert res["ok"] is True
    assert res["ragas_confirmed"] == 1
    updated = json.loads(ragas_path.read_text(encoding="utf-8").strip())
    assert updated["review_status"] == "confirmed"
    assert updated["reference_answer"] == "ans1-revised"
    assert list(ragas_path.parent.glob("ragas-ref-30.jsonl.bak-*"))
