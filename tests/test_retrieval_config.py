"""The retrieval block of the pipeline config must reach the retriever."""

from pathlib import Path

from scs_fkb.retrieve_v2.search import _retrieval_config


def test_retrieval_config_reads_weights(tmp_path: Path) -> None:
    cfg = tmp_path / "pipeline.yaml"
    cfg.write_text(
        "retrieval:\n"
        "  bm25_weight: 1.7\n"
        "  dense_weight: 2.2\n"
        "  fusion_k: 40\n"
        "  title_boost: 1.1\n",
        encoding="utf-8",
    )
    out = _retrieval_config(cfg)
    assert out["bm25_weight"] == 1.7
    assert out["dense_weight"] == 2.2
    assert out["fusion_k"] == 40
    assert out["title_boost"] == 1.1


def test_missing_config_is_empty(tmp_path: Path) -> None:
    assert _retrieval_config(tmp_path / "absent.yaml") == {}
