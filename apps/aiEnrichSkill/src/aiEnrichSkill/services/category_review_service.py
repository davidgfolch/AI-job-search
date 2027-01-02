import time
from contextlib import nullcontext
from typing import Optional

from commonlib.cloud.cloud_llm import chat, is_cloud
from commonlib.observability import get_logger
from commonlib.ollama.ollama_activity import LOW_PRIORITY, request_slot
from commonlib.ollama.ollama_client import query_ollama
from commonlib.services.metrics_collector import MetricsCollector
from commonlib.skill.skill_category_review import build_category_review_messages, parse_category_review

from ..config import get_backend, get_category_review_batch, get_ollama_base_url, get_ollama_model, get_provider_model, get_timeout
from ..repositories.skill_repository import SkillRepository
from .idle_scheduler import CategoryReviewScheduler
from .skill_context_helper import fetch_skill_context_safe

logger = get_logger("aiEnrichSkill.category_review_service")
collector = MetricsCollector()
MODULE = "aiEnrichSkillCategoryReview"


def generate_category_review_ollama(name: str, current: str, description: str, context: str, vocabulary: str, ollama_base_url: Optional[str] = None) -> str:
    messages = build_category_review_messages(name, current, description, context, vocabulary)
    prompt = f"{messages[0]['content']}\n\n{messages[1]['content']}"
    raw = query_ollama(
        prompt=prompt,
        model=get_ollama_model(),
        primary_url=ollama_base_url or get_ollama_base_url(),
        timeout=int(get_timeout()),
        json_mode=False,
        log=logger,
    )
    return parse_category_review(raw or "")


def generate_category_review_cloud(name: str, current: str, description: str, context: str, vocabulary: str) -> str:
    messages = build_category_review_messages(name, current, description, context, vocabulary)
    raw = chat(get_backend(), messages=messages, timeout=int(get_timeout()), model=get_provider_model())
    return parse_category_review(raw or "")


def generate_category_review_huggingface(name: str, current: str, description: str, context: str, vocabulary: str, should_stop_fn=None) -> str:
    from ..llm.llm_client import get_pipeline
    from ..llm.llm_utils import process_batch
    outputs = []
    messages = build_category_review_messages(name, current, description, context, vocabulary)

    def apply_template(tokenizer, chat_messages):
        return tokenizer.apply_chat_template(chat_messages, tokenize=False, add_generation_prompt=True)

    process_batch(
        get_pipeline(), [{"name": name, "messages": messages}],
        apply_template, lambda item: item["messages"],
        lambda _item, text: outputs.append(text), lambda item, exc: logger.warning("skill.category_review.failed", operation="categories", skill=item["name"], error=str(exc)),
        get_timeout(), "category reviews", should_stop_fn=should_stop_fn,
    )
    return parse_category_review(outputs[0]) if outputs else ""


def generate_category_review(name: str, current: str, description: str, context: str, vocabulary: str, ollama_base_url: Optional[str] = None, should_stop_fn=None) -> str:
    provider = get_backend()
    if is_cloud(provider):
        return generate_category_review_cloud(name, current, description, context, vocabulary)
    if provider == "huggingface":
        return generate_category_review_huggingface(name, current, description, context, vocabulary, should_stop_fn)
    return generate_category_review_ollama(name, current, description, context, vocabulary, ollama_base_url)


def review_skill_category(repository: SkillRepository, name: str, ollama_base_url: Optional[str] = None, should_stop_fn=None) -> str:
    """Review one skill category from its description and bounded job context; saves it when it changed."""
    skill = repository.fetch_skill_category_input(name)
    if not skill:
        return ""
    _, current, description = skill
    vocabulary = ", ".join(repository.fetch_categories())
    context = fetch_skill_context_safe(repository, name)
    category = generate_category_review(name, current, description, context, vocabulary, ollama_base_url, should_stop_fn)
    if category and category != current:
        repository.save_category(name, category)
    return category


def enrich_skill_categories(repository: SkillRepository, ollama_base_url: Optional[str] = None, scheduler: Optional[CategoryReviewScheduler] = None) -> int:
    """Low-priority pass over skills whose category is empty or generic, run while the model is free."""
    scheduler = scheduler or CategoryReviewScheduler()
    batch = get_category_review_batch()
    names = repository.fetch_pending_category_review_names(max(batch * 5, 10))
    candidates = [name for name in names if not scheduler.should_skip(name)]
    if not candidates:
        scheduler.note_stopped()
        return 0
    updated = 0
    provider = get_backend()
    cloud = is_cloud(provider)
    local_hf = provider == "huggingface"
    for name in candidates:
        if updated >= batch:
            break
        if repository.has_pending_enrichment():
            logger.debug("skill.category_review.yielded", operation="categories", skill=name, reason="priority_work")
            scheduler.note_stopped()
            break
        start = time.time()
        slot = nullcontext(True) if cloud else request_slot(priority=LOW_PRIORITY)
        try:
            with slot as acquired:
                if not acquired:
                    scheduler.note_deferred("model_busy")
                    return updated
                scheduler.note_started()
                if local_hf:
                    category = review_skill_category(repository, name, ollama_base_url, should_stop_fn=repository.has_pending_enrichment)
                else:
                    category = review_skill_category(repository, name, ollama_base_url)
            if local_hf and not category and repository.has_pending_enrichment():
                logger.debug("skill.category_review.yielded", operation="categories", skill=name, reason="priority_work")
                scheduler.note_stopped()
                return updated
            if not category:
                scheduler.note_failed_skill(name)
                continue
            duration = time.time() - start
            collector.record_job(MODULE, duration, True)
            logger.info("skill.category_review.saved", operation="categories", skill=name, category=category, duration=duration)
            scheduler.note_success()
            updated += 1
        except Exception as exc:
            duration = time.time() - start
            collector.record_job(MODULE, duration, False)
            collector.record_error(MODULE, str(exc))
            logger.exception("skill.category_review.failed", operation="categories", skill=name, error=str(exc))
            scheduler.note_failure()
            break
    return updated
