import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs_fkb.embed_st import needs_sentence_transformers, resolve_device  # noqa: E402
from scs_fkb.index_v2.store import contextual_text  # noqa: E402


def test_large_model_routes_to_sentence_transformers():
    assert needs_sentence_transformers("BAAI/bge-large-zh-v1.5")
    assert not needs_sentence_transformers("BAAI/bge-small-zh-v1.5")


def test_cuda_requests_use_sentence_transformers():
    assert needs_sentence_transformers("BAAI/bge-small-zh-v1.5", "cuda")
    assert not needs_sentence_transformers("BAAI/bge-small-zh-v1.5", "cpu")


def test_explicit_device_is_returned():
    assert resolve_device("cpu") == "cpu"
    assert resolve_device("cuda") == "cuda"


def test_contextual_text_prefixes_title_and_section():
    assert contextual_text("休渔通告", "第二条", "正文") == "《休渔通告》 §第二条\n正文"


def test_contextual_text_without_metadata_is_unchanged():
    assert contextual_text("", "", "正文") == "正文"
    assert contextual_text("标题", "", "正文") == "《标题》\n正文"
    assert contextual_text("", "第二条", "正文") == "§第二条\n正文"
