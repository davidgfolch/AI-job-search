import time
from typing import Any, Dict, List

from commonlib.ai.ai_helpers import NO_DESCRIPTION_REASON
from commonlib.services.skill_enricher_service import log_no_pending_skills
from commonlib.stopWatch import StopWatch
from commonlib.observability import get_logger
from commonlib.services.metrics_collector import MetricsCollector

from ..config import get_batch_size, get_enrich_limit, get_learning_paths_enabled, get_timeout
from ..hardware import hardware_info
from ..domain.mappers import build_skill_prompt_messages
from ..domain.parsers import parse_skill_enrichment_result
from ..repositories.skill_repository import SkillRepository
from .link_validator import validate_learning_paths
from .skill_context_helper import fetch_skill_context_safe

logger = get_logger("aiEnrichSkill.hf_enrichment")
collector = MetricsCollector()


def _enrich_huggingface(repository: SkillRepository, *, fetch_names_fn=None, should_stop_fn=None) -> int:
    from ..llm.llm_client import get_pipeline

    batch_size = get_batch_size()
    logger.info("batch.resolved", batch_size=batch_size, **hardware_info())
    limit = get_enrich_limit()
    pipe = None
    count = 0
    overall_start_time = time.time()

    while True:
        if fetch_names_fn is not None:
            names = fetch_names_fn(limit)
            run_batch_size = batch_size
        else:
            requested = repository.fetch_requested_skill_names(limit)
            if requested:
                logger.info("skill.priority_work", count=len(requested), reason="enrich_requested")
                names = [requested[0]]
                run_batch_size = 1
            else:
                names = []
                run_batch_size = batch_size
        skills = [{'name': name} for name in names]
        if not skills:
            if count == 0:
                log_no_pending_skills(limit)
            return count

        collector.set_pending("aiEnrichSkill", len(skills))
        logger.info("skills.found", total=len(skills), batch_size=run_batch_size)
        if pipe is None:
            pipe = get_pipeline()
        snapshot = set(repository.fetch_all_requested_skill_names())

        def has_new_request(snapshot=snapshot) -> bool:
            return any(name not in snapshot for name in repository.fetch_all_requested_skill_names())

        preempted = False
        for i in range(0, len(skills), run_batch_size):
            batch_items = skills[i:i + run_batch_size]
            stop_fn = (lambda: has_new_request() or bool(should_stop_fn and should_stop_fn()))
            processed_count = _process_skill_batch(
                repository, pipe, batch_items, i, len(skills), count, overall_start_time, should_stop_fn=stop_fn
            )
            count += processed_count
            if has_new_request():
                logger.debug("skill.enrich_preempted", remaining=len(skills) - i - len(batch_items), reason="priority_request")
                preempted = True
                break
            if should_stop_fn and should_stop_fn():
                logger.debug("skill.enrich_preempted", operation="enrich-skill", remaining=len(skills) - i - len(batch_items), reason="unverified_backlog")
                return count
        if not preempted:
            return count


def _build_batch_callbacks(repository, batch_items, categories, start_idx, total):
    counts = {"success": 0}
    timing = {"last": time.time()}

    def build_messages_with_context(item: Dict[str, str]) -> List[dict]:
        name = item['name']
        idx = batch_items.index(item)
        current_idx = start_idx + idx + 1
        context = fetch_skill_context_safe(repository, name)
        generates = "description,category,learning_path" if get_learning_paths_enabled() else "description,category"
        logger.info("skill.started", skill=name, index=current_idx, total=total, generates=generates)
        return build_skill_prompt_messages(name, context, categories)

    def on_success(item: Dict[str, str], generated_text: str):
        name = item['name']
        now = time.time()
        duration = now - timing["last"]
        timing["last"] = now
        description, category, *rest = parse_skill_enrichment_result(generated_text)
        learning_path = validate_learning_paths(name, rest[0] if rest else [])
        success = bool(description) and "Error" not in description
        collector.record_job("aiEnrichSkill", duration, success)
        logger.info("skill.result", duration=duration, skill=name, success=success)
        if success:
            repository.save_skill_result(name, description, category, learning_path)
            counts["success"] += 1
        else:
            logger.warning("skill.failed_to_generate", skill=name)
            repository.fail_skill(name, NO_DESCRIPTION_REASON)

    def on_error(item: Dict[str, str], ex: Exception):
        name = item['name']
        now = time.time()
        duration = now - timing["last"]
        timing["last"] = now
        collector.record_job("aiEnrichSkill", duration, False)
        collector.record_error("aiEnrichSkill", str(ex))
        logger.info("skill.result", duration=duration, skill=name, success=False)
        logger.exception("skill.failed", skill=name, error=str(ex))
        repository.fail_skill(name, str(ex))

    return build_messages_with_context, on_success, on_error, counts


def _process_skill_batch(
    repository: SkillRepository,
    pipeline: Any,
    batch_items: List[Dict[str, str]],
    start_idx: int,
    total: int,
    _current_global_count: int,
    _start_time: float,
    should_stop_fn=None
) -> int:
    from ..llm.llm_utils import process_batch

    stop_watch_batch = StopWatch()
    stop_watch_batch.start()
    categories = ", ".join(repository.fetch_categories())
    build_messages_with_context, on_success, on_error, counts = _build_batch_callbacks(
        repository, batch_items, categories, start_idx, total
    )

    def apply_template(tokenizer, messages):
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    extra_kwargs = {"should_stop_fn": should_stop_fn} if should_stop_fn is not None else {}
    process_batch(
        pipeline, batch_items, apply_template, build_messages_with_context, on_success, on_error,
        get_timeout(), "skills", current=start_idx + 1, total=total, **extra_kwargs
    )
    stop_watch_batch.end()
    return counts["success"]
