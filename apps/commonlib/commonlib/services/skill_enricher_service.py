import threading
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from typing import Callable
from commonlib.observability import get_logger, log_batch_inference_start
from commonlib.stopWatch import StopWatch

logger = get_logger("commonlib.services.skill_enricher_service")


class BackendUnavailable(Exception):
    """Raised by a generator when the model server is down mid-batch.

    The batch stops on it: nothing is written, so the items still to do stay pending and are
    retried once the server answers again instead of being written off as unenrichable.
    """


def log_no_pending_skills(limit: int) -> None:
    """The one record an idle skill cycle logs, shared by the ollama and huggingface paths."""
    logger.info("jobs.skipped", message="No skills pending.", reason="no_pending_skills", limit=limit)


def process_skill_enrichment(
    repository,
    generate_description_fn: Callable[[str, str], tuple[str, str]],
    fetch_names_fn: Callable = None,
    limit: int = 10,
    check_empty_description_only: bool = True,
    should_stop_fn: Callable[[], bool] = None,
    max_workers: int = 1,
    repository_lock=None,
) -> int:
    """Run the shared enrichment loop over a repository, keeping DB access out of services.

    `max_workers > 1` keeps up to that many generations in flight and refills a
    free worker as soon as one finishes (one server per idle Ollama server); DB work stays guarded by `repository_lock`.
    """
    fetch_names = fetch_names_fn if fetch_names_fn else repository.fetch_pending_skill_names
    names = fetch_names(limit, check_empty_description_only)
    if not names:
        log_no_pending_skills(limit)
        return 0
    logger.info("skill.enrich_started", count=len(names), limit=limit, check_empty_description_only=check_empty_description_only)
    if max_workers > 1 and len(names) > 1:
        return _process_parallel_skills(repository, generate_description_fn, names, should_stop_fn, max_workers, repository_lock or threading.Lock())
    count = 0
    stop_watch = StopWatch()
    for i, name in enumerate(names):
        stop_watch.start()
        try:
            count += _enrich_skill_once(repository, generate_description_fn, name, i, len(names))
        except BackendUnavailable:
            break
        stop_watch.end()
        logger.debug("skill.iteration_completed", index=i + 1, total=len(names))
        if i + 1 < len(names) and repository.has_requested_enrichment():
            logger.info("skill.enrich_preempted", remaining=len(names) - i - 1, reason="priority_request")
            break
        if i + 1 < len(names) and should_stop_fn and should_stop_fn():
            logger.info("skill.enrich_preempted", remaining=len(names) - i - 1, reason="preempted")
            break
    logger.info("skill.enrich_completed", updated=count, count=len(names))
    return count


def _enrich_skill_once(repository, generate_description_fn, name, index, total) -> int:
    context = ""
    try:
        context = repository.fetch_skill_context(name)
    except Exception:
        pass # context fetching fail shouldn't stop flow
    logger.debug("skill.enriching", index=index + 1, total=total, name=name, input_length=len(context) + len(name))
    log_batch_inference_start(logger, batch_size=1, batch_type="skills", current=index + 1, total=total)
    try:
        result = generate_description_fn(name, context)
        normalized = _normalize_generation_result(result)
        if normalized is None:
            logger.warning("skill.invalid_result", name=name, result_type=type(result).__name__)
            return 0
        description, category, learning_path = normalized
        if not (description and "Error" not in description):
            logger.warning("skill.description_failed", name=name)
            return 0
        result_log = {
            "description": description[:100] + "..." if len(description) > 100 else description,
            "category": category,
            "learning_path": len(learning_path)
        }
        fields = ["description", "category"] + (["learning_path"] if learning_path else [])
        logger.debug("skill.enriched", name=name, result=result_log)
        logger.debug("skill.persisting", name=name, fields=fields)
        repository.save_skill_result(name, description, category, learning_path)
        return 1
    except BackendUnavailable:
        # The server went away mid-batch: stop here and leave the rest pending.
        logger.error("skill.enrich_aborted", name=name, reason="backend_unavailable", remaining=total - index - 1)
        raise
    except Exception:
        logger.exception("skill.enrich_failed", name=name)
        return 0


def _persist_generation(repository, name, result, lock) -> bool:
    normalized = _normalize_generation_result(result)
    if normalized is None:
        logger.warning("skill.invalid_result", name=name, result_type=type(result).__name__)
        return False
    description, category, learning_path = normalized
    if not (description and "Error" not in description):
        logger.warning("skill.description_failed", name=name)
        return False
    result_log = {
        "description": description[:100] + "..." if len(description) > 100 else description,
        "category": category,
        "learning_path": len(learning_path),
    }
    logger.debug("skill.enriched", name=name, result=result_log)
    logger.debug("skill.persisting", name=name, fields=["description", "category"] + (["learning_path"] if learning_path else []))
    with lock:
        repository.save_skill_result(name, description, category, learning_path)
    return True


def _process_parallel_skills(repository, generate_description_fn, names, should_stop_fn, max_workers: int, lock) -> int:
    count = 0
    stop = False
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        pending = {}
        next_index = 0

        def submit_next():
            nonlocal next_index
            while next_index < len(names) and len(pending) < max_workers:
                name = names[next_index]
                with lock:
                    try:
                        context = repository.fetch_skill_context(name)
                    except Exception:
                        context = ""
                pending[pool.submit(generate_description_fn, name, context)] = (next_index, name)
                next_index += 1

        submit_next()
        while pending and not stop:
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                if stop:
                    break
                i, name = pending.pop(future)
                log_batch_inference_start(logger, batch_size=1, batch_type="skills", current=i + 1, total=len(names))
                try:
                    result = future.result()
                except BackendUnavailable:
                    logger.error("skill.enrich_aborted", name=name, reason="backend_unavailable", remaining=len(names) - i - 1)
                    stop = True
                    break
                except Exception:
                    logger.exception("skill.enrich_failed", name=name)
                    continue
                try:
                    if _persist_generation(repository, name, result, lock):
                        count += 1
                except Exception:
                    logger.exception("skill.enrich_failed", name=name)
                with lock:
                    priority = next_index < len(names) and repository.has_requested_enrichment()
                    preempted = next_index < len(names) and should_stop_fn is not None and should_stop_fn()
                if priority:
                    logger.info("skill.enrich_preempted", remaining=len(names) - next_index, reason="priority_request")
                    stop = True
                elif preempted:
                    logger.info("skill.enrich_preempted", remaining=len(names) - next_index, reason="preempted")
                    stop = True
            if not stop:
                submit_next()
        for future in pending:
            future.cancel()
    logger.info("skill.enrich_completed", updated=count, count=len(names))
    return count


def _normalize_generation_result(result) -> tuple[str, str | None, list] | None:
    """Accepts the (description, category[, learning_path]) tuple or a bare description string."""
    if isinstance(result, tuple) and len(result) in (2, 3):
        description, category = result[0], result[1]
        learning_path = result[2] if len(result) == 3 else []
        return description, category, list(learning_path or [])
    if isinstance(result, str):
        return result, None, []
    return None
