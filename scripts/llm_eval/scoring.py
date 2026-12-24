"""Field-level scoring against the golden labels.

Every comparison reuses a normalizer the project already ships instead of
defining a second dialect of the same rule:

* modalities go through ``commonlib.modality_extractor.normalize_modalities``;
* companies through ``commonlib.company.company_normalizer.normalize_company_name``;
* salaries compare as figures via ``aiEnrich.salary.salary_candidates.amounts``, so
  ``42.000 €`` and ``35 K`` are judged on the number, not on the spelling.

The deterministic baseline is scored from the same functions the workers apply
before any model runs, which is what makes "does the model add anything?"
answerable instead of rhetorical.
"""
from commonlib.company.company_normalizer import normalize_company_name
from commonlib.modality_extractor import extract_modalities, normalize_modalities

from aiEnrich.salary.salary_candidates import amounts, find_salary_candidates

SCORED_FIELDS = ("required_technologies", "optional_technologies", "salary", "modality", "hybrid_info", "company")
TECH_FIELDS = ("required_technologies", "optional_technologies")


def _norm_tech(values) -> set[str]:
    if not isinstance(values, (list, tuple)):
        return set()
    return {" ".join(str(value).split()).casefold() for value in values if str(value).strip()}


def _f1(predicted: set, expected: set) -> float:
    if not predicted and not expected:
        return 1.0
    if not predicted or not expected:
        return 0.0
    hits = len(predicted & expected)
    return 2 * hits / (len(predicted) + len(expected))


def _same_amounts(predicted, expected) -> bool:
    left, right = amounts(predicted or ""), amounts(expected or "")
    if not left and not right:
        return (predicted is None) == (expected is None)
    return len(left) == len(right) and all(any(abs(a - b) < 0.01 for b in right) for a in left)


def baseline(case) -> dict:
    """What the non-LLM layer answers for this offer; no technology extractor exists."""
    candidates = find_salary_candidates(case.markdown)
    return {
        "modality": extract_modalities(case.title, case.location, case.markdown),
        "salary": candidates[0]["text"] if candidates else None,
    }


def score_case(predicted: dict, case) -> dict:
    """Judge only the case's fields that `predicted` actually produced.

    A failure case names the single rejected field, so its other answers are not
    compared against a label that was never checked.
    """
    labels = case.labels
    scored = {}
    for field in TECH_FIELDS:
        if field in case.fields and field in predicted:
            scored[field] = _f1(_norm_tech(predicted[field]), _norm_tech(labels[field]))
    if "modality" in case.fields and "modality" in predicted:
        scored["modality"] = float(normalize_modalities(predicted["modality"]) == normalize_modalities(labels["modality"]))
    if "salary" in case.fields and "salary" in predicted:
        scored["salary"] = float(_same_amounts(predicted["salary"], labels["salary"]))
        scored["invented_salary"] = float(bool(predicted["salary"]) and not labels["salary"])
    if "hybrid_info" in case.fields and "hybrid_info" in predicted:
        scored["hybrid_info"] = float((predicted["hybrid_info"] is None) == (labels["hybrid_info"] is None))
    if "company" in case.fields and "company" in predicted:
        scored["company"] = float(normalize_company_name(predicted["company"]) == normalize_company_name(labels["company"]))
        scored["invented_company"] = float(bool(predicted["company"]) and not labels["company"])
    return scored


def _mean(values) -> float:
    return sum(values) / len(values) if values else 0.0


def score(predictions: dict, cases) -> dict:
    """Aggregate per-field scores; `predictions` maps case id to a result object."""
    per_field: dict[str, list[float]] = {}
    failed, missing = [], []
    for case in cases:
        predicted = predictions.get(case.id)
        if predicted is None:
            missing.append(case.id)
            continue
        if predicted.get("error"):
            failed.append(case.id)
            continue
        for field, value in score_case(predicted, case).items():
            per_field.setdefault(field, []).append(value)
    return {
        "cases": len(cases),
        "fields": {field: _mean(per_field.get(field, [])) for field in SCORED_FIELDS if field in per_field},
        "extra": {field: _mean(per_field[field]) for field in ("invented_company", "invented_salary") if field in per_field},
        "failed": failed,
        "missing": missing,
    }
