import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.audit_pool import coverage, verdict  # noqa: E402
from scs_fkb.audit.schema import AuditRecord, Finding  # noqa: E402


def _record(answer: str) -> AuditRecord:
    return AuditRecord(
        id="P6-1", source="pool", question="伏季休渔时间怎么规定", visible_answer=answer
    )


def _finding(severity: str) -> Finding:
    return Finding(id="P6-1", detector="D9", severity=severity, sentence="x")


def test_coverage_counts_question_terms():
    assert coverage("伏季休渔时间", "伏季休渔时间为5月1日") > 0.5
    assert coverage("伏季休渔时间", "完全不同") == 0.0


def test_s1_finding_is_a_defect():
    row = verdict(_record("伏季休渔时间为5月1日"), [_finding("S1")], 1.0)
    assert row["verdict"] == "defect"


def test_high_coverage_without_findings_is_accept():
    row = verdict(_record("伏季休渔时间为5月1日"), [], 0.8)
    assert row["verdict"] == "accept"


def test_mid_coverage_is_partial_and_low_is_gap():
    assert verdict(_record("x"), [], 0.2)["verdict"] == "partial"
    assert verdict(_record("x"), [], 0.05)["verdict"] == "gap"


def test_abstained_record_is_gap():
    record = _record("")
    record.abstained = True
    assert verdict(record, [], 1.0)["verdict"] == "gap"
