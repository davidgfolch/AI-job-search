"""Golden cases: the sampled offers joined with their hand labels.

The offer text lives in `pool.json` (produced by `sample.py`) and the labels in
`labels.json`, keyed by sampled id, so a label correction never rewrites the
offer text and the two files can be reviewed independently.

Fields are validated against the production contract rather than a copy of it:
`EXTRACTION_SCHEMA` in `aiEnrich.extraction_contract` is what the model is
grammar-constrained to, so a golden case carrying an unknown field would score
something the worker cannot even produce.

Tiers:
  core     hand-labelled, worth reviewing before trusting a number
  extra    hand-labelled first pass, less studied
  failure  a human rejected this worker's answer with the job-detail rubbish
           button, which writes `aienrich error: field (reason) -> value` into
           the job comments and nulls the field. Only the rejected field is
           judged, and the correct answer is null.
"""
import json
from dataclasses import dataclass
from pathlib import Path

from aiEnrich.extraction_contract import EXTRACTION_SCHEMA, build_extraction_prompt

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
POOL_PATH = GOLDEN_DIR / "pool.json"
LABELS_PATH = GOLDEN_DIR / "labels.json"
TIERS = ("failure", "core", "extra")
LABEL_FIELDS = (*EXTRACTION_SCHEMA["properties"], "company")
ENTRY_KEYS = {"tier", "fields", "labels"}


class GoldenSetError(ValueError):
    pass


@dataclass(frozen=True)
class GoldenCase:
    id: str
    source: str
    title: str
    location: str
    markdown: str
    labels: dict
    tier: str
    fields: tuple[str, ...]

    def prompt(self) -> str:
        """The exact prompt the worker sends, so the harness measures production."""
        return build_extraction_prompt(self.title, self.markdown)


def _read(path: Path) -> dict:
    if not path.exists():
        raise GoldenSetError(f"missing {path}; run `python -m llm_eval.sample` first")
    return json.loads(path.read_text(encoding="utf-8"))


def _check_entry(case_id: str, entry: dict) -> tuple[str, tuple[str, ...]]:
    unknown = sorted(set(entry) - ENTRY_KEYS)
    if unknown:
        raise GoldenSetError(f"{case_id}: unknown label keys {', '.join(unknown)}")
    tier = entry.get("tier")
    if tier not in TIERS:
        raise GoldenSetError(f"{case_id}: tier must be one of {TIERS}, got {tier!r}")
    labels = entry.get("labels") or {}
    missing = [field for field in LABEL_FIELDS if field not in labels]
    if missing:
        raise GoldenSetError(f"{case_id}: labels missing {', '.join(missing)}")
    extra = [field for field in labels if field not in LABEL_FIELDS]
    if extra:
        raise GoldenSetError(f"{case_id}: labels carry unknown fields {', '.join(extra)}")
    for field in ("required_technologies", "optional_technologies", "modality"):
        if not isinstance(labels[field], list):
            raise GoldenSetError(f"{case_id}: {field} must be a list")
    for field in ("salary", "hybrid_info", "company"):
        if labels[field] is not None and not isinstance(labels[field], str):
            raise GoldenSetError(f"{case_id}: {field} must be a string or null")
    fields = tuple(entry.get("fields") or LABEL_FIELDS)
    unknown_fields = [field for field in fields if field not in LABEL_FIELDS]
    if unknown_fields:
        raise GoldenSetError(f"{case_id}: judged fields unknown: {', '.join(unknown_fields)}")
    if tier == "failure":
        if not entry.get("fields"):
            raise GoldenSetError(f"{case_id}: a failure case must name the rejected field")
        offending = [field for field in fields if labels[field] is not None]
        if offending:
            raise GoldenSetError(f"{case_id}: a rejected field must be labelled null, got {', '.join(offending)}")
    return tier, fields


def load_cases(tier: str | None = None, strict: bool = True) -> list[GoldenCase]:
    """Every labelled case, optionally only one tier, in pool order.

    An unlabelled sampled offer is never silently dropped: scoring a run over
    fewer cases than the baseline would look like a regression, so `strict`
    raises instead and only the status command asks for the lenient form.
    """
    if tier is not None and tier not in TIERS:
        raise GoldenSetError(f"tier must be one of {TIERS}, got {tier!r}")
    pool = _read(POOL_PATH)["cases"]
    labels = _read(LABELS_PATH)["cases"]
    unknown = sorted(set(labels) - {case["id"] for case in pool})
    if unknown:
        raise GoldenSetError(f"labels for ids absent from the pool: {', '.join(unknown)}")
    cases, unlabelled = [], []
    for entry in pool:
        case_id = entry["id"]
        labelled = labels.get(case_id)
        if labelled is None:
            unlabelled.append(case_id)
            continue
        case_tier, fields = _check_entry(case_id, labelled)
        cases.append(GoldenCase(
            id=case_id, source=entry["source"], title=entry["input"]["title"],
            location=entry["input"]["location"], markdown=entry["input"]["markdown"],
            labels=labelled["labels"], tier=case_tier, fields=fields,
        ))
    if unlabelled and strict:
        raise GoldenSetError(f"{len(unlabelled)} sampled offers are still unlabelled: {', '.join(unlabelled)}")
    return [case for case in cases if tier is None or case.tier == tier]


def tier_counts() -> dict:
    cases = load_cases(strict=False)
    counts = {tier: sum(1 for case in cases if case.tier == tier) for tier in TIERS}
    counts["unlabelled"] = len(_read(POOL_PATH)["cases"]) - len(cases)
    return counts
