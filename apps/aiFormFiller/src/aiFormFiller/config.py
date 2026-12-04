from commonlib.cloud_llm import get_module_model as get_cloud_module_model
from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import getEnv


def get_provider() -> str:
    # Read the file so Settings switches apply without a container restart.
    return getEnvFile("AI_FORM_PROVIDER", "local")


def get_port() -> int:
    return int(getEnv("AI_FORM_PORT", "8080"))


def get_hf_model() -> str:
    return getEnv("AI_FORM_HF_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")


def get_openai_api_key() -> str | None:
    return getEnvFile("COMMONLIB_OPENAI_API_KEY")


def get_openai_model() -> str:
    return getEnv("AI_FORM_OPENAI_MODEL", "gpt-4o-mini")


def get_openrouter_api_key() -> str | None:
    return getEnvFile("COMMONLIB_OPENROUTER_API_KEY")


def get_openrouter_model() -> str:
    return getEnv("AI_FORM_OPENROUTER_MODEL", "openrouter/free")


def get_module_model(provider: str) -> str:
    if provider == "local":
        return get_hf_model()
    if provider == "openai":
        return getEnv("AI_FORM_OPENAI_MODEL", "gpt-4o-mini")
    if provider == "openrouter":
        return getEnv("AI_FORM_OPENROUTER_MODEL", "openrouter/free")
    return get_cloud_module_model("AI_FORM", provider)


def get_cv_path() -> str:
    return getEnv("AI_FORM_CV_PATH", "cv/cv.txt")


def get_looking_for_path() -> str:
    return getEnv("AI_FORM_LOOKING_FOR_PATH", "cv/looking-for.txt")


def get_timeout() -> float:
    return float(getEnv("AI_FORM_TIMEOUT", "30"))


def get_temperature() -> float:
    return float(getEnv("AI_FORM_TEMPERATURE", "0.1"))


def get_max_tokens() -> int:
    return int(getEnv("AI_FORM_MAX_TOKENS", "512"))
