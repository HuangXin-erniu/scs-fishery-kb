from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_public_tree_check() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_public_tree.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PUBLIC TREE CHECK OK" in result.stdout
    assert "PUBLIC TREE CHECK OK (0 tracked files)" not in result.stdout


def test_tracked_files_fails_closed(monkeypatch) -> None:
    from scripts import check_public_tree as guard

    class _Failed:
        returncode = 128
        stdout = b""
        stderr = b"fatal: detected dubious ownership"

    monkeypatch.setattr(guard.subprocess, "run", lambda *args, **kwargs: _Failed())
    files, error = guard.tracked_files()
    assert files == []
    assert error is not None
    assert "dubious ownership" in error


def test_guard_exits_nonzero_when_git_fails(monkeypatch, capsys) -> None:
    from scripts import check_public_tree as guard

    class _Failed:
        returncode = 128
        stdout = b""
        stderr = b"fatal: not a git repository"

    monkeypatch.setattr(guard.subprocess, "run", lambda *args, **kwargs: _Failed())
    assert guard.main() == 1
    captured = capsys.readouterr()
    assert "cannot list tracked files" in captured.out
