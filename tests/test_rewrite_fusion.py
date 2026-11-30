import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs_fkb.index_v2.store import prune_versions  # noqa: E402
from scs_fkb.retrieve_v2.search import _llm_rewrite_fn  # noqa: E402


def _version(root: Path, version: str, frozen: bool) -> None:
    path = root / "v2" / "index" / "versions" / version
    path.mkdir(parents=True)
    manifest = {"index_version": version, "frozen": frozen}
    (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_prune_keeps_frozen_versions(tmp_path: Path):
    _version(tmp_path, "aaa", True)
    _version(tmp_path, "bbb", False)
    _version(tmp_path, "ccc", False)
    index = tmp_path / "v2" / "index"
    (index / "current.json").write_text(
        json.dumps({"index_version": "ccc", "table": "versions/ccc/lancedb"}), encoding="utf-8"
    )
    removed = prune_versions(tmp_path, keep=1)
    assert (index / "versions" / "aaa").is_dir()
    assert "aaa" not in removed


def test_llm_rewrite_disabled_without_env(monkeypatch):
    monkeypatch.delenv("SCS_FKB_REWRITE", raising=False)
    assert _llm_rewrite_fn(Path("/tmp")) is None
    monkeypatch.setenv("SCS_FKB_REWRITE", "off")
    assert _llm_rewrite_fn(Path("/tmp")) is None
