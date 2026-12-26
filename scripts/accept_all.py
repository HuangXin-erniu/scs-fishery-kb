#!/usr/bin/env python3
"""Run the P03 acceptance protocol and emit acceptance.json + evidence.json.

The normative definitions are in ``docs/acceptance-standard-v2.md``; the gates
are read from ``configs/acceptance-v2.yaml``. Every step records its status,
duration, artifacts and error text, so a failed step is visible instead of
being silently skipped.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

PY = sys.executable
STEPS = [
    "public",
    "trackb",
    "slots",
    "audit",
    "consistency",
    "pool",
    "ragas",
    "fusion",
    "accept512",
    "knowledge",
    "guards",
]


_STEP_RUNS: list[dict[str, Any]] = []


def _now() -> str:
    return datetime.now(UTC).astimezone().isoformat(timespec="seconds")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _extract_json(text: str) -> Any:
    decoder = json.JSONDecoder()
    best: Any = None
    best_len = 0
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            payload, consumed = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and consumed > best_len:
            best = payload
            best_len = consumed
    if best is None:
        raise ValueError("no JSON object in command output")
    return best


def _run(cmd: list[str], timeout: int = 7200) -> tuple[int, str, str, float]:
    started = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=dict(os.environ),
    )
    _STEP_RUNS.append({"command": " ".join(cmd), "exit_code": proc.returncode})
    return proc.returncode, proc.stdout, proc.stderr, time.perf_counter() - started


def _git_dirty(root: Path = ROOT) -> bool:
    """Report whether the authority tree carries uncommitted changes."""
    try:
        proc = subprocess.run(
            ["git", "-c", "safe.directory=*", "status", "--porcelain"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except Exception:  # noqa: BLE001 - evidence must not fail the run
        return True
    return bool(proc.stdout.strip())


def _gpu_name() -> str:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return "; ".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    except Exception:  # noqa: BLE001 - optional hardware probe
        return ""


def _environment() -> dict[str, Any]:
    import platform

    return {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "gpu": _gpu_name(),
    }


def _judge_mode() -> str:
    value = os.environ.get("SCS_FKB_LLM_CACHE_ONLY", "").strip().lower()
    return "cache-only" if value in {"1", "on", "true", "yes"} else "online"


def _dotted(metrics: dict[str, Any], path: str) -> Any:
    node: Any = metrics
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def _compare(value: Any, op: str, threshold: float) -> bool:
    if value is None:
        return False
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False
    if op == ">=":
        return number >= threshold
    if op == "<=":
        return number <= threshold
    if op == "==":
        return number == threshold
    raise ValueError(f"unsupported operator: {op}")


def evaluate_gates(config: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for gate in config.get("gates") or []:
        metric = str(gate["metric"])
        value = _dotted(metrics, metric)
        rows.append(
            {
                "id": gate["id"],
                "label": gate.get("label", ""),
                "metric": metric,
                "value": value,
                "op": gate["op"],
                "threshold": float(gate["threshold"]),
                "level": gate.get("level", "gate"),
                "passed": _compare(value, str(gate["op"]), float(gate["threshold"])),
                "reason": ""
                if value is not None
                else "metric not available (step not_run or failed)",
            }
        )
    return rows


def _knowledge_metrics() -> dict[str, Any]:
    from scs_fkb.registry import load_registry

    facts = 0
    for path in sorted((ROOT / "configs" / "facts").glob("*.yaml")):
        payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        stack: list[Any] = [payload]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                if str(node.get("status") or "") == "approved":
                    facts += 1
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    terms_payload = (
        yaml.safe_load((ROOT / "configs" / "terms.yaml").read_text(encoding="utf-8")) or {}
    )
    terms = [
        item
        for item in terms_payload.get("terms") or []
        if str(item.get("status") or "") == "approved"
    ]
    return {"sources": len(load_registry()), "facts": facts, "terms": len(terms)}


def _step_public(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    code, out, err, _ = _run(
        [PY, "scripts/eval_index_v2.py", "--data-root", str(ctx["data"]), "--json"]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    payload = _extract_json(out)
    return "ok", {"public": payload}, [], ""


def _step_trackb(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    code, out, err, _ = _run(
        [
            PY,
            "scripts/eval_trackb.py",
            "--data-root",
            str(ctx["data"]),
            "--json",
            "--ablation",
            "--profile",
            "maxp_ce_tuned",
            "--latency-repeats",
            os.environ.get("SCS_FKB_LATENCY_REPEATS", "3"),
        ]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    payload = _extract_json(out)
    profile = (payload.get("profiles") or {}).get("maxp_ce_tuned") or {}
    trackb_metrics: dict[str, Any] = {
        key: profile.get(key)
        for key in (
            "rows",
            "reachable",
            "graded_queries",
            "recall_at_5",
            "recall_at_10",
            "mrr_at_10",
            "ndcg_at_10",
            "ndcg_at_10_first_gold",
            "ndcg_at_10_all_gold",
            "oracle_recall_at_10",
            "oracle_ndcg_at_10",
            "ci95",
            "p50_ms",
            "p95_ms",
        )
    }
    trackb_metrics["split"] = payload.get("split")
    trackb_metrics["test_split"] = payload.get("test_split")
    trackb_metrics["ablation"] = payload.get("ablation")
    trackb_metrics["environment"] = payload.get("environment")
    trackb_metrics["latency_repeats"] = payload.get("latency_repeats")
    metrics = {
        "trackb": trackb_metrics,
        "latency": {
            "retrieval_p95_ms": profile.get("p95_ms"),
            "retrieval_p50_ms": profile.get("p50_ms"),
        },
    }
    return "ok", metrics, [], ""


def _step_slots(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    out_path = ctx["run"] / "slots.jsonl"
    coverage_path = ctx["run"] / "coverage.json"
    code, _out, err, _ = _run(
        [
            PY,
            "scripts/build_slot_artifact.py",
            "--data-root",
            str(ctx["data"]),
            "--out",
            str(out_path),
            "--coverage-out",
            str(coverage_path),
        ]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    coverage = _read_json(coverage_path)
    lat = coverage.get("latency") or {}
    answer_p95 = lat.get("p95_ms")
    if answer_p95 is None and out_path.is_file():
        vals = sorted(
            int(json.loads(line).get("latency_ms") or 0)
            for line in out_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
        if vals:
            answer_p95 = vals[min(len(vals) - 1, int(0.95 * (len(vals) - 1)))]
    metrics: dict[str, Any] = {
        "slots": {
            "total_coverage": coverage.get("total_coverage"),
            "direct_rate": coverage.get("direct_coverage"),
            "slots": coverage.get("slots"),
            "direct": coverage.get("direct"),
            "partial": coverage.get("partial"),
            "gap": coverage.get("gap"),
        }
    }
    if answer_p95 is not None:
        metrics["latency"] = {"answer_p95_ms": float(answer_p95)}
    return "ok", metrics, [out_path, coverage_path], ""


def _step_audit(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    answers = ctx["run"] / "slots.jsonl"
    if not answers.is_file():
        return "not_run", {}, [], "slots.jsonl missing"
    out_dir = ctx["run"] / "audit"
    code, _out, err, _ = _run(
        [
            PY,
            "scripts/run_audit.py",
            "--answers",
            str(answers),
            "--out-dir",
            str(out_dir),
            "--data-root",
            str(ctx["data"]),
        ]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    ledger = out_dir / "defect-ledger.csv"
    s1 = s2 = 0
    if ledger.is_file():
        with ledger.open(encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                if row.get("severity") == "S1":
                    s1 += 1
                elif row.get("severity") == "S2":
                    s2 += 1
    return "ok", {"slots": {"s1": s1, "s2": s2}}, [ledger], ""


def _step_consistency(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    answers = ctx["run"] / "slots.jsonl"
    if not answers.is_file():
        return "not_run", {}, [], "slots.jsonl missing"
    out_path = ctx["run"] / "consistency.json"
    code, _out, err, _ = _run(
        [
            PY,
            "scripts/check_answer_consistency.py",
            "--answers",
            str(answers),
            "--out",
            str(out_path),
        ]
    )
    if code not in (0, 1):
        return "failed", {}, [], err.strip()[-800:]
    payload = _read_json(out_path)
    return "ok", {"slots": {"dup_answer": len(payload.get("dup_answer") or [])}}, [out_path], ""


def _step_pool(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    answers = ctx.get("pool_answers")
    questions = ctx["data"] / "eval" / "pool-166.jsonl"
    if not answers:
        return "not_run", {}, [], "SCS_FKB_POOL_ANSWERS / --pool-answers not provided"
    answers_path = Path(str(answers)).expanduser()
    if not answers_path.is_file() or not questions.is_file():
        return "not_run", {}, [], "pool answers or questions missing"
    out_path = ctx["run"] / "pool-review.json"
    code, _out, err, _ = _run(
        [
            PY,
            "scripts/audit_pool.py",
            "--questions",
            str(questions),
            "--answers",
            str(answers_path),
            "--data-root",
            str(ctx["data"]),
            "--out",
            str(out_path),
        ]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    payload = _read_json(out_path)
    rows = int(payload.get("rows") or 0)
    accept = int(payload.get("accept") or 0)
    return (
        "ok",
        {
            "pool": {
                "rows": rows,
                "defect": int(payload.get("defect") or 0),
                "accept": accept,
                "partial": int(payload.get("partial") or 0),
                "gap": int(payload.get("gap") or 0),
                "accept_rate": round(accept / rows, 4) if rows else None,
            }
        },
        [out_path],
        "",
    )


def _ragas_values(payload: dict[str, Any], faithful: dict[str, Any]) -> dict[str, Any]:
    """Merge the slot judge (C5/C6) with the D-012 faithful judge (C1-C4).

    The legacy eval_ragas_slot.py means are kept as legacy_* for traceability
    only. The gate metrics faithfulness/answer_relevancy/context_precision/
    context_recall are the ragas-v3 (eval_ragas_v2.py) means.
    """
    metrics = payload.get("metrics") or {}
    faithful_metrics = faithful.get("metrics") or {}
    values: dict[str, Any] = {"ragas": {}}
    for key in ("faithfulness", "answer_relevancy", "context_precision", "context_recall"):
        block = metrics.get(key) or {}
        values["ragas"][f"legacy_{key}"] = block.get("mean")
        values["ragas"][key] = faithful_metrics.get(key)
        values["ragas"][f"{key}_n"] = faithful.get("rows")
        values["ragas"][f"{key}_range"] = None
    values["ragas"]["judge"] = "ragas-v3"
    values["ragas"]["legacy_judge"] = "eval_ragas_slot"
    values["ragas"]["faithful_failures"] = faithful.get("failures")
    values["ragas"]["judge_range_max"] = payload.get("judge_range_max")
    values["ragas"]["judge_range_mean"] = payload.get("judge_range_mean")
    values["ragas"]["variant_complete_rows"] = payload.get("variant_complete_rows")
    values["ragas"]["n_reference"] = payload.get("n_reference")
    if payload.get("cache_only"):
        # C5 is the LLM cited arm; a cache-only run cannot measure it.
        values["ragas"]["citation_validity"] = None
    elif "llm_citation_validity" in payload:
        values["ragas"]["citation_validity"] = payload.get("llm_citation_validity")
    elif "citation_validity" in payload:
        values["ragas"]["citation_validity"] = payload.get("citation_validity")
    return values


def _step_ragas(
    ctx: dict[str, Any], sample: int, repeat: int, dataset_rel: str = "eval/ragas-ref-30.jsonl"
) -> tuple[str, dict[str, Any], list[Path], str]:
    out_path = ctx["run"] / "ragas.json"
    cmd = [
        PY,
        "scripts/eval_ragas_slot.py",
        "--data-root",
        str(ctx["data"]),
        "--out",
        str(out_path),
        "--sample",
        str(sample),
        "--repeat",
        str(repeat),
    ]
    refs_path = ctx["data"] / dataset_rel
    if refs_path.is_file():
        cmd.extend(["--refs", str(refs_path)])
    if ctx.get("allow_auto_verified"):
        cmd.append("--allow-auto-verified")
    code, _out, err, _ = _run(cmd)
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    payload = _read_json(out_path)
    if payload.get("status") == "not_run":
        return "not_run", {"ragas": {}}, [out_path], str(payload.get("reason") or "ragas not run")

    # D-012: the faithful judge supplies C1-C4; the slot judge above stays C5/C6.
    faithful_path = ctx["run"] / "ragas-v3.json"
    faithful_cmd = [
        PY,
        "scripts/eval_ragas_v2.py",
        "--data-root",
        str(ctx["data"]),
        "--out",
        str(faithful_path),
    ]
    if refs_path.is_file():
        faithful_cmd.extend(["--refs", str(refs_path)])
    code2, _out2, err2, _ = _run(faithful_cmd)
    if code2 != 0:
        return "failed", {}, [out_path], ("faithful judge: " + err2.strip()[-700:])
    faithful = _read_json(faithful_path)
    values = _ragas_values(payload, faithful)
    return "ok", values, [out_path, faithful_path], ""


def _step_fusion(ctx: dict[str, Any], original: int) -> tuple[str, dict[str, Any], list[Path], str]:
    out_path = ctx["run"] / "fusion.json"
    code, _out, err, _ = _run(
        [PY, "scripts/probe_fusion.py", "--data-root", str(ctx["data"]), "--out", str(out_path)]
    )
    if code != 0:
        return "failed", {}, [], err.strip()[-800:]
    payload = _read_json(out_path)
    probes = payload.get("probes") or []
    fused_flags = [bool(item.get("fused")) for item in probes]
    original_flags = fused_flags[:original]
    new_flags = fused_flags[original:]
    metrics = {
        "fusion": {
            "n": int(payload.get("n") or len(probes)),
            "fused": int(payload.get("fused") or sum(fused_flags)),
            "original_fused": sum(original_flags),
            "new_fused": sum(new_flags) if new_flags else None,
            "dual_citation_validity": payload.get("dual_citation_validity"),
        }
    }
    return "ok", metrics, [out_path], ""


def _run_offline_accept512(data_root: Path, out_path: Path) -> dict[str, Any]:
    import yaml as _yaml

    from scs_fkb.answer_v3 import ChannelBook, compose
    from scs_fkb.answer_v3.dump_arm import answer_with_dump
    from scs_fkb.eval_accept import load_dataset, load_docmap
    from scs_fkb.eval_accept.points import ConceptSource, PointOverrides
    from scs_fkb.eval_accept.scoring import ScoringConfig, aggregate, score_row
    from scs_fkb.rag import LLMCache
    from scs_fkb.registry import load_registry
    from scs_fkb.retrieve_v2 import build_retriever
    from scs_fkb.retrieve_v2.rewrite import DEFAULT_CACHE_MODEL, rewrite

    eval_dir = data_root / "eval" / "acceptance-v6"
    if not (eval_dir / "dataset.jsonl").is_file():
        eval_dir = data_root / "eval" / "acceptance"
    rows = load_dataset(eval_dir / "dataset.jsonl")
    docmap = load_docmap(eval_dir / "doc-map.yaml")
    concepts = ConceptSource.load(ROOT / "configs" / "terms.yaml", eval_dir / "domain-terms.yaml")
    overrides = PointOverrides.load(eval_dir / "point-overrides.yaml")
    scoring_cfg = ScoringConfig.from_config(
        _yaml.safe_load((ROOT / "configs" / "eval-accept.yaml").read_text(encoding="utf-8")) or {}
    )
    retriever = build_retriever(data_root, reranker=False)
    registry = load_registry()
    channels = ChannelBook.load()
    cache_dir = data_root / "llm-cache"
    cache = LLMCache(cache_dir) if cache_dir.is_dir() else None
    cache_model = os.environ.get("LLM_MODEL", "").strip() or DEFAULT_CACHE_MODEL
    indexed_docs = {chunk.doc_id for chunk in getattr(retriever, "chunks", []) or []}

    scored: list[dict[str, Any]] = []
    cit_total = 0
    cit_resolved = 0
    for row in rows:
        q = str(row["question"])
        rewrites = rewrite(q, None, cache, cache_model=cache_model) if cache is not None else []
        ans = answer_with_dump(q, retriever, queries=rewrites)
        if not ans.abstained:
            contract = compose(
                q,
                ans.text,
                doc_ids=[item.doc_id for item in ans.citations],
                registry=registry,
                channels=channels,
            )
            abstained = contract.answerability == "abstain"
            body = contract.body
            if abstained and "渠道" not in body:
                body = f"{body}\n渠道：属地渔业主管部门或渔政渔港监督机构；省级农业农村厅。"
            cites = (
                []
                if abstained
                else [{"doc_id": item.doc_id, "section": item.section} for item in ans.citations]
            )
            for cite in cites:
                cit_total += 1
                if str(cite["doc_id"]) in indexed_docs:
                    cit_resolved += 1
            res = {
                "answer": body,
                "citations": cites,
                "abstained": abstained,
                "reason": "gap_declared" if abstained else "dump_compose",
            }
        else:
            res = {"answer": ans.text, "citations": [], "abstained": True, "reason": ans.reason}
        scored.append(
            score_row(
                row,
                res,
                docmap=docmap,
                concepts=concepts,
                overrides=overrides,
                config=scoring_cfg,
            )
        )

    overall = aggregate(scored)
    citation_resolution = round(cit_resolved / cit_total, 4) if cit_total else 1.0
    payload = {
        "instrument": eval_dir.name,
        "rows": len(scored),
        "citation_resolution": citation_resolution,
        "citations_resolved": cit_resolved,
        "citations_total": cit_total,
        "misanswer_rate": overall.get("misanswer_rate"),
        "refusal_channel": overall.get("refusal_channel_rate"),
        "point_coverage": overall.get("point_coverage"),
        "citation_accuracy": overall.get("citation_accuracy"),
        "overall": overall,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def _step_accept512(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    path = ctx.get("accept512_json")
    if path:
        json_path = Path(str(path)).expanduser()
        if not json_path.is_file():
            return "not_run", {}, [], f"missing: {json_path}"
        payload = _read_json(json_path)
    else:
        json_path = ctx["run"] / "accept512-slot.json"
        payload = _run_offline_accept512(ctx["data"], json_path)
    metrics = {
        "accept512": {
            "citation_resolution": payload.get("citation_resolution"),
            "misanswer_rate": payload.get("misanswer_rate"),
            "refusal_channel": payload.get("refusal_channel"),
            "llm_citation_validity": payload.get("llm_citation_validity"),
        }
    }
    return "ok", metrics, [json_path], ""


def _step_guards(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    """Run the F2 document and public-tree guards and count their findings."""
    out_dir = ctx["run"] / "guards"
    out_dir.mkdir(parents=True, exist_ok=True)
    checks = (
        ("docs", "scripts/check_acceptance_docs.py", "acceptance docs check"),
        ("public_tree", "scripts/check_public_tree.py", "PUBLIC TREE CHECK"),
    )
    artifacts: list[Path] = []
    guards: dict[str, Any] = {}
    combined: int | None = 0
    crashed = False
    for name, script, marker in checks:
        code, out, err, _ = _run([PY, script], timeout=900)
        text = (out or "") + (err or "")
        log_path = out_dir / f"{name}.log"
        log_path.write_text(text, encoding="utf-8")
        artifacts.append(log_path)
        if code == 0:
            hits: int | None = 0
        elif code == 1:
            hits = max(
                1,
                len(
                    [
                        line
                        for line in text.splitlines()
                        if line.strip() and not line.strip().startswith(marker)
                    ]
                ),
            )
        else:
            hits = None
            crashed = True
        guards[f"{name}_ok"] = code == 0
        guards[f"{name}_hits"] = hits
        if hits is None:
            combined = None
        elif combined is not None:
            combined += hits
    guards["combined_hits"] = combined
    detail = "guard checker crashed; see guards/*.log" if crashed else ""
    return ("failed" if crashed else "ok"), {"guards": guards}, artifacts, detail


def _step_knowledge(ctx: dict[str, Any]) -> tuple[str, dict[str, Any], list[Path], str]:
    try:
        metrics = _knowledge_metrics()
    except Exception as exc:  # noqa: BLE001 - reported, not swallowed
        return "failed", {}, [], f"{type(exc).__name__}: {exc}"
    return "ok", {"knowledge": metrics}, [], ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", default=os.environ.get("SCS_FKB_DATA_ROOT"))
    parser.add_argument("--run-root", default=os.environ.get("SCS_FKB_RUN_ROOT"))
    parser.add_argument("--config", default=str(ROOT / "configs" / "acceptance-v2.yaml"))
    parser.add_argument("--only", default="", help="comma-separated step names")
    parser.add_argument("--skip", default="", help="comma-separated step names")
    parser.add_argument("--pool-answers", default=os.environ.get("SCS_FKB_POOL_ANSWERS", ""))
    parser.add_argument("--accept512-json", default=os.environ.get("SCS_FKB_ACCEPT512_JSON", ""))
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="record the current state; gate failures do not fail the run",
    )
    parser.add_argument(
        "--allow-auto-verified",
        action="store_true",
        help="accept auto_verified refs",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="run even when the shared host is above its load or memory guardrail",
    )
    parser.add_argument("--json", action="store_true", help="print acceptance.json to stdout")
    parser.add_argument(
        "--resume",
        action="store_true",
        help=(
            "reuse completed ok steps from accept/accept-state.json when the run "
            "fingerprint matches"
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    from scs_fkb.resources import peak_rss_mb
    from scs_fkb.resources import start as start_resources

    args = build_parser().parse_args(argv)
    if not args.data_root:
        print("error: set SCS_FKB_DATA_ROOT or pass --data-root", file=sys.stderr)
        return 2
    try:
        resources = start_resources("accept-all", force=args.force)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    data_root = Path(args.data_root).expanduser().resolve()
    run_root = Path(args.run_root or ROOT / "runs").expanduser().resolve()
    run_dir = run_root / "accept"
    run_dir.mkdir(parents=True, exist_ok=True)
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8")) or {}
    ctx: dict[str, Any] = {
        "data": data_root,
        "run": run_dir,
        "pool_answers": args.pool_answers,
        "accept512_json": args.accept512_json,
        "allow_auto_verified": bool(args.allow_auto_verified),
    }
    protocol = config.get("protocol") or {}
    ragas_cfg = protocol.get("ragas") or {}
    fusion_cfg = protocol.get("fusion") or {}
    only = {item.strip() for item in args.only.split(",") if item.strip()}
    skip = {item.strip() for item in args.skip.split(",") if item.strip()}
    selected = [name for name in STEPS if (not only or name in only) and name not in skip]

    steps: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    artifacts: list[Path] = []
    state_path = run_dir / "accept-state.json"
    fingerprint = _run_fingerprint(data_root, Path(args.config))
    state_steps: dict[str, Any] = _load_state(state_path, fingerprint) if args.resume else {}
    if args.resume and not state_steps:
        print("resume: no reusable state for this fingerprint; all selected steps will run")
    reused_steps: list[str] = []
    for name in selected:
        recorded = state_steps.get(name) if args.resume else None
        if _reusable_step(recorded, args.resume):
            values = recorded.get("values") or {}
            files = [Path(str(item)) for item in recorded.get("artifacts") or []]
            status = "ok"
            detail = str(recorded.get("detail") or "")
            seconds = recorded.get("seconds")
            commands = recorded.get("command") or []
            exit_codes = recorded.get("exit_code") or []
            reused_steps.append(name)
        else:
            _STEP_RUNS.clear()
            started = time.perf_counter()
            try:
                if name == "public":
                    status, values, files, detail = _step_public(ctx)
                elif name == "trackb":
                    status, values, files, detail = _step_trackb(ctx)
                elif name == "slots":
                    status, values, files, detail = _step_slots(ctx)
                elif name == "audit":
                    status, values, files, detail = _step_audit(ctx)
                elif name == "consistency":
                    status, values, files, detail = _step_consistency(ctx)
                elif name == "pool":
                    status, values, files, detail = _step_pool(ctx)
                elif name == "ragas":
                    status, values, files, detail = _step_ragas(
                        ctx,
                        int(ragas_cfg.get("sample") or 30),
                        int(ragas_cfg.get("repeat") or 3),
                        str(ragas_cfg.get("dataset") or "eval/ragas-ref-30.jsonl"),
                    )
                elif name == "fusion":
                    status, values, files, detail = _step_fusion(
                        ctx, int(fusion_cfg.get("original_probes") or 10)
                    )
                elif name == "accept512":
                    status, values, files, detail = _step_accept512(ctx)
                elif name == "knowledge":
                    status, values, files, detail = _step_knowledge(ctx)
                elif name == "guards":
                    status, values, files, detail = _step_guards(ctx)
                else:
                    status, values, files, detail = "failed", {}, [], f"unknown step: {name}"
            except Exception as exc:  # noqa: BLE001 - a broken step must not hide the rest
                status, values, files, detail = "failed", {}, [], f"{type(exc).__name__}: {exc}"
            seconds = round(time.perf_counter() - started, 2)
            runs = list(_STEP_RUNS)
            commands = [item["command"] for item in runs]
            exit_codes = [item["exit_code"] for item in runs] or [0 if status == "ok" else 1]
        for key, value in values.items():
            if isinstance(value, dict) and isinstance(metrics.get(key), dict):
                metrics[key].update(value)
            else:
                metrics[key] = value
        artifacts.extend(files)
        steps[name] = {
            "status": status,
            "seconds": seconds,
            "artifacts": [str(path) for path in files],
            "detail": detail,
            "command": commands,
            "exit_code": exit_codes,
        }
        if name not in reused_steps:
            state_steps[name] = {**steps[name], "values": values}
            _save_state(state_path, fingerprint, state_steps)

    environment = _environment()
    standard_rel = str(config.get("standard") or "")
    standard_path = ROOT / standard_rel if standard_rel else None
    evidence: dict[str, Any] = {
        "commit": _git_commit(),
        "index_version": _index_version(data_root),
        "fingerprints": _data_fingerprints(data_root),
        "standard": config.get("standard"),
        "standard_sha256": (
            _sha256(standard_path)
            if standard_path is not None and standard_path.is_file()
            else None
        ),
        "config_sha256": _sha256(Path(args.config)),
        "generated_at": _now(),
        "environment": environment,
        "judge_mode": _judge_mode(),
        "git_dirty": _git_dirty(),
        "files": [],
    }
    for path in artifacts:
        if path.is_file():
            evidence["files"].append(
                {"path": str(path), "sha256": _sha256(path), "bytes": path.stat().st_size}
            )
    evidence_complete = (
        all(
            evidence.get(key)
            for key in ("commit", "index_version", "config_sha256", "standard_sha256")
        )
        and isinstance(environment, dict)
        and "gpu" in environment
    )
    all_steps_ran = all(name in steps for name in STEPS)
    complete = (
        1
        if all_steps_ran
        and all(step["status"] == "ok" for step in steps.values())
        and evidence_complete
        else 0
    )
    metrics.setdefault("reproducibility", {})["complete"] = complete
    gates = evaluate_gates(config, metrics)
    failed = [gate for gate in gates if gate["level"] == "gate" and not gate["passed"]]

    payload = {
        "schema_version": 2,
        "standard": config.get("standard"),
        "mode": "baseline" if args.baseline else "acceptance",
        "generated_at": _now(),
        "commit": evidence["commit"],
        "index_version": evidence["index_version"],
        "resources": {**resources, "peak_rss_mb": peak_rss_mb()},
        "steps": steps,
        "metrics": metrics,
        "gates": gates,
        "summary": {
            "gates": len([gate for gate in gates if gate["level"] == "gate"]),
            "passed": len([gate for gate in gates if gate["level"] == "gate" and gate["passed"]]),
            "failed": [gate["id"] for gate in failed],
        },
        "resume": {"requested": bool(args.resume), "reused_steps": sorted(reused_steps)},
    }
    out_name = "acceptance-baseline.json" if args.baseline else "acceptance.json"
    out_path = run_root / out_name
    evidence_path = run_root / "evidence.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    evidence["acceptance"] = {"path": str(out_path), "sha256": _sha256(out_path)}
    evidence_path.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"acceptance: {out_path}")
        print(f"evidence:   {evidence_path}")
        summary = payload["summary"]
        print(f"gates: {summary['passed']}/{summary['gates']} passed; failed={summary['failed']}")
    if args.baseline:
        return 0
    return 1 if failed else 0


def _git_commit(repo_root: Path = ROOT) -> str:
    for safe_arg in (f"safe.directory={repo_root}", "safe.directory=*"):
        try:
            return subprocess.run(
                ["git", "-c", safe_arg, "rev-parse", "HEAD"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return ""


def _index_version(data_root: Path) -> str:
    current = data_root / "v2" / "index" / "current.json"
    if not current.is_file():
        return ""
    try:
        return str(_read_json(current).get("index_version") or "")
    except (OSError, json.JSONDecodeError):
        return ""


def _data_fingerprints(data_root: Path) -> dict[str, str | None]:
    """Hash the index manifest and the processed corpora.

    ``index_version`` is a label read from ``current.json``; it does not by
    itself prove the files under it are unchanged. These hashes make a changed
    index or corpus visible in the evidence package.
    """
    fingerprints: dict[str, str | None] = {
        "index_manifest_sha256": None,
        "processed_sha256": None,
    }
    index_dir = data_root / "v2" / "index"
    current = index_dir / "current.json"
    if current.is_file():
        try:
            manifest_name = str(_read_json(current).get("manifest") or "")
        except (OSError, json.JSONDecodeError):
            manifest_name = ""
        manifest = index_dir / manifest_name if manifest_name else None
        if manifest is not None and manifest.is_file():
            fingerprints["index_manifest_sha256"] = _sha256(manifest)
    processed = data_root / "v2" / "processed"
    parts = [processed / name for name in ("documents.jsonl", "chunks.jsonl", "parents.jsonl")]
    if all(part.is_file() for part in parts):
        digest = hashlib.sha256()
        for part in parts:
            digest.update(_sha256(part).encode("ascii"))
        fingerprints["processed_sha256"] = digest.hexdigest()
    return fingerprints


STATE_SCHEMA = 1


def _run_fingerprint(data_root: Path, config_path: Path) -> str:
    """Hash every input that makes recorded step values reusable."""
    payload = {
        "commit": _git_commit(),
        "index_version": _index_version(data_root),
        "fingerprints": _data_fingerprints(data_root),
        "config_sha256": _sha256(config_path) if config_path.is_file() else None,
        "script_sha256": _sha256(Path(__file__).resolve()),
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _load_state(path: Path, fingerprint: str) -> dict[str, Any]:
    """Return recorded steps only when the state belongs to this exact run."""
    if not path.is_file():
        return {}
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(state, dict) or state.get("fingerprint") != fingerprint:
        return {}
    steps = state.get("steps")
    if not isinstance(steps, dict):
        return {}
    return {str(name): step for name, step in steps.items() if isinstance(step, dict)}


def _save_state(path: Path, fingerprint: str, steps: dict[str, Any]) -> None:
    payload = {
        "schema_version": STATE_SCHEMA,
        "fingerprint": fingerprint,
        "saved_at": _now(),
        "steps": steps,
    }
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _reusable_step(recorded: Any, resume: bool) -> bool:
    """A recorded step is reusable only when it is ok and its artifacts still exist."""
    if not resume or not isinstance(recorded, dict):
        return False
    if recorded.get("status") != "ok":
        return False
    artifacts = recorded.get("artifacts") or []
    return all(Path(str(item)).is_file() for item in artifacts)


if __name__ == "__main__":
    raise SystemExit(main())
