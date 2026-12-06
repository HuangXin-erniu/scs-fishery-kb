"""Tests for the shared-host resource guards."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scs_fkb import resources  # noqa: E402


def test_thread_budget_reads_env(monkeypatch):
    monkeypatch.setenv("SCS_FKB_THREADS", "3")
    assert resources.default_threads() == 3
    monkeypatch.setenv("SCS_FKB_THREADS", "999")
    assert resources.default_threads() == resources.MAX_THREADS


def test_thread_budget_handles_garbage(monkeypatch):
    monkeypatch.setenv("SCS_FKB_THREADS", "many")
    assert 1 <= resources.default_threads() <= resources.MAX_THREADS


def test_thread_env_does_not_override_operator_value(monkeypatch):
    monkeypatch.setenv("SCS_FKB_THREADS", "8")
    monkeypatch.setenv("OMP_NUM_THREADS", "2")
    monkeypatch.delenv("ORT_NUM_THREADS", raising=False)
    resources.apply_thread_env()
    assert os.environ["OMP_NUM_THREADS"] == "2"
    assert os.environ["ORT_NUM_THREADS"] == "8"


def test_preflight_blocks_overloaded_host(monkeypatch):
    monkeypatch.setattr(resources, "load_average", lambda: 999.0)
    monkeypatch.setattr(resources, "available_memory_gb", lambda: 64.0)
    try:
        resources.preflight("unit", max_load=48)
    except RuntimeError as exc:
        assert "load" in str(exc)
    else:
        raise AssertionError("preflight should refuse an overloaded host")
    forced = resources.preflight("unit", force=True, max_load=48)
    assert forced["forced"] is True
    assert forced["problems"]


def test_preflight_blocks_low_memory(monkeypatch):
    monkeypatch.setattr(resources, "load_average", lambda: 0.5)
    monkeypatch.setattr(resources, "available_memory_gb", lambda: 0.2)
    report = resources.preflight("unit", force=True, min_available_gb=4.0)
    assert report["forced"] is True
    assert any("memory" in item for item in report["problems"])


def test_force_env_overrides_the_guardrail(monkeypatch):
    monkeypatch.setattr(resources, "load_average", lambda: 999.0)
    monkeypatch.setattr(resources, "available_memory_gb", lambda: 64.0)
    monkeypatch.setenv("SCS_FKB_FORCE", "1")
    report = resources.preflight("unit", max_load=48)
    assert report["forced"] is True


def test_single_instance_is_exclusive(tmp_path):
    first = resources.guard_instance("utest", directory=tmp_path)
    assert first.exists()
    try:
        resources.guard_instance("utest", directory=tmp_path)
    except RuntimeError as exc:
        assert "holds" in str(exc)
    else:
        raise AssertionError("a second instance should be refused")


def test_device_is_cpu_by_default(monkeypatch):
    monkeypatch.delenv("SCS_FKB_DEVICE", raising=False)
    assert resources.force_cpu() is True
    monkeypatch.setenv("SCS_FKB_DEVICE", "gpu")
    assert resources.force_cpu() is False


def test_peak_rss_is_reported():
    assert resources.peak_rss_mb() > 0
