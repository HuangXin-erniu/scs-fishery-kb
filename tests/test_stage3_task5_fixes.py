from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from scs_fkb.answer_v3.slots import Slot, _pick_sentence, answer_slot, answer_with_slots
from scs_fkb.audit.detectors import d1, d3, d9
from scs_fkb.audit.schema import AuditRecord
from scs_fkb.bm25 import BM25Index
from scs_fkb.ingest_v2.pipeline import build_v2
from scs_fkb.lexicon import expand_cwp_bilingual
from scs_fkb.models import Chunk
from scs_fkb.retrieve_v2.search import HybridRetriever


def _make_hit(doc_id: str, section: str, text: str, score: float = 0.5) -> SimpleNamespace:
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


def test_partial_and_abstain_end_with_chinese_period() -> None:
    class _EmptyRetriever:
        chunks: list[Chunk] = []
        lexicon: list[dict[str, object]] = []

        def search_queries(self, queries: list[str], top_k: int = 10) -> list[SimpleNamespace]:
            return [_make_hit("POL-TEST-001", "第一条", "这是一条测试规定，内容与问题不直接相关。")]

    ans = answer_with_slots("完全无关的冷门技术问题？", _EmptyRetriever())
    rec = AuditRecord(
        id="T-D3",
        source="test",
        question="完全无关的冷门技术问题？",
        visible_answer=ans.text,
        citations=[{"doc_id": c.doc_id, "section": c.section} for c in ans.citations],
        evidence_ids=[c.doc_id for c in ans.citations],
        abstained=ans.abstained,
    )
    assert d3(rec) == []

    class _NoneRetriever:
        chunks: list[Chunk] = []
        lexicon: list[dict[str, object]] = []

        def search_queries(self, queries: list[str], top_k: int = 10) -> list[SimpleNamespace]:
            return []

    gap_ans = answer_with_slots("完全无检索结果的问题？", _NoneRetriever())
    gap_rec = AuditRecord(
        id="T-GAP",
        source="test",
        question="完全无检索结果的问题？",
        visible_answer=gap_ans.text,
        citations=[],
        evidence_ids=[],
        abstained=gap_ans.abstained,
    )
    assert d3(gap_rec) == []


def test_d1_long_english_and_addressee_split() -> None:
    en_chunk = (
        "Sentence one gives an overview of temperature conditions. "
        "Under SSP585 and SSP126 scenarios, projections differ after 2050 by 1.5 C. "
        "Additional monitoring details follow in later sections of the study."
    ) * 2
    hit_en = _make_hit("PAPER-106", "正文", en_chunk)
    best, best_any = _pick_sentence(Slot("SSP585和SSP126差在哪", "fact"), [hit_en])
    chosen = best or best_any
    assert chosen is not None
    assert len(chosen[0]) < 220

    zh_header = (
        "沿海各省、自治区、直辖市农业农村(渔业)、气象厅(局、委)，中国水产科学研究院、"
        "全国水产技术推广总站、农业农村部渔政保障中心、国家气象中心、"
        "中国气象局公共气象服务中心等单位： "
        "近年来海上极端天气频发，渔业保险风险评估与预警联动需要进一步加强。"
    )
    hit_zh = _make_hit("POL-MOA-FORECAST-227", "正文", zh_header)
    slot_ans = answer_slot(
        Slot("极端天气多了，渔业保险会不会赔得少", "yesno"),
        type(
            "R",
            (),
            {
                "chunks": [hit_zh.chunk],
                "lexicon": [],
                "search_queries": lambda *a, **k: [hit_zh],
            },
        )(),
    )
    rec = AuditRecord(
        id="T-D1",
        source="test",
        question="极端天气多了，渔业保险会不会赔得少",
        visible_answer=f"结论：{slot_ans.text}",
        citations=[{"doc_id": "POL-MOA-FORECAST-227", "section": "正文"}],
        evidence_ids=["POL-MOA-FORECAST-227"],
        abstained=False,
    )
    assert d1(rec, [("正文", zh_header)]) == []


def test_scenario_date_normalization_and_d9_safe_label() -> None:
    chunk_text = "按时回港：所有休渔渔船须在5月1日12时前返回船籍港或指定停泊点。"
    hit = _make_hit("POL-HN-059", "四、休渔要求", chunk_text)

    class _Ret:
        chunks = [hit.chunk]
        lexicon: list[dict[str, object]] = []

        def search_queries(self, queries: list[str], top_k: int = 10) -> list[SimpleNamespace]:
            return [hit]

    q = "4月底了，北海这边是不是5月1号中午12点前就得回港"
    ans = answer_slot(Slot(q, "yesno"), _Ret())
    assert not ans.partial
    rec = AuditRecord(
        id="T-D9",
        source="test",
        question=q,
        visible_answer=f"结论：{ans.text}",
        citations=[{"doc_id": "POL-HN-059", "section": "四、休渔要求"}],
        evidence_ids=["POL-HN-059"],
        abstained=False,
    )
    assert d9(rec, [("四、休渔要求", chunk_text)]) == []


def test_pol_pen_080_negation_polarity_prefers_unlicensed_clause() -> None:
    hit_art9 = _make_hit(
        "POL-PEN-080",
        "第九条",
        (
            "第九条 按照《渔业法》第四十二条规定，对有捕捞许可证的渔船违反许可证关于"
            "作业类型、场所、时限和渔具数量的规定进行捕捞的，没收渔获物和违法所得，可以并处罚款；"
        ),
        score=0.9,
    )
    hit_art8 = _make_hit(
        "POL-PEN-080",
        "第八条",
        (
            "第八条 按照《渔业法》第四十一条规定，对未取得捕捞许可证擅自进行捕捞的，"
            "没收渔获物和违法所得，并处罚款；罚款按下列标准执行："
            "（一）在内陆水域，处以五万元以下罚款。（二）在海洋水域，处以十万元以下罚款。"
        ),
        score=0.8,
    )

    class _Ret:
        chunks = [hit_art9.chunk, hit_art8.chunk]
        lexicon: list[dict[str, object]] = []

        def search_queries(self, queries: list[str], top_k: int = 10) -> list[SimpleNamespace]:
            return [hit_art9, hit_art8]

    ans = answer_with_slots("没有捕捞许可证捕鱼罚多少钱？", _Ret())
    assert ans.citations
    assert ans.citations[0].doc_id == "POL-PEN-080"
    assert ans.citations[0].section == "第八条"
    assert "五万元以下" in ans.text or "十万元以下" in ans.text


def test_cwp_bilingual_expansion_and_search_routing() -> None:
    assert expand_cwp_bilingual("产量、上岸量、捕捞努力量的官方口径差异是什么？") == (
        "产量、上岸量、捕捞努力量的官方口径差异是什么？"
    )
    expanded = expand_cwp_bilingual("CWP 统计口径如何区分捕捞产量、上岸量与捕捞努力量？")
    assert "catch" in expanded and "landings" in expanded and "fishing effort" in expanded

    cwp_chunk = _make_hit(
        "STD-CWP-043",
        "p.1",
        "CWP Handbook defines nominal catch, landings and standard fishing effort concepts.",
    ).chunk
    zh_chunk = _make_hit(
        "OPS-STD-035",
        "p.1",
        "本标准规定了海洋捕捞产量统计口径和调查方法。",
    ).chunk
    ret = HybridRetriever(
        chunks=[cwp_chunk, zh_chunk],
        bm25=BM25Index([cwp_chunk, zh_chunk]),
        dense_index=None,
        encoder=None,
    )
    hits = ret.search("CWP 统计口径如何区分捕捞产量、上岸量与捕捞努力量？", top_k=2, rerank=False)
    assert any(h.chunk.doc_id == "STD-CWP-043" for h in hits)


def test_ingest_v2_supports_multifile_directory_snapshot(tmp_path: Path) -> None:
    raw_dir = tmp_path / "raw" / "STD-CWP-TEST"
    raw_dir.mkdir(parents=True)
    (raw_dir / "a.html").write_text(
        "<html><body><p>Catch and landings glossary page one.</p></body></html>",
        encoding="utf-8",
    )
    (raw_dir / "b.html").write_text(
        "<html><body><p>Fishing effort measures page two.</p></body></html>",
        encoding="utf-8",
    )

    cfg = tmp_path / "corpus.yaml"
    cfg.write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "id": "STD-CWP-TEST",
                        "title": "Test CWP",
                        "format": "html",
                        "location": "raw/STD-CWP-TEST/",
                        "status": "acquired",
                        "sensitivity": "public",
                        "level": "international",
                        "authority_tier": "B",
                        "source_class": "standard",
                        "lifecycle": "active",
                        "license": "public",
                        "currency": {
                            "as_of": "2026-11-03",
                            "basis": "publication",
                            "review_due": "2027-02-01",
                            "cadence": "quarterly",
                        },
                        "hash": hashlib.sha256(b"manifest").hexdigest(),
                        "retrieval": {"channel": "collection", "parseable": True, "note": "test"},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    pipe = tmp_path / "pipeline.yaml"
    pipe.write_text(
        "schema_version: 1\ndocuments:\n  - STD-CWP-TEST\nchunking:\n  max_fallback_chars: 900\n",
        encoding="utf-8",
    )
    res = build_v2(cfg, pipe, tmp_path)
    assert res.documents == 1
    assert res.quarantined == []
    assert res.pages == 2
    assert res.chunks >= 2


def test_eval_ragas_slot_passes_allow_auto_verified(tmp_path: Path) -> None:
    scripts_dir = Path(__file__).resolve().parents[1] / "scripts"
    sys.path.insert(0, str(scripts_dir))
    import eval_ragas_slot  # type: ignore[import-not-found]

    refs = tmp_path / "refs.jsonl"
    refs.write_text(
        json.dumps(
            {
                "id": "R-1",
                "question": "q",
                "reference_answer": "ref",
                "review_status": "auto_verified",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    strict_rows, n_strict, _ = eval_ragas_slot._load_ref_rows(refs, allow_auto_verified=False)
    auto_rows, n_auto, _ = eval_ragas_slot._load_ref_rows(refs, allow_auto_verified=True)
    assert n_strict == 0 and strict_rows == []
    assert n_auto == 1 and len(auto_rows) == 1
