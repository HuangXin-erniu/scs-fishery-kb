"""Regression tests for the cited-arm token budget and validation repair.

The C5 gate measures the optional LLM cited arm. With the reasoning judge model
(``iceman-contributor-free``) a 1600-token budget is spent on hidden reasoning
and the completion comes back empty, so every row fell back and C5 measured
0.1333. These tests pin the budget, the escalation and the one-shot repair.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs_fkb.answer_v3.llm_cited import DEFAULT_MAX_TOKENS, answer_with_citations  # noqa: E402
from scs_fkb.answer_v3.validate import normalize_quote, validate_answer  # noqa: E402
from scs_fkb.llm import EMPTY_RETRY_CAP, LLMClient, LLMConfig  # noqa: E402

GOOD = (
    '{"sentences":[{"text":"伏季休渔时间为5月1日至8月16日",'
    '"citations":["DOC-1-0001"],"quote":"伏季休渔时间为5月1日至8月16日"}],"gaps":[]}'
)
BAD_CITATION = (
    '{"sentences":[{"text":"伏季休渔时间为5月1日至8月16日",'
    '"citations":["DOC-9-9999"],"quote":"伏季休渔时间为5月1日至8月16日"}],"gaps":[]}'
)


class _FakeCompletions:
    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        content = self.replies.pop(0) if self.replies else ""
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


class _ScriptedClient:
    """Minimal stand-in for ``LLMClient`` that records stage and budget."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []

    def chat(self, messages, *, max_tokens=1200, stage="", temperature=0.0):
        self.calls.append({"messages": messages, "max_tokens": max_tokens, "stage": stage})
        return self.replies.pop(0) if self.replies else ""


def _pack():
    chunk = SimpleNamespace(
        chunk_id="DOC-1-0001",
        doc_id="DOC-1",
        section="第一条",
        page=1,
        text="伏季休渔时间为5月1日至8月16日。",
    )
    return SimpleNamespace(items=[SimpleNamespace(chunk=chunk, title="t", quote=chunk.text)])


def test_empty_completion_escalates_the_budget():
    client = LLMClient(LLMConfig(base_url="http://example.invalid", api_key="x", model="m"))
    completions = _FakeCompletions(["", "ok"])
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))

    assert client.chat([{"role": "user", "content": "hi"}], max_tokens=1600, stage="t") == "ok"
    assert [call["max_tokens"] for call in completions.calls] == [1600, 3200]
    assert all(call["max_tokens"] <= EMPTY_RETRY_CAP for call in completions.calls)


def test_cited_arm_asks_for_the_reasoning_safe_budget():
    client = _ScriptedClient([GOOD])
    result = answer_with_citations("休渔时间", _pack(), client)

    assert result["ok"] is True, result["errors"]
    assert DEFAULT_MAX_TOKENS == 4096
    assert client.calls[0]["max_tokens"] == DEFAULT_MAX_TOKENS
    assert client.calls[0]["stage"] == "cited"


def test_validation_failure_triggers_one_repair_round():
    client = _ScriptedClient([BAD_CITATION, GOOD])
    result = answer_with_citations("休渔时间", _pack(), client)

    assert result["ok"] is True, result["errors"]
    assert [call["stage"] for call in client.calls] == ["cited", "cited_repair"]


def test_quote_matches_after_punctuation_and_spacing_drift():
    chunks = {"DOC-1-0001": "伏季休渔时间为5月1日至8月16日。"}
    payload = {
        "sentences": [
            {
                "text": "休渔时间为5月1日至8月16日",
                "citations": ["DOC-1-0001"],
                "quote": "伏季休渔时间为 5 月 1 日，至 8 月 16 日",
            }
        ]
    }
    ok, errors = validate_answer(payload, chunks)

    assert ok, errors
    assert normalize_quote("5 月，1 日。") == "5月1日"


def test_unknown_citation_id_is_still_rejected():
    chunks = {"DOC-1-0001": "伏季休渔时间为5月1日至8月16日。"}
    payload = {
        "sentences": [
            {
                "text": "休渔时间为5月1日至8月16日",
                "citations": ["DOC-1"],
                "quote": "伏季休渔时间为5月1日至8月16日",
            }
        ]
    }
    ok, errors = validate_answer(payload, chunks)

    assert not ok
    assert any("unknown citations" in error for error in errors)


def _service():
    from scs_fkb.service_v2.answer import AnswerService

    retriever = SimpleNamespace(chunks=[], search_queries=lambda *a, **k: [])
    return AnswerService(retriever=retriever, playbooks=[], facts=[])


def test_detailed_arm_reports_disabled(monkeypatch):
    monkeypatch.delenv("SCS_FKB_ANSWER_ARM", raising=False)
    assert _service().cited_answer_detailed("休渔时间？") == (None, "disabled")


def test_detailed_arm_reports_no_hits(monkeypatch):
    monkeypatch.setenv("SCS_FKB_ANSWER_ARM", "auto")
    service = _service()
    monkeypatch.setattr(service, "_standard_hits", lambda *a, **k: [])
    assert service.cited_answer_detailed("休渔时间？") == (None, "no_hits")
