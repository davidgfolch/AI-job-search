"""One knob for which local model a worker loads.

Each worker already reads its own `*_MODEL` env var, but the *default* was a
literal repeated in code, READMEs, install scripts and e2e fixtures, so a machine
with a GPU still downloaded and ran the 3B CPU model. `COMMONLIB_LLM_PROFILE`
resolves that default from the hardware instead:

    COMMONLIB_LLM_PROFILE=auto   detect the accelerator (default)
    COMMONLIB_LLM_PROFILE=cpu    small models that fit a laptop CPU
    COMMONLIB_LLM_PROFILE=gpu    the larger variant of the same family

An explicit `*_MODEL` env var always wins, which keeps the Settings page and a
per-machine override authoritative.

Choosing a cloud provider is *not* a profile: that is the existing backend knob
(`AI_ENRICH_LLM_BACKEND`, `AI_ENRICHSKILL_BACKEND`, ...), and its models come from
`commonlib.cloud.cloud_llm.PROVIDERS`. Keeping the two separate means a laptop and a
GPU box can share one `.env` and still pick the model that fits.
"""
import shutil

from commonlib.environmentUtil import getEnv

PROFILE_ENV = "COMMONLIB_LLM_PROFILE"
AUTO, CPU, GPU = "auto", "cpu", "gpu"
PROFILES = (AUTO, CPU, GPU)

# Same family, two sizes: switching profile changes the size, not the behaviour
# the prompts were written for.
OLLAMA_TEXT_MODELS = {CPU: "ollama/qwen2.5:3b", GPU: "ollama/qwen2.5:7b"}
HF_TEXT_MODELS = {CPU: "Qwen/Qwen2.5-1.5B-Instruct", GPU: "Qwen/Qwen2.5-7B-Instruct"}
EMBEDDING_MODELS = {CPU: "all-MiniLM-L6-v2", GPU: "all-mpnet-base-v2"}


def _torch_accelerator() -> str | None:
    """`gpu` when torch can see one; None when torch is absent or disagrees."""
    try:
        import torch
    except Exception:
        return None
    try:
        if torch.cuda.is_available():
            return GPU
        backend = getattr(torch, "backends", None)
        mps = getattr(backend, "mps", None)
        if mps is not None and mps.is_available():
            return GPU
    except Exception:
        return None
    return None


def detect_device() -> str:
    """Best-effort accelerator detection that never raises.

    torch is the authoritative answer when the worker has it installed. The
    `nvidia-smi` check covers the remaining case: a container that runs a
    transformers pipeline still has the binary on PATH even without torch
    imported yet, and a false `gpu` only means a model the machine must pull.
    """
    return _torch_accelerator() or (GPU if shutil.which("nvidia-smi") else CPU)


def get_profile() -> str:
    """The configured profile, with `auto` resolved to the detected device."""
    configured = (getEnv(PROFILE_ENV, AUTO) or AUTO).strip().lower()
    return configured if configured in (CPU, GPU) else detect_device()


def _model_for(models: dict, profile: str | None, kind: str) -> str:
    resolved = profile or get_profile()
    if resolved not in models:
        raise ValueError(f"{kind} model is not defined for profile {resolved!r}")
    return models[resolved]


def text_model(profile: str | None = None) -> str:
    """Ollama tag for the local text worker (Enrich, EnrichSkill)."""
    return _model_for(OLLAMA_TEXT_MODELS, profile, "ollama text")


def hf_model(profile: str | None = None) -> str:
    """Hugging Face repo id for the in-process transformers pipeline."""
    return _model_for(HF_TEXT_MODELS, profile, "hugging face text")


def embedding_model(profile: str | None = None) -> str:
    """Sentence-transformers id for CV matching."""
    return _model_for(EMBEDDING_MODELS, profile, "embedding")


def summary() -> dict:
    """What the worker resolved, for a startup log line."""
    profile = get_profile()
    return {"profile": profile, "device": detect_device(), "text": text_model(profile), "hf": hf_model(profile), "embedding": embedding_model(profile)}
