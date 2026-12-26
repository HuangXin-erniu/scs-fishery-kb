"""Unit tests for the faithful RAGAS helpers (no network, no model)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from eval_ragas_v2 import _cache_key, _cosine, _precision  # noqa: E402


def test_precision_rank_weighted() -> None:
    assert _precision([]) == 0.0
    assert _precision([False, False]) == 0.0
    assert _precision([True]) == 1.0
    assert _precision([True, False]) == 1.0
    assert _precision([False, True]) == 0.5
    assert round(_precision([True, False, True]), 4) == 0.8333


def test_cosine_is_bounded_and_orders_similarity() -> None:
    same = _cosine([1.0, 0.0], [1.0, 0.0])
    orthogonal = _cosine([1.0, 0.0], [0.0, 1.0])
    assert 0.999 <= same <= 1.0
    assert -0.001 <= orthogonal <= 0.001


def test_cache_key_separates_versions_and_variants() -> None:
    a = _cache_key("claims", "text", "m", "v1")
    b = _cache_key("claims", "text", "m", "v2")
    c = _cache_key("support", "text", "m", "v1")
    assert a != b
    assert a != c


def test_ask_ignores_malformed_cached_response() -> None:
    from types import SimpleNamespace

    from eval_ragas_v2 import _cache_key, _questions

    payload = "答案：\n今年休渔还是5月1号中午12点到8月16号中午12点吧？北部湾算不算？"
    key = _cache_key("questions", payload, "m", "v1")
    calls: list[object] = []

    class FakeClient:
        config = SimpleNamespace(model="m")

        def chat(self, messages, max_tokens=0):
            calls.append(messages)
            return (
                '{"questions": ["休渔时间是什么时候？", "休渔海域包括北部湾吗？", '
                '"今年休渔规则如何？"]}'
            )

    class FakeCache:
        def __init__(self) -> None:
            self.store = {
                key: {
                    "POL-CLOS-015": {
                        "§一、休渔海域": "渤海、黄海、东海及北纬12度以北的南海（含北部湾）海域。"
                    }
                }
            }
            self.puts = []

        def get(self, k):
            return self.store.get(k)

        def put(self, k, v) -> None:
            self.store[k] = v
            self.puts.append((k, v))

    cache = FakeCache()
    out = _questions(FakeClient(), cache, payload.split("\n", 1)[1], "v1")
    assert len(calls) == 1
    assert len(out) == 3
    assert cache.puts and isinstance(cache.store[key], dict)


def test_ask_returns_valid_cached_response_without_call() -> None:
    from types import SimpleNamespace

    from eval_ragas_v2 import _cache_key, _questions

    answer = "休渔时间：5月1日12时至8月16日12时。"
    payload = f"答案：\n{answer[:1600]}"
    key = _cache_key("questions", payload, "m", "v1")

    class FakeClient:
        config = SimpleNamespace(model="m")

        def chat(self, messages, max_tokens=0):  # pragma: no cover - must not run
            raise AssertionError("valid cache should not call the client")

    class FakeCache:
        def __init__(self) -> None:
            self.store = {
                key: {"questions": ["休渔时间是什么？", "休渔到什么时候？", "休渔海域是哪里？"]}
            }

        def get(self, k):
            return self.store.get(k)

        def put(self, k, v) -> None:  # pragma: no cover - must not run
            raise AssertionError("valid cache should not be written")

    out = _questions(FakeClient(), FakeCache(), answer, "v1")
    assert out == ["休渔时间是什么？", "休渔到什么时候？", "休渔海域是哪里？"]


def test_ask_raises_on_malformed_fresh_response() -> None:
    import pytest
    from eval_ragas_v2 import _ask

    from scs_fkb.llm import LLMError

    class FakeClient:
        config = type("C", (), {"model": "m"})()

        def chat(self, messages, max_tokens=0):
            return '{"answers": ["不相关的键"]}'

    class FakeCache:
        def __init__(self) -> None:
            self.store = {}

        def get(self, k):
            return None

        def put(self, k, v) -> None:  # pragma: no cover - invalid value must not be cached
            raise AssertionError("malformed response must not be cached")

    with pytest.raises(LLMError):
        _ask(FakeClient(), FakeCache(), "questions", "sys", "payload", "v1")
