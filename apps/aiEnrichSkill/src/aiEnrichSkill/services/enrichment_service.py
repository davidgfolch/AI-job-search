import threading
import time

from commonlib.ai.ai_helpers import NO_DESCRIPTION_REASON
from commonlib.observability import get_logger
from commonlib.ollama.ollama_activity import is_busy
from commonlib.ollama.ollama_parallel import get_ollama_max_parallel
from commonlib.skill.skill_learning_path import LearningPathLink
from commonlib.services.metrics_collector import MetricsCollector
from commonlib.services.skill_enricher_service import BackendUnavailable, process_skill_enrichment

from ..config import get_backend, get_ollama_model, get_ollama_base_url, get_timeout, get_enrich_limit, get_learning_paths_enabled, is_cloud_backend, get_reprocess_categories
from ..repositories.skill_repository import SkillRepository
from commonlib.ollama.ollama_client import ping_ollama, query_ollama
from ..domain.mappers import build_skill_prompt_messages
from ..domain.parsers import parse_skill_enrichment_result
from .cloud_enrichment import _enrich_cloud
from .hf_enrichment import _enrich_huggingface
from .link_validator import validate_learning_paths

logger = get_logger("aiEnrichSkill.enrichment")
collector = MetricsCollector()


def _ai_enrich_busy() -> bool:
    return is_busy(owner="aiEnrich")


def generate_skill_description_ollama(skill_name, context="", ollama_base_url=None, categories="") -> tuple[str, str, list[LearningPathLink]]:
    generates = "description,category,learning_path" if get_learning_paths_enabled() else "description,category"
    logger.info("skill.started", operation="enrich-skill", skill=skill_name, has_context=bool(context), generates=generates)
    messages = build_skill_prompt_messages(skill_name, context, categories)
    system = messages[0]["content"]
    user = messages[1]["content"]
    prompt = f"{system}\n\n{user}"

    raw = query_ollama(
        prompt=prompt,
        model=get_ollama_model(),
        primary_url=ollama_base_url or get_ollama_base_url(),
        timeout=int(get_timeout()),
        json_mode=False,
        log=logger,
    )
    if raw is None:
        logger.error("skill.failed", operation="enrich-skill", skill=skill_name)
        return ("", "Other", [])

    result = raw.strip().strip('"').strip("'")
    parsed = parse_skill_enrichment_result(result)
    description, category, *rest = parsed
    learning_path = validate_learning_paths(skill_name, rest[0] if rest else [])
    logger.info("skill.completed", operation="enrich-skill", skill=skill_name, has_description=bool(description), links=len(learning_path), generates=generates)
    return description, category, learning_path


def _backend_is_up(ollama_base_url=None) -> bool:
    """Liveness ping: the only signal that separates "the server is gone" from "it cannot do this skill"."""
    return ping_ollama(primary_url=ollama_base_url or get_ollama_base_url(), log=logger)


def _handle_failed_skill(repository: SkillRepository, name: str, reason: str, ollama_base_url=None) -> None:
    """Ollama up: the skill leaves the pending queue with its reason, or retrying it every cycle would
    keep the head of the queue occupied forever. Ollama down: nothing is marked, the batch stops
    (BackendUnavailable) and the worker retries the skill once the server answers again."""
    if not _backend_is_up(ollama_base_url):
        logger.error("ai.unreachable", backend="ollama", skill=name)
        raise BackendUnavailable(name)
    repository.fail_skill(name, reason)
    logger.error("skill.enrich_error", operation="enrich-skill", skill=name, reason=reason)


def _make_timed_generate(repository, ollama_base_url, phase, repo_lock):
    categories = {"value": None}

    def load_categories():
        if categories["value"] is None:
            with repo_lock:
                categories["value"] = ", ".join(repository.fetch_categories())
        return categories["value"]

    def timed_generate(name, context):
        if _ai_enrich_busy():
            logger.debug("skill.enrich_preempted", operation="enrich-skill", phase=phase, skill=name, reason="aiEnrich_active")
            raise BackendUnavailable(name)
        start = time.time()
        skill_categories = load_categories()
        try:
            result = generate_skill_description_ollama(name, context, ollama_base_url, skill_categories)
        except Exception as e:
            collector.record_job("aiEnrichSkill", time.time() - start, False)
            collector.record_error("aiEnrichSkill", str(e))
            with repo_lock:
                _handle_failed_skill(repository, name, str(e), ollama_base_url)
            return ("", "Other", [])
        duration = time.time() - start
        description = result[0] if isinstance(result, tuple) and len(result) >= 2 else (result if isinstance(result, str) else "")
        success = bool(description) and "Error" not in description
        collector.record_job("aiEnrichSkill", duration, success)
        logger.info("skill.result", operation="enrich-skill", phase=phase, duration=duration, skill=name, success=success)
        if not success:
            with repo_lock:
                _handle_failed_skill(repository, name, NO_DESCRIPTION_REASON, ollama_base_url)
        return result

    return timed_generate


def _enrich_ollama(repository: SkillRepository, ollama_base_url=None, fetch_names_fn=None, phase: str = "requested") -> int:
    """Enrich skills using Ollama.

    phase="requested": enrich_requested=1 (highest priority)
    phase="auto_pending": verified=1, ai_enriched=0, not enrich_requested (lowest priority)
    """
    if fetch_names_fn is None:
        fetch_names_fn = repository.fetch_requested_skill_names
    # For auto-pending phase, skip if requested work exists (was already handled)
    if phase == "auto_pending" and repository.has_requested_enrichment():
        logger.debug("skill.enrich_preempted", operation="enrich-skill", phase=phase, reason="priority_request")
        return 0
    if _ai_enrich_busy():
        logger.debug("skill.enrich_preempted", operation="enrich-skill", phase=phase, reason="aiEnrich_active")
        return 0

    if repository.has_pending_enrichment() and not _backend_is_up(ollama_base_url):
        # Deferred, never marked: the pending skills are retried when Ollama is back.
        logger.error("ai.unreachable", operation="enrich-skill", backend="ollama", base_url=ollama_base_url or get_ollama_base_url())
        collector.record_backend_unreachable("aiEnrichSkill")
        return 0

    repo_lock = threading.Lock()
    timed_generate = _make_timed_generate(repository, ollama_base_url, phase, repo_lock)
    logger.info("skill.enrich_cycle_started", operation="enrich-skill", phase=phase, limit=get_enrich_limit())
    return process_skill_enrichment(
        repository,
        timed_generate,
        fetch_names_fn=fetch_names_fn,
        limit=get_enrich_limit(),
        check_empty_description_only=not get_reprocess_categories(),
        should_stop_fn=repository.has_unverified_skills if phase == "auto_pending" else None,
        max_workers=get_ollama_max_parallel(),
        repository_lock=repo_lock,
    )


def enrich_skills(repository: SkillRepository, ollama_base_url=None) -> int:
    backend = get_backend()
    if backend == "ollama":
        return _enrich_ollama(repository, ollama_base_url, phase="requested")
    elif backend == "huggingface":
        return _enrich_huggingface(repository)
    elif is_cloud_backend():
        return _enrich_cloud(repository, fetch_names_fn=repository.fetch_requested_skill_names)
    else:
        logger.error("unknown_backend", backend=backend)
        return 0


def enrich_auto_pending(repository: SkillRepository, ollama_base_url=None) -> int:
    """Enrich auto-pending skills: verified=1, ai_enriched=0, not enrich_requested.

    Runs after duplicate review so verified-but-unenriched skills get enriched last.
    Skips skills with enrich_requested=1 since those were handled in the requested-first phase.
    """
    if repository.has_unverified_skills():
        logger.debug("skill.enrich_preempted", operation="enrich-skill", phase="auto_pending", reason="unverified_backlog")
        return 0
    if repository.has_requested_enrichment():
        logger.debug("skill.enrich_preempted", operation="enrich-skill", phase="auto_pending", reason="priority_request")
        return 0
    backend = get_backend()
    should_stop = repository.has_unverified_skills
    if backend == "ollama":
        return _enrich_ollama(repository, ollama_base_url, fetch_names_fn=repository.fetch_auto_pending_skill_names, phase="auto_pending")
    elif backend == "huggingface":
        return _enrich_huggingface(repository, fetch_names_fn=repository.fetch_auto_pending_skill_names, should_stop_fn=should_stop)
    elif is_cloud_backend():
        return _enrich_cloud(repository, should_stop_fn=should_stop)
    else:
        logger.error("unknown_backend", operation="enrich-skill", phase="auto_pending", backend=backend)
        return 0
