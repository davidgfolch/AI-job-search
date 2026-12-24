from commonlib.cloud.cloud_llm import chat, get_module_model, is_cloud
from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import getEnv
from commonlib.llm_profile import text_model
from commonlib.observability import get_logger
from commonlib.ollama.ollama_client import query_ollama, resolve_ollama_url
from commonlib.ollama.ollama_config import OLLAMA_HOST_BASE_URL
from commonlib.skill.skill_category_review import build_category_review_messages, parse_category_review

logger = get_logger("backend.services.skill_category_review_service")


def _backend() -> str:
    return getEnvFile("AI_ENRICHSKILL_BACKEND", "ollama")


def _timeout() -> int:
    return int(getEnv("AI_ENRICHSKILL_TIMEOUT", "90"))


def generate_category_review(name: str, current: str, description: str, context: str, vocabulary: str) -> str:
    """Run one category review with the aiEnrichSkill model settings and return normalized labels."""
    messages = build_category_review_messages(name, current, description, context, vocabulary)
    backend = _backend()
    if is_cloud(backend):
        raw = chat(backend, messages=messages, timeout=_timeout(), model=get_module_model("AI_ENRICHSKILL", backend))
    else:
        prompt = f"{messages[0]['content']}\n\n{messages[1]['content']}"
        configured = getEnvFile("AI_ENRICHSKILL_OLLAMA_BASE_URL", OLLAMA_HOST_BASE_URL)
        raw = query_ollama(
            prompt=prompt,
            model=getEnvFile("AI_ENRICHSKILL_OLLAMA_MODEL", "") or text_model(),
            primary_url=resolve_ollama_url(configured, log=logger),
            timeout=_timeout(),
            json_mode=False,
            log=logger,
        )
    if raw is None:
        logger.error("skill.category_review.failed", skill=name)
        return ""
    return parse_category_review(raw)
