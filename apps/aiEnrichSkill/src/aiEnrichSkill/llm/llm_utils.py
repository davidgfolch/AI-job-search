import copy
import time
import torch
from typing import List, Callable, Any, TypeVar

from commonlib.observability import get_logger, log_batch_inference_start
from ..config import get_gpu_cleanup

T = TypeVar('T')
STOP_POLL_SECONDS = 2.0

logger = get_logger("aiEnrichSkill.llm.llm_utils")


def _make_stopping_criteria(should_stop_fn: Callable[[], bool], poll_seconds: float = STOP_POLL_SECONDS):
    """Checks the database between tokens so a priority request can interrupt a running batch."""
    from transformers import StoppingCriteria

    class _PreemptStoppingCriteria(StoppingCriteria):
        def __init__(self):
            self.last_check = time.monotonic()
            self.triggered = False

        def __call__(self, _input_ids, _scores, **kwargs) -> bool:
            if time.monotonic() - self.last_check < poll_seconds:
                return False
            self.last_check = time.monotonic()
            try:
                self.triggered = bool(should_stop_fn())
            except Exception as ex:
                logger.warning("batch.stop_check_failed", error=str(ex))
                self.triggered = False
            return self.triggered

    return _PreemptStoppingCriteria()


def _prepare_prompts(pipeline, items, tokenizer_fn, build_messages_fn, handle_error_fn):
    prompts = []
    valid_indices = []
    for i, item in enumerate(items):
        try:
            messages = build_messages_fn(item)
            prompt = tokenizer_fn(pipeline.tokenizer, messages)
            if prompt:
                prompts.append(prompt)
                valid_indices.append(i)
        except Exception as e:
            handle_error_fn(item, e)
    return prompts, valid_indices


def process_batch(
    pipeline: Any,
    items: List[T],
    tokenizer_fn: Callable[[Any, List[dict]], str],
    build_messages_fn: Callable[[T], List[dict]],
    handle_result_fn: Callable[[T, str], None],
    handle_error_fn: Callable[[T, Exception], None],
    timeout_per_item: float,
    batch_description: str = "items",
    should_stop_fn: Callable[[], bool] | None = None,
    current: int | None = None,
    total: int | None = None
) -> int:
    prompts, valid_indices = _prepare_prompts(pipeline, items, tokenizer_fn, build_messages_fn, handle_error_fn)

    if not prompts:
        return 0

    success_count = 0
    criteria = _make_stopping_criteria(should_stop_fn) if should_stop_fn is not None else None
    try:
        batch_start = time.time()
        log_batch_inference_start(logger, batch_size=len(prompts), batch_type=batch_description, current=current, total=total)
        generation_config = copy.copy(pipeline.generation_config)
        # A batch runs concurrently, so its wall time is one item's timeout, not the sum.
        generation_config.max_time = timeout_per_item
        generate_kwargs = {"stopping_criteria": [criteria]} if criteria is not None else {}
        outputs = pipeline(prompts, batch_size=len(prompts), generation_config=generation_config, **generate_kwargs)
        batch_duration = time.time() - batch_start
        if criteria is not None and criteria.triggered:
            logger.info("batch.preempted", batch_size=len(prompts), type=batch_description, duration=batch_duration)
            return 0
        logger.info("batch.inference_complete", batch_size=len(prompts), type=batch_description, duration=batch_duration)

        for i, output in enumerate(outputs):
            original_idx = valid_indices[i]
            item = items[original_idx]
            try:
                generated_text = output[0]['generated_text']
                handle_result_fn(item, generated_text)
                success_count += 1
            except Exception as e:
                handle_error_fn(item, e)

    except Exception as e:
        logger.exception("batch.inference_failed", type=batch_description, error=str(e))
        for i in valid_indices:
            handle_error_fn(items[i], Exception(f"Batch Inference Failed: {e}"))
    finally:
        if get_gpu_cleanup() and torch.cuda.is_available():
            torch.cuda.empty_cache()

    return success_count
