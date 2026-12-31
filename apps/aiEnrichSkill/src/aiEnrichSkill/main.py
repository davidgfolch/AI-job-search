#!/usr/bin/env python
import warnings
from importlib.metadata import version as _v

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

from commonlib.observability import configure_logging, get_logger
from commonlib.ai.ai_helpers import logIdleWait, idleWait
from commonlib.terminalColor import cyan
from commonlib.sql.mysqlUtil import MysqlUtil
from commonlib.sql.connection_manager import wait_for_db
from commonlib.services.metrics_collector import MetricsCollector
from commonlib.ollama.ollama_client import resolve_ollama_url
from commonlib.ollama.ollama_discovery import maybe_persist_discovered_url
from .config import get_enabled, get_backend, get_ollama_base_url, get_max_ollama_failures, get_category_review_enabled
from .learning_config import get_dedup_enabled
from .repositories.skill_repository import SkillRepository
from .services.category_review_service import enrich_skill_categories
from .services.duplicate_review_service import review_duplicate_skills
from .services.enrichment_service import enrich_skills, enrich_auto_pending
from .services.idle_scheduler import (
    CategoryReviewScheduler, DuplicateReviewScheduler, LearningPathScheduler, should_run_learning_paths,
)
from .services.learning_path_service import enrich_learning_paths

configure_logging("aiEnrichSkill")

logger = get_logger("aiEnrichSkill.main")
collector = MetricsCollector()


def _resolve_ollama_url() -> str:
    """Resolve Ollama with the same bounded wait the worker uses at startup."""
    ollama_consecutive_failures = 0
    while True:
        configured = get_ollama_base_url()
        resolved_url = resolve_ollama_url(primary_url=configured, log=logger)
        if resolved_url is not None:
            maybe_persist_discovered_url("AI_ENRICHSKILL_OLLAMA_BASE_URL", configured, resolved_url, log=logger)
            return resolved_url
        ollama_consecutive_failures += 1
        max_failures = get_max_ollama_failures()
        logger.error("ollama.unreachable", base_url=configured, consecutive_failures=ollama_consecutive_failures, max_failures=max_failures)
        if ollama_consecutive_failures == max_failures:
            # Keep waiting: exiting here turned a sleeping Ollama server into a
            # container restart storm that starved the database on resume.
            logger.critical("ollama.waiting_after_failures", consecutive_failures=ollama_consecutive_failures)
        logIdleWait(cyan('Ollama unreachable, retrying... '), '10s', "ai.retry_wait", reason="backend_unavailable")


def _wait_idle(repository: SkillRepository, scheduler: LearningPathScheduler) -> None:
    if scheduler.deferred:
        # The backfill already recorded `skill.learning_path.deferred` for this cycle.
        idleWait(cyan('Ollama busy, waiting for a free slot.'), '3s')
        return
    reason = "priority_request" if repository.has_requested_enrichment() else "unverified_backlog" if repository.has_unverified_skills() else "pending_enrichment" if repository.has_pending_enrichment() else None
    if reason:
        logger.info("skill.loop_waiting", operation="enrich-skill", reason=reason)
    idleWait(cyan('All skills enriched.'), '10s')


def _run_cycle(repository: SkillRepository, ollama_base_url, scheduler, category_scheduler, duplicate_scheduler) -> bool:
    if enrich_skills(repository, ollama_base_url=ollama_base_url) > 0:
        return True
    if get_dedup_enabled() and duplicate_scheduler.ready():
        if review_duplicate_skills(repository, ollama_base_url=ollama_base_url, scheduler=duplicate_scheduler) > 0:
            return True
    else:
        duplicate_scheduler.note_stopped()
    if enrich_auto_pending(repository, ollama_base_url=ollama_base_url) > 0:
        return True
    if should_run_learning_paths(scheduler):
        if enrich_learning_paths(repository, ollama_base_url=ollama_base_url, scheduler=scheduler) > 0:
            return True
    else:
        scheduler.note_stopped()
    if get_category_review_enabled() and category_scheduler.ready():
        if enrich_skill_categories(repository, ollama_base_url=ollama_base_url, scheduler=category_scheduler) > 0:
            return True
    else:
        category_scheduler.note_stopped()
    return False


def run():
    logger.info("startup", version=_v('aiEnrichSkill'))
    if not get_enabled():
        logger.info("disabled")
        return
    wait_for_db(log=logger)
    active_backend = get_backend()
    ollama_base_url = _resolve_ollama_url() if active_backend == "ollama" else get_ollama_base_url()
    scheduler = LearningPathScheduler()
    category_scheduler = CategoryReviewScheduler()
    duplicate_scheduler = DuplicateReviewScheduler()
    with MysqlUtil() as mysql:
        while True:
            backend = get_backend()
            if backend != active_backend:
                active_backend = backend
                if backend == "ollama":
                    # A live switch back from HuggingFace needs a fresh URL in this process.
                    ollama_base_url = _resolve_ollama_url()
            collector.record_heartbeat("aiEnrichSkill")
            repository = SkillRepository(mysql)
            did_work = _run_cycle(repository, ollama_base_url, scheduler, category_scheduler, duplicate_scheduler)
            collector.persist()
            if not did_work:
                _wait_idle(repository, scheduler)
