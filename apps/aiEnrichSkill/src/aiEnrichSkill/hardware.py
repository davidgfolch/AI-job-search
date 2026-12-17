"""Hardware-aware defaults for the HuggingFace batch size.

A fixed batch of 10 saturates a CPU-only host: every sequence is padded to the
longest one and all of them share the same threads, so the whole batch runs for
as long as its slowest item. The batch is sized from the resources this process
can actually use, including Docker/cgroup CPU and memory limits. An explicit
`AI_ENRICHSKILL_BATCH_SIZE` env var still wins.
"""
import os
from pathlib import Path

DOCKERENV = "/.dockerenv"
CONTAINERENV = "/run/.containerenv"
CGROUP_CPU_MAX = "/sys/fs/cgroup/cpu.max"
CGROUP_CPU_QUOTA = "/sys/fs/cgroup/cpu/cpu.cfs_quota_us"
CGROUP_CPU_PERIOD = "/sys/fs/cgroup/cpu/cpu.cfs_period_us"
CGROUP_MEMORY_MAX = "/sys/fs/cgroup/memory.max"
CGROUP_MEMORY_LIMIT = "/sys/fs/cgroup/memory/memory.limit_in_bytes"
PROC_MEMINFO = "/proc/meminfo"

CPU_CORES_PER_BATCH_ITEM = 6
CPU_MAX_BATCH = 4
GPU_VRAM_GB_PER_BATCH_ITEM = 3
GPU_MAX_BATCH = 16
MEMORY_TIERS = ((8.0, 1), (16.0, 2))


def _read_text(path: str) -> str | None:
    try:
        return Path(path).read_text(encoding="utf-8").strip()
    except OSError:
        return None


def is_container() -> bool:
    """Docker and Podman marker files exist only for a containerised process."""
    return any(os.path.exists(path) for path in (DOCKERENV, CONTAINERENV))


def _cgroup_v2_cpu_limit() -> float | None:
    raw = _read_text(CGROUP_CPU_MAX)
    if not raw:
        return None
    parts = raw.split()
    if len(parts) != 2 or parts[0] == "max":
        return None
    try:
        quota, period = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    return quota / period if quota > 0 and period > 0 else None


def _cgroup_v1_cpu_limit() -> float | None:
    quota_raw = _read_text(CGROUP_CPU_QUOTA)
    period_raw = _read_text(CGROUP_CPU_PERIOD) or "100000"
    try:
        quota, period = int(quota_raw or ""), int(period_raw)
    except ValueError:
        return None
    return quota / period if quota > 0 and period > 0 else None


def _cgroup_cpu_limit() -> float | None:
    limit = _cgroup_v2_cpu_limit()
    return limit if limit is not None else _cgroup_v1_cpu_limit()


def _affinity_cpus() -> int | None:
    get_affinity = getattr(os, "sched_getaffinity", None)
    if get_affinity is None:
        return None
    try:
        return len(get_affinity(0)) or None
    except OSError:
        return None


def available_cpus() -> int:
    """Host, affinity and cgroup quota reduced to the CPUs this process may use."""
    cpus = os.cpu_count() or 1
    affinity = _affinity_cpus()
    if affinity:
        cpus = min(cpus, affinity)
    quota = _cgroup_cpu_limit()
    if quota is not None:
        cpus = min(cpus, max(1, int(quota)))
    return max(1, cpus)


def _cgroup_memory_bytes() -> int | None:
    raw = _read_text(CGROUP_MEMORY_MAX)
    if raw and raw != "max":
        try:
            return int(raw)
        except ValueError:
            pass
    raw = _read_text(CGROUP_MEMORY_LIMIT)
    if not raw:
        return None
    try:
        value = int(raw)
    except ValueError:
        return None
    # cgroup v1 uses a huge sentinel value when memory is unlimited.
    return value if value < 1 << 60 else None


def _host_memory_bytes() -> int | None:
    raw = _read_text(PROC_MEMINFO)
    if not raw:
        return None
    for line in raw.splitlines():
        if line.startswith("MemTotal:"):
            parts = line.split()
            if len(parts) >= 2:
                try:
                    return int(parts[1]) * 1024
                except ValueError:
                    return None
    return None


def available_memory_gb() -> float | None:
    limits = [value for value in (_cgroup_memory_bytes(), _host_memory_bytes()) if value]
    return min(limits) / 1e9 if limits else None


def gpu_vram_gb() -> float | None:
    try:
        import torch
    except Exception:
        return None
    try:
        if not torch.cuda.is_available():
            return None
        return torch.cuda.get_device_properties(0).total_memory / 1e9
    except Exception:
        return None


def compute_batch_size(cpus: int, memory_gb: float | None = None, vram_gb: float | None = None) -> int:
    if vram_gb is not None and vram_gb > 0:
        return max(1, min(GPU_MAX_BATCH, int(vram_gb // GPU_VRAM_GB_PER_BATCH_ITEM)))
    core_based = max(1, min(CPU_MAX_BATCH, cpus // CPU_CORES_PER_BATCH_ITEM))
    if memory_gb is None:
        return core_based
    for limit_gb, cap in MEMORY_TIERS:
        if memory_gb < limit_gb:
            return min(core_based, cap)
    return core_based


def hardware_info() -> dict:
    cpus = available_cpus()
    memory_gb = available_memory_gb()
    vram_gb = gpu_vram_gb()
    return {
        "runtime": "docker" if is_container() else "host",
        "cpus": cpus,
        "memory_gb": round(memory_gb, 1) if memory_gb is not None else None,
        "vram_gb": round(vram_gb, 1) if vram_gb is not None else None,
        "suggested_batch_size": compute_batch_size(cpus, memory_gb, vram_gb),
    }


def detect_batch_size() -> int:
    return hardware_info()["suggested_batch_size"]
