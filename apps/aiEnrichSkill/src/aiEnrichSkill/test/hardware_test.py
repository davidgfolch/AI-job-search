import sys
from unittest.mock import MagicMock, patch

import pytest

from .. import hardware
from ..hardware import (
    available_cpus, available_memory_gb, compute_batch_size, detect_batch_size,
    gpu_vram_gb, hardware_info, is_container,
)


def _read_map(mapping):
    return lambda path: mapping.get(path)


@pytest.mark.parametrize("raw,expected", [
    ("200000 100000", 2.0),
    ("max 100000", None),
    ("100000", None),
    ("abc 100000", None),
    ("0 100000", None),
    (None, None),
])
def test_cgroup_v2_cpu_limit(raw, expected):
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map({hardware.CGROUP_CPU_MAX: raw})):
        assert hardware._cgroup_v2_cpu_limit() == expected


@pytest.mark.parametrize("quota,period,expected", [
    ("150000", "100000", 1.5),
    ("-1", "100000", None),
    ("bad", "100000", None),
    (None, "100000", None),
])
def test_cgroup_v1_cpu_limit(quota, period, expected):
    files = {hardware.CGROUP_CPU_QUOTA: quota, hardware.CGROUP_CPU_PERIOD: period}
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map(files)):
        assert hardware._cgroup_v1_cpu_limit() == expected


def test_cgroup_cpu_limit_falls_back_to_v1():
    files = {hardware.CGROUP_CPU_MAX: "max 100000", hardware.CGROUP_CPU_QUOTA: "200000", hardware.CGROUP_CPU_PERIOD: "100000"}
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map(files)):
        assert hardware._cgroup_cpu_limit() == 2.0


def test_available_cpus_uses_cgroup_quota():
    with patch("aiEnrichSkill.hardware.os.cpu_count", return_value=24), \
         patch("aiEnrichSkill.hardware._affinity_cpus", return_value=None), \
         patch("aiEnrichSkill.hardware._cgroup_cpu_limit", return_value=2.0):
        assert available_cpus() == 2


def test_available_cpus_capped_by_affinity():
    with patch("aiEnrichSkill.hardware.os.cpu_count", return_value=24), \
         patch("aiEnrichSkill.hardware._affinity_cpus", return_value=8), \
         patch("aiEnrichSkill.hardware._cgroup_cpu_limit", return_value=None):
        assert available_cpus() == 8


def test_available_cpus_never_below_one():
    with patch("aiEnrichSkill.hardware.os.cpu_count", return_value=None), \
         patch("aiEnrichSkill.hardware._affinity_cpus", return_value=None), \
         patch("aiEnrichSkill.hardware._cgroup_cpu_limit", return_value=None):
        assert available_cpus() == 1


def test_affinity_cpus_reads_process_affinity():
    with patch.object(hardware.os, "sched_getaffinity", return_value={0, 1, 2}, create=True):
        assert hardware._affinity_cpus() == 3


def test_affinity_cpus_returns_none_when_unavailable():
    with patch.object(hardware.os, "sched_getaffinity", side_effect=OSError, create=True):
        assert hardware._affinity_cpus() is None


def test_affinity_cpus_returns_none_when_os_has_no_api():
    with patch.object(hardware.os, "sched_getaffinity", None, create=True):
        assert hardware._affinity_cpus() is None


def test_cgroup_memory_bytes_v2_limit():
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map({hardware.CGROUP_MEMORY_MAX: "8589934592"})):
        assert hardware._cgroup_memory_bytes() == 8589934592


def test_cgroup_memory_bytes_v2_unlimited_falls_back_to_v1():
    files = {hardware.CGROUP_MEMORY_MAX: "max", hardware.CGROUP_MEMORY_LIMIT: "4294967296"}
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map(files)):
        assert hardware._cgroup_memory_bytes() == 4294967296


def test_cgroup_memory_bytes_ignores_v1_unlimited_sentinel():
    files = {hardware.CGROUP_MEMORY_LIMIT: str(1 << 62)}
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map(files)):
        assert hardware._cgroup_memory_bytes() is None


def test_cgroup_memory_bytes_invalid_value():
    files = {hardware.CGROUP_MEMORY_MAX: "bad", hardware.CGROUP_MEMORY_LIMIT: "nope"}
    with patch("aiEnrichSkill.hardware._read_text", side_effect=_read_map(files)):
        assert hardware._cgroup_memory_bytes() is None


def test_host_memory_bytes_reads_meminfo():
    raw = "MemTotal:       16384000 kB\nMemFree:        1000 kB"
    with patch("aiEnrichSkill.hardware._read_text", return_value=raw):
        assert hardware._host_memory_bytes() == 16384000 * 1024


@pytest.mark.parametrize("raw", [None, "MemFree: 10 kB", "MemTotal: bad kB"])
def test_host_memory_bytes_missing_or_invalid(raw):
    with patch("aiEnrichSkill.hardware._read_text", return_value=raw):
        assert hardware._host_memory_bytes() is None


def test_available_memory_gb_takes_smallest_limit():
    with patch("aiEnrichSkill.hardware._cgroup_memory_bytes", return_value=8_000_000_000), \
         patch("aiEnrichSkill.hardware._host_memory_bytes", return_value=32_000_000_000):
        assert available_memory_gb() == 8.0


def test_available_memory_gb_none_when_unknown():
    with patch("aiEnrichSkill.hardware._cgroup_memory_bytes", return_value=None), \
         patch("aiEnrichSkill.hardware._host_memory_bytes", return_value=None):
        assert available_memory_gb() is None


def test_gpu_vram_gb_reads_cuda_device():
    torch_mock = MagicMock()
    torch_mock.cuda.is_available.return_value = True
    torch_mock.cuda.get_device_properties.return_value.total_memory = 24e9
    with patch.dict(sys.modules, {"torch": torch_mock}):
        assert gpu_vram_gb() == 24.0


def test_gpu_vram_gb_none_without_cuda():
    torch_mock = MagicMock()
    torch_mock.cuda.is_available.return_value = False
    with patch.dict(sys.modules, {"torch": torch_mock}):
        assert gpu_vram_gb() is None


def test_gpu_vram_gb_none_without_torch():
    with patch.dict(sys.modules, {"torch": None}):
        assert gpu_vram_gb() is None


@pytest.mark.parametrize("cpus,memory_gb,vram_gb,expected", [
    (24, 32.0, None, 4),
    (12, 32.0, None, 2),
    (4, 32.0, None, 1),
    (24, 6.0, None, 1),
    (24, 12.0, None, 2),
    (24, None, None, 4),
    (4, 8.0, 24.0, 8),
    (4, 8.0, 48.0, 16),
    (4, 8.0, 2.0, 1),
    (4, None, 0.0, 1),
])
def test_compute_batch_size(cpus, memory_gb, vram_gb, expected):
    assert compute_batch_size(cpus, memory_gb, vram_gb) == expected


def test_is_container_reads_marker_file():
    with patch("aiEnrichSkill.hardware.os.path.exists", side_effect=lambda path: path == hardware.DOCKERENV):
        assert is_container() is True


def test_is_container_false_on_host():
    with patch("aiEnrichSkill.hardware.os.path.exists", return_value=False):
        assert is_container() is False


def test_hardware_info_reports_host_resources():
    with patch("aiEnrichSkill.hardware.available_cpus", return_value=24), \
         patch("aiEnrichSkill.hardware.available_memory_gb", return_value=31.456), \
         patch("aiEnrichSkill.hardware.gpu_vram_gb", return_value=None), \
         patch("aiEnrichSkill.hardware.is_container", return_value=True):
        assert hardware_info() == {
            "runtime": "docker",
            "cpus": 24,
            "memory_gb": 31.5,
            "vram_gb": None,
            "suggested_batch_size": 4,
        }


def test_detect_batch_size_returns_suggestion():
    with patch("aiEnrichSkill.hardware.hardware_info", return_value={"suggested_batch_size": 3}):
        assert detect_batch_size() == 3
