"""Process-level resource guards for heavy evaluation runs.

The authority host is shared with other tenants: several containers and GPU
workloads run on the same 48-core box. Two host hangs in December 2026 were
correlated with concurrent multi-process evaluations, and onnxruntime here
exposes only the CPU provider, so every evaluation process defaulted to a
full-core thread pool. Causality could not be proven from kernel logs, so each
heavy script bounds its own footprint instead:

* thread budget applied to the embedder and the cross-encoder;
* CPU-only device default so runs do not compete for the shared GPU;
* a non-blocking single-instance lock per stage;
* a load/memory preflight that refuses to start on a saturated host;
* peak-RSS reporting for the evidence package.
"""

from __future__ import annotations

import contextlib
import fcntl
import os
import resource
import sys
import time
from pathlib import Path

THREAD_ENV = (
    "OMP_NUM_THREADS",
    "ORT_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)
DEFAULT_THREADS = 8
MAX_THREADS = 64
MIN_AVAILABLE_GB = 4.0


def default_threads() -> int:
    """Thread budget for one evaluation process."""
    raw = os.environ.get("SCS_FKB_THREADS", "").strip()
    if raw:
        try:
            return max(1, min(MAX_THREADS, int(raw)))
        except ValueError:
            pass
    return max(1, min(DEFAULT_THREADS, os.cpu_count() or 1))


def apply_thread_env() -> int:
    """Export the thread budget without overriding an operator-set value."""
    threads = default_threads()
    for name in THREAD_ENV:
        os.environ.setdefault(name, str(threads))
    return threads


def force_cpu() -> bool:
    """Evaluations use the CPU unless the operator explicitly opts into the GPU."""
    return os.environ.get("SCS_FKB_DEVICE", "cpu").strip().lower() != "gpu"


def load_average() -> float:
    try:
        return float(os.getloadavg()[0])
    except OSError:  # pragma: no cover - not expected on POSIX CI
        return 0.0


def available_memory_gb() -> float | None:
    try:
        info = Path("/proc/meminfo").read_text(encoding="utf-8")
    except OSError:
        return None
    for line in info.splitlines():
        if line.startswith("MemAvailable:"):
            try:
                return int(line.split()[1]) / (1024**2)
            except (IndexError, ValueError):
                return None
    return None


def peak_rss_mb() -> float:
    kb_or_bytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":  # ru_maxrss is bytes on macOS
        return round(kb_or_bytes / (1024**2), 1)
    return round(kb_or_bytes / 1024, 1)


def preflight(
    stage: str,
    *,
    force: bool = False,
    max_load: float | None = None,
    min_available_gb: float = MIN_AVAILABLE_GB,
) -> dict[str, object]:
    """Refuse to start a heavy stage on a saturated host.

    Returns a small report for the evidence package; raises ``RuntimeError``
    when the host is too loaded or nearly out of memory, unless forced.
    """
    threads = apply_thread_env()
    load = load_average()
    available = available_memory_gb()
    if not force:
        force = os.environ.get("SCS_FKB_FORCE", "").strip().lower() in {"1", "true", "yes", "on"}
    if max_load is None:
        raw = os.environ.get("SCS_FKB_MAX_LOAD", "").strip()
        max_load = float(raw) if raw else float(os.cpu_count() or 4)
    problems: list[str] = []
    if load > max_load:
        problems.append(f"1-min load {load:.1f} > {max_load:.1f}")
    if available is not None and available < min_available_gb:
        problems.append(f"available memory {available:.1f} GB < {min_available_gb:.1f} GB")
    if problems and not force:
        raise RuntimeError(
            f"resource preflight failed for {stage}: "
            + "; ".join(problems)
            + " (rerun with --force or SCS_FKB_FORCE=1)"
        )
    return {
        "stage": stage,
        "threads": threads,
        "load1": round(load, 2),
        "max_load": round(float(max_load), 1),
        "available_gb": None if available is None else round(available, 1),
        "forced": bool(problems),
        "problems": problems,
    }


def guard_instance(name: str, *, directory: str | os.PathLike[str] = "/tmp") -> Path:
    """Take a non-blocking exclusive lock for the life of the process.

    The descriptor is intentionally kept open until process exit; the kernel
    releases the lock when the process dies, so no cleanup path is required.
    """
    path = Path(directory) / f"scs-fkb-{name}.lock"
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        os.close(fd)
        raise RuntimeError(
            f"another {name} run holds {path}; refusing to start a second instance"
        ) from exc
    with contextlib.suppress(OSError):
        os.ftruncate(fd, 0)
        os.write(fd, f"{os.getpid()} {time.time():.0f}\n".encode())
    return path


def start(stage: str, *, force: bool = False, directory: str = "/tmp") -> dict[str, object]:
    """Preflight plus single-instance lock, called at the top of a heavy script."""
    report = preflight(stage, force=force)
    guard_instance(stage, directory=directory)
    return report


__all__ = [
    "MAX_THREADS",
    "THREAD_ENV",
    "apply_thread_env",
    "available_memory_gb",
    "default_threads",
    "force_cpu",
    "guard_instance",
    "load_average",
    "peak_rss_mb",
    "preflight",
    "start",
]
