from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

from scs_fkb.answer_v3 import (
    AnswerContract,
    AsOf,
    Channel,
    NumericAnchor,
    synthesize_contract,
)
from scs_fkb.answer_v3.contract import SlotView
from scs_fkb.answer_v3.dump_arm import (
    _has_sufficient_grounding,
    _overlap,
    answer_with_dump,
)
from scs_fkb.models import Chunk

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import accept_all, tune_trackb_cv  # noqa: E402


def _hit(doc_id: str, section: str, text: str, score: float = 0.8) -> SimpleNamespace:
    chunk = Chunk(
        chunk_id=f"{doc_id}-0001",
        doc_id=doc_id,
        section=section,
        text=text,
        page=1,
        char_start=0,
        char_end=len(text),
        token_count=len(text),
        sensitivity="public",
        source_id=doc_id,
    )
    return SimpleNamespace(chunk=chunk, score=score)


def test_dump_grounding_year_metric_requires_same_sentence() -> None:
    eco_hit = _hit(
        "STAT-ECO-111",
        "一、监测概况",
        "2024年中国海洋生态预警监测公报显示，近岸海水生态整体稳定；文中另提及远洋捕捞生态调查。",
    )
    ok, reason = _has_sufficient_grounding("2024年南海区海洋捕捞产量是多少？", [eco_hit])
    assert not ok
    assert reason == "insufficient_year:2024"

    class _EcoRetriever:
        depth = 20

        def search_queries(self, queries: list[str], top_k: int = 10) -> list[SimpleNamespace]:
            return [eco_hit]

    ans = answer_with_dump("2024年南海区海洋捕捞产量是多少？", _EcoRetriever())
    assert ans.abstained
    assert "渠道" in ans.text

    stat_hit = _hit(
        "STAT-YB-001",
        "捕捞统计",
        "2023年南海区海洋捕捞产量为312.5万吨，保持稳中有降趋势。",
    )
    ok2, reason2 = _has_sufficient_grounding("2023年南海区海洋捕捞产量是多少？", [stat_hit])
    assert ok2
    assert reason2 == "ok"


def test_dump_grounding_concepts_definitions_and_overlap() -> None:
    hit = _hit("DOC-1", "正文", "渔船抵押登记应当向船籍港登记机关申请，SST距平图用于海域观测。")
    ok_def, r_def = _has_sufficient_grounding("“生态承载力”和“最大可持续产量”如何定义？", [hit])
    assert not ok_def
    assert r_def == "insufficient_definition"

    ok_rate, r_rate = _has_sufficient_grounding("渔船抵押贷款利率怎么确定？", [hit])
    assert not ok_rate
    assert r_rate == "insufficient_concept:抵押贷款"

    ok_sst, r_sst = _has_sufficient_grounding("如何解读SST与叶绿素图像？", [hit])
    assert not ok_sst
    assert r_sst == "insufficient_forecast_interpretation"

    assert _overlap("在SSP585情景下海洋鱼类分布变化明显。", "SSP585下鱼类分布") >= 2


def test_accept512_json_handoff_and_slots_latency(tmp_path: Path, monkeypatch: object) -> None:
    slots_path = tmp_path / "slots.jsonl"
    rows = [{"id": f"Q-{i}", "latency_ms": i + 10} for i in range(1, 21)]
    slots_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    cov_path = tmp_path / "coverage.json"
    cov_path.write_text(
        json.dumps(
            {
                "total_coverage": 0.9,
                "direct_coverage": 0.8,
                "slots": 20,
                "direct": 16,
                "partial": 2,
                "gap": 2,
                "latency": {"mean_ms": 20.5, "p50_ms": 20, "p95_ms": 29},
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(accept_all, "_run", lambda cmd: (0, "", "", 0.1))  # type: ignore[attr-defined]
    slot_status, slot_metrics, _, slot_err = accept_all._step_slots(
        {"data": tmp_path, "run": tmp_path}
    )
    assert slot_status == "ok", slot_err
    assert slot_metrics["latency"]["answer_p95_ms"] == 29.0

    accept_file = tmp_path / "accept512-offline.json"
    accept_file.write_text(
        json.dumps(
            {
                "instrument": "acceptance-v6",
                "rows": 512,
                "citation_resolution": 1.0,
                "misanswer_rate": 0.0,
                "refusal_channel": 1.0,
            }
        ),
        encoding="utf-8",
    )
    status, metrics, _, err = accept_all._step_accept512({"accept512_json": str(accept_file)})
    assert status == "ok", err
    assert metrics["accept512"]["citation_resolution"] == 1.0
    assert metrics["accept512"]["misanswer_rate"] == 0.0
    assert metrics["accept512"]["refusal_channel"] == 1.0
    assert metrics["accept512"]["citation_resolution"] == 1.0


def test_diagnose_dev_isolates_test_rows() -> None:
    dev_rows = [
        {
            "id": "IR-1",
            "domain": "休渔",
            "question": "休渔时间是什么时候？",
            "gold_docs": [{"doc_id": "DOC-A"}],
        },
        {
            "id": "IR-2",
            "domain": "休渔",
            "question": "刺网网目标准多少？",
            "gold_docs": [{"doc_id": "DOC-B"}],
        },
    ]
    hits_by_id = {
        "IR-1": [_hit("DOC-A", "第一条", "自5月1日12时至8月16日12时实行伏季休渔。", 0.9)],
        "IR-2": [_hit("DOC-OTHER", "第一条", "不相关文本", 0.5)],
    }
    docs = {
        "DOC-A": {
            "doc_id": "DOC-A",
            "title": "南海伏季休渔通告",
            "doc_type": "通告",
            "authority": "农业农村部",
        },
        "DOC-B": {
            "doc_id": "DOC-B",
            "title": "网具最小网目尺寸标准",
            "doc_type": "标准",
            "authority": "农业农村部",
        },
        "DOC-OTHER": {
            "doc_id": "DOC-OTHER",
            "title": "其他通知",
            "doc_type": "通知",
            "authority": "",
        },
    }
    diag = tune_trackb_cv.diagnose_dev(
        dev_rows,
        hits_by_id,
        {},
        docs,
        {},
        {"DOC-A", "DOC-B", "DOC-OTHER"},
        weights=(0.6, 0.15, 0.15, 0.1),
        ce_weight=0.0,
        normalize_fused=True,
    )
    assert diag["dev_eligible"] == 2
    assert diag["oracle_recall_in_depth"] == 0.5
    assert diag["miss_count"] == 1
    assert diag["misses"][0]["id"] == "IR-2"


def test_slot_synthesis_preserves_citations_asof_and_gaps() -> None:
    contract = AnswerContract(
        answerability="partial",
        conclusion="南海伏季休渔时间为5月1日12时至8月16日12时 [POL-CLOS-015 §一]。",
        conditions=("刺网禁止在休渔期间作业 [POL-CLOS-015 §二]。",),
        gap=("各省专项特许捕捞细则尚未完全录入。",),
        channel=(Channel(name="属地渔业主管部门", hint="办理休渔备案"),),
        as_of=AsOf(declared="2024年现行通告", basis="现行有效口径"),
        numbers=(NumericAnchor(value="12", unit="时", basis="起止时刻"),),
        slots=(
            SlotView(
                text="休渔时间为5月1日12时至8月16日12时。",
                doc_id="POL-CLOS-015",
                section="一",
                kind="time",
            ),
        ),
        body="fallback body",
    )
    synth = synthesize_contract(contract)
    assert synth.grounded_verified
    assert "[POL-CLOS-015 §一]" in synth.text
    assert "[POL-CLOS-015 §二]" in synth.text
    assert "时效口径：2024年现行通告" in synth.text
    assert "缺口：各省专项特许捕捞细则尚未完全录入。" in synth.text
    assert "渠道：属地渔业主管部门（办理休渔备案）" in synth.text
