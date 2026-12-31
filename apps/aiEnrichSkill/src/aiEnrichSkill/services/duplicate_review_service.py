import time
from contextlib import nullcontext
from typing import Optional

from commonlib.cloud.cloud_llm import chat, is_cloud
from commonlib.observability import get_logger
from commonlib.ollama.ollama_activity import LOW_PRIORITY, request_slot
from commonlib.ollama.ollama_client import query_ollama
from commonlib.services.metrics_collector import MetricsCollector
from commonlib.skill.skill_duplicates import build_duplicate_messages, parse_duplicate_pairs

from ..config import get_backend, get_ollama_base_url, get_ollama_model, get_provider_model, get_timeout
from ..learning_config import get_dedup_batch
from ..repositories.skill_repository import SkillRepository
from .idle_scheduler import DuplicateReviewScheduler

logger = get_logger("aiEnrichSkill.duplicate_review_service")
collector = MetricsCollector()
MODULE = "aiEnrichSkillDuplicateReview"


def _unique_names(names: list[str]) -> list[str]:
    """Keep the first spelling of each name, comparing case-insensitively."""
    seen: set[str] = set()
    result: list[str] = []
    for name in names:
        key = name.lower()
        if key not in seen:
            seen.add(key)
            result.append(name)
    return result


def _ollama_pairs(names: list[str], pending: list[str], ollama_base_url: Optional[str] = None) -> str:
    messages = build_duplicate_messages(names, pending)
    prompt = f"{messages[0]['content']}\n\n{messages[1]['content']}"
    raw = query_ollama(
        prompt=prompt,
        model=get_ollama_model(),
        primary_url=ollama_base_url or get_ollama_base_url(),
        timeout=int(get_timeout()),
        json_mode=False,
        log=logger,
    )
    return raw or ""


def _cloud_pairs(names: list[str], pending: list[str]) -> str:
    messages = build_duplicate_messages(names, pending)
    raw = chat(get_backend(), messages=messages, timeout=int(get_timeout()), model=get_provider_model())
    return raw or ""


def _hf_pairs(names: list[str], pending: list[str], should_stop_fn=None) -> str:
    from ..llm.llm_client import get_pipeline
    from ..llm.llm_utils import process_batch
    outputs = []
    messages = build_duplicate_messages(names, pending)

    def apply_template(tokenizer, chat_messages):
        return tokenizer.apply_chat_template(chat_messages, tokenize=False, add_generation_prompt=True)

    process_batch(
        get_pipeline(), [{"name": "dedup", "messages": messages}],
        apply_template, lambda item: item["messages"],
        lambda _item, text: outputs.append(text),
        lambda _item, exc: logger.warning("skill.dedup.failed", operation="dedup-skill", error=str(exc)),
        get_timeout(), "duplicate reviews", should_stop_fn=should_stop_fn,
    )
    return outputs[0] if outputs else ""


def generate_duplicate_pairs(names: list[str], pending: list[str], ollama_base_url: Optional[str] = None, should_stop_fn=None) -> str:
    provider = get_backend()
    if is_cloud(provider):
        return _cloud_pairs(names, pending)
    if provider == "huggingface":
        return _hf_pairs(names, pending, should_stop_fn)
    return _ollama_pairs(names, pending, ollama_base_url)


def review_duplicate_skills(repository: SkillRepository, ollama_base_url: Optional[str] = None,
                            scheduler: Optional[DuplicateReviewScheduler] = None) -> int:
    """Check unverified skills for duplicate names, merge aliases and mark them verified."""
    scheduler = scheduler or DuplicateReviewScheduler()
    pending = repository.fetch_pending_duplicate_names(get_dedup_batch())
    if not pending:
        scheduler.note_stopped()
        return 0
    while len(pending) > 0:
        if repository.has_requested_enrichment():
            logger.debug("skill.dedup.yielded", operation="dedup-skill", reason="priority_request")
            scheduler.note_stopped()
            return 0
        names = _unique_names([*repository.fetch_all_skill_names(), *pending])
        provider = get_backend()
        cloud = is_cloud(provider)
        local_hf = provider == "huggingface"
        start = time.time()
        slot = nullcontext(True) if cloud else request_slot(priority=LOW_PRIORITY)
        try:
            with slot as acquired:
                if not acquired:
                    scheduler.note_deferred("model_busy")
                    return 0
                scheduler.note_started(pending)
                if local_hf:
                    raw = generate_duplicate_pairs(names, pending, ollama_base_url, should_stop_fn=repository.has_requested_enrichment)
                else:
                    raw = generate_duplicate_pairs(names, pending, ollama_base_url)
            if local_hf and not raw and repository.has_requested_enrichment():
                logger.debug("skill.dedup.yielded", operation="dedup-skill", reason="priority_work")
                scheduler.note_stopped()
                return 0
            pairs = parse_duplicate_pairs(raw, names, pending)
            logger.info("skill.dedup.processing", operation="dedup-skill", pending=len(pending), pairs=len(pairs), names=pending)
            merged = 0
            for alias, canonical in pairs:
                logger.info("skill.dedup.processing.item", operation="dedup-skill", alias=alias, canonical=canonical)
                if repository.merge_skill(alias, canonical):
                    merged += 1
                    logger.info("skill.dedup.merged", operation="dedup-skill", alias=alias, canonical=canonical)
            repository.mark_skills_verified([*pending, *(canonical for _, canonical in pairs)])
            duration = time.time() - start
            collector.record_job(MODULE, duration, True)
            logger.info("skill.dedup.completed", operation="dedup-skill", pending=len(pending), merged=merged, duration=duration)
            scheduler.note_success()
            return merged
        except Exception as exc:
            duration = time.time() - start
            collector.record_job(MODULE, duration, False)
            collector.record_error(MODULE, str(exc))
            logger.exception("skill.dedup.failed", operation="dedup-skill", error=str(exc))
            scheduler.note_failure()
            return 0
