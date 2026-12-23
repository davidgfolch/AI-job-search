"""Salary precedence and grounding against the offer text.

A model value is kept only when every amount it returns is written in the offer, so a
hallucinated salary never overwrites the scrapper's own value. Order: the value the
scrapper already stored, then a grounded model value, then the best deterministic
candidate. A gap that still had a salary cue is logged instead of disappearing.
"""
from .salary_candidates import MIN_SCORE, amounts, find_salary_candidates, has_salary_cue, is_salary_value

UNGROUNDED_EVENT = "ai.ungrounded_salary"
SILENT_MISS_EVENT = "ai.silent_miss"


def _has_digits(value) -> bool:
    return any(char.isdigit() for char in str(value or ""))


def _is_grounded(value: str, offer: str) -> bool:
    wanted = amounts(value)
    if not wanted:
        return False
    available = amounts(offer)
    return all(any(abs(number - candidate) < 0.01 for candidate in available) for number in wanted)


def resolve_salary(result: dict, markdown: str, scraped_salary=None, log=None) -> dict:
    """Sets `result["salary"]` from the best available source; mutates and returns `result`."""
    model_salary = result.get("salary")
    candidates = find_salary_candidates(markdown)
    # A model value that is only a number in the text ("lasts 20 working days", an address,
    # a training budget) is not a salary even though every digit appears in the offer.
    grounded = bool(model_salary) and is_salary_value(model_salary) and _is_grounded(model_salary, markdown)
    if model_salary and not grounded and log is not None:
        log.warning(UNGROUNDED_EVENT, salary=model_salary)
    if _has_digits(scraped_salary) and is_salary_value(scraped_salary):
        salary = str(scraped_salary).strip()
    elif grounded:
        salary = model_salary
    else:
        best = next((candidate for candidate in candidates if candidate["score"] >= MIN_SCORE), None)
        salary = best["text"] if best else None
    result["salary"] = salary
    if salary is None and has_salary_cue(markdown) and log is not None:
        log.warning(SILENT_MISS_EVENT, field="salary")
    return result
