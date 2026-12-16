from commonlib.environmentUtil import getEnv, getEnvBool


def get_dedup_enabled() -> bool:
    return getEnvBool("AI_ENRICHSKILL_DEDUP", True)


def get_dedup_batch() -> int:
    return int(getEnv("AI_ENRICHSKILL_DEDUP_BATCH", "50"))
