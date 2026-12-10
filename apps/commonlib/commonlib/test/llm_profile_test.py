import sys
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from commonlib import llm_profile
from commonlib.llm_profile import (
    CPU, GPU, PROFILE_ENV, detect_device, embedding_model, get_profile, hf_model, summary, text_model,
)


@pytest.fixture(autouse=True)
def no_accelerator_binaries():
    with patch.object(llm_profile.shutil, "which", return_value=None):
        yield


def _torch(cuda: bool, mps: bool = False):
    backends = SimpleNamespace(mps=SimpleNamespace(is_available=lambda: mps))
    return SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: cuda), backends=backends)


def test_detects_gpu_from_torch():
    with patch.dict(sys.modules, {"torch": _torch(cuda=True)}):
        assert detect_device() == GPU


def test_detects_gpu_from_mps():
    with patch.dict(sys.modules, {"torch": _torch(cuda=False, mps=True)}):
        assert detect_device() == GPU


def test_falls_back_to_cpu_without_accelerator():
    with patch.dict(sys.modules, {"torch": None}):
        assert detect_device() == CPU


def test_detects_gpu_from_nvidia_smi_when_torch_is_absent():
    with patch.dict(sys.modules, {"torch": None}), patch.object(llm_profile.shutil, "which", return_value="/usr/bin/nvidia-smi"):
        assert detect_device() == GPU


def test_broken_torch_does_not_break_detection():
    def explode():
        raise RuntimeError("cuda init failed")

    broken = SimpleNamespace(cuda=SimpleNamespace(is_available=explode), backends=None)
    with patch.dict(sys.modules, {"torch": broken}):
        assert detect_device() == CPU


@pytest.mark.parametrize("configured, expected", [
    pytest.param("cpu", CPU, id="explicit_cpu"),
    pytest.param("GPU", GPU, id="explicit_gpu_upper"),
    pytest.param(" gpu ", GPU, id="padded"),
])
def test_explicit_profile_wins(configured, expected):
    with patch.object(llm_profile, "getEnv", return_value=configured):
        assert get_profile() == expected


@pytest.mark.parametrize("configured", [None, "", "auto", "tpu"])
def test_auto_and_unknown_profiles_detect_the_device(configured):
    with patch.object(llm_profile, "getEnv", return_value=configured), \
         patch.dict(sys.modules, {"torch": _torch(cuda=True)}):
        assert get_profile() == GPU


def test_profile_reads_the_shared_env_key():
    with patch.object(llm_profile, "getEnv", return_value=CPU) as get_env:
        get_profile()
    get_env.assert_called_once_with(PROFILE_ENV, llm_profile.AUTO)


def test_model_defaults_differ_per_profile():
    assert text_model(CPU).endswith("3b") and text_model(GPU).endswith("7b")
    assert hf_model(CPU) != hf_model(GPU)
    assert embedding_model(CPU) != embedding_model(GPU)


def test_model_lookup_uses_the_resolved_profile():
    with patch.object(llm_profile, "get_profile", return_value=GPU):
        assert text_model() == llm_profile.OLLAMA_TEXT_MODELS[GPU]


def test_summary_reports_every_resolved_model():
    with patch.object(llm_profile, "get_profile", return_value=CPU):
        assert summary() == {
            "profile": CPU, "device": CPU,
            "text": llm_profile.OLLAMA_TEXT_MODELS[CPU],
            "hf": llm_profile.HF_TEXT_MODELS[CPU],
            "embedding": llm_profile.EMBEDDING_MODELS[CPU],
        }
