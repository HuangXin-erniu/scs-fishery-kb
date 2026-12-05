import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs_fkb.service_v2.answer import AnswerService  # noqa: E402


def _service() -> AnswerService:
    retriever = SimpleNamespace(chunks=[], search_queries=lambda *a, **k: [])
    return AnswerService(retriever=retriever, playbooks=[], facts=[])


def test_cited_arm_is_off_by_default(monkeypatch):
    monkeypatch.delenv("SCS_FKB_ANSWER_ARM", raising=False)
    assert _service()._cited_answer("休渔时间？", None) is None


def test_cited_arm_falls_back_without_hits(monkeypatch):
    monkeypatch.setenv("SCS_FKB_ANSWER_ARM", "auto")
    service = _service()
    monkeypatch.setattr(service, "_standard_hits", lambda *a, **k: [])
    assert service._cited_answer("休渔时间？", None) is None


def test_cited_answer_delegates_to_private_arm(monkeypatch):
    service = _service()
    calls = []

    def fake(self, question, filters=None):
        calls.append((question, filters))
        return "sentinel"

    monkeypatch.setattr(AnswerService, "_cited_answer", fake)
    assert service.cited_answer("休渔时间？") == "sentinel"
    assert calls == [("休渔时间？", None)]
