import time

from commonlib.ai.ai_helpers import NO_DESCRIPTION_REASON
from commonlib.cloud.cloud_llm import chat, ping
from commonlib.cloud.cloud_rate_limit import is_provider_blocked
from commonlib.observability import get_logger
from commonlib.services.metrics_collector import MetricsCollector
from commonlib.services.skill_enricher_service import BackendUnavailable, process_skill_enrichment

from ..config import get_backend, get_enrich_limit, get_learning_paths_enabled, get_provider_model, get_timeout, get_reprocess_categories
from ..domain.mappers import build_skill_prompt_messages
from ..domain.parsers import parse_skill_enrichment_result
from ..repositories.skill_repository import SkillRepository
from .link_validator import validate_learning_paths

logger = get_logger("aiEnrichSkill.cloud_enrichment")
collector = MetricsCollector()


def generate_skill_description_cloud(skill_name, context="", categories="") -> tuple[str, str, list]:
    provider = get_backend()
    generates = "description,category,learning_path" if get_learning_paths_enabled() else "description,category"
    logger.info("skill.started", skill=skill_name, provider=provider, has_context=bool(context), generates=generates)
    raw = chat(provider, messages=build_skill_prompt_messages(skill_name, context, categories), timeout=int(get_timeout()), model=get_provider_model())
    if raw is None:
        logger.error("skill.failed", skill=skill_name, provider=provider)
        return ("", "Other", [])
    description, category, *rest = parse_skill_enrichment_result(raw.strip().strip('"').strip("'"))
    learning_path = validate_learning_paths(skill_name, rest[0] if rest else [])
    logger.info("skill.completed", skill=skill_name, has_description=bool(description), links=len(learning_path), generates=generates)
    return description, category, learning_path


def _enrich_cloud(repository: SkillRepository, *, fetch_names_fn=None, should_stop_fn=None) -> int:
    provider = get_backend()
    if repository.has_pending_enrichment() and not ping(provider):
        logger.error("ai.unreachable", backend=provider)
        collector.record_backend_unreachable("aiEnrichSkill")
        return 0

    categories = None

    def timed_generate(name, context):
        nonlocal categories
        start = time.time()
        if categories is None:
            categories = ", ".join(repository.fetch_categories())
        try:
            result = generate_skill_description_cloud(name, context, categories)
        except BackendUnavailable:
            raise
        except Exception as e:
            collector.record_job("aiEnrichSkill", time.time() - start, False)
            collector.record_error("aiEnrichSkill", str(e))
            repository.fail_skill(name, str(e))
            return ("", "Other", [])
        duration = time.time() - start
        success = bool(result[0]) and "Error" not in result[0]
        collector.record_job("aiEnrichSkill", duration, success)
        logger.info("skill.result", duration=duration, skill=name, success=success)
        if not success:
            if is_provider_blocked(provider):
                # Keep the skill and the rest of the batch pending until the quota resets.
                logger.warning("skill.enrich_deferred", skill=name, provider=provider, reason="rate_limited")
                raise BackendUnavailable(name)
            repository.fail_skill(name, NO_DESCRIPTION_REASON)
        return result

    return process_skill_enrichment(
        repository, timed_generate, fetch_names_fn=fetch_names_fn,
        limit=get_enrich_limit(), check_empty_description_only=not get_reprocess_categories(),
        should_stop_fn=should_stop_fn,
    )
