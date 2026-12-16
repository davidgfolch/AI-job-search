from commonlib.envFileUtil import getEnvFile
from commonlib.environmentUtil import getEnv, getEnvBool
from commonlib.skill_names import parse_search_keywords


def get_auto_learn_enabled() -> bool:
    return getEnvBool("AI_ENRICHSKILL_AUTO_LEARN", True)


def get_auto_learn_interval() -> int:
    return int(getEnv("AI_ENRICHSKILL_AUTO_LEARN_INTERVAL", "600"))


def get_auto_learn_limit() -> int:
    return int(getEnv("AI_ENRICHSKILL_AUTO_LEARN_JOBS", "200"))


def get_dedup_enabled() -> bool:
    return getEnvBool("AI_ENRICHSKILL_DEDUP", True)


def get_dedup_batch() -> int:
    return int(getEnv("AI_ENRICHSKILL_DEDUP_BATCH", "50"))


def get_dedup_max_names() -> int:
    return int(getEnv("AI_ENRICHSKILL_DEDUP_MAX_NAMES", "500"))


def get_search_keywords() -> list[str]:
    """Business job search keywords; the skill learning pass follows them dynamically."""
    return parse_search_keywords(getEnvFile("SCRAPPER_JOBS_SEARCH", "") or "")
