import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scs_fkb.answer_v3.llm_cited import answer_with_citations, render  # noqa: E402
from scs_fkb.answer_v3.validate import validate_answer  # noqa: E402

CHUNKS = {"c1": "南海休渔为5月1日12时至8月16日12时。", "c2": "渔船应当安装安全救助终端。"}


def test_valid_answer_passes():
    payload = {
        "sentences": [
            {
                "text": "南海休渔为5月1日12时至8月16日12时",
                "citations": ["c1"],
                "quote": "5月1日12时至8月16日12时",
            }
        ],
        "gaps": [],
    }
    ok, errors = validate_answer(payload, CHUNKS)
    assert ok and errors == []


def test_missing_citation_fails():
    ok, errors = validate_answer({"sentences": [{"text": "休渔时间", "citations": []}]}, CHUNKS)
    assert not ok and any("no citation" in item for item in errors)


def test_quote_outside_text_fails():
    payload = {"sentences": [{"text": "休渔时间", "citations": ["c1"], "quote": "不在原文的引文"}]}
    ok, errors = validate_answer(payload, CHUNKS)
    assert not ok and any("quote not found" in item for item in errors)


def test_ungrounded_number_fails():
    payload = {"sentences": [{"text": "休渔到9月30日", "citations": ["c1"], "quote": "5月1日"}]}
    ok, errors = validate_answer(payload, CHUNKS)
    assert not ok and any("numbers not grounded" in item for item in errors)


class FakeClient:
    def __init__(self, payload, first_reply=None):
        self.payload = payload
        self.first_reply = first_reply
        self.calls = 0

    def chat(self, messages, max_tokens=0, stage=""):
        import json

        self.calls += 1
        if self.calls == 1 and self.first_reply is not None:
            return self.first_reply
        return json.dumps(self.payload, ensure_ascii=False)


def test_answer_with_citations_uses_fake_client():
    item = SimpleNamespace(
        chunk=SimpleNamespace(
            chunk_id="c1",
            doc_id="POL-FJ-025",
            section="第二条",
            page=0,
            text="南海休渔为5月1日12时至8月16日12时。",
        )
    )
    pack = SimpleNamespace(items=[item])
    payload = {
        "sentences": [
            {
                "text": "南海休渔为5月1日12时至8月16日12时",
                "citations": ["c1"],
                "quote": "5月1日12时至8月16日12时",
            }
        ],
        "gaps": [],
    }
    result = answer_with_citations("休渔时间？", pack, FakeClient(payload))
    assert result["ok"]
    text = render(payload, {"c1": "POL-FJ-025 §第二条"})
    assert "[POL-FJ-025 §第二条]" in text


def test_invalid_json_is_retried_once():
    item = SimpleNamespace(
        chunk=SimpleNamespace(
            chunk_id="c1",
            doc_id="POL-FJ-025",
            section="第二条",
            page=0,
            text="南海休渔为5月1日12时至8月16日12时。",
        )
    )
    pack = SimpleNamespace(items=[item])
    payload = {
        "sentences": [
            {
                "text": "南海休渔为5月1日12时至8月16日12时",
                "citations": ["c1"],
                "quote": "5月1日12时至8月16日12时",
            }
        ],
        "gaps": [],
    }
    client = FakeClient(payload, first_reply='{"sentences": [{"text": "未转义"引号"}]}')
    result = answer_with_citations("休渔时间？", pack, client)
    assert result["ok"]
    assert client.calls == 2
