import json
from typing import Any, Callable

from commonlib.ai.ai_helpers import MAX_HYBRID_INFO_LEN, VALID_MODALITIES
from commonlib.company.company_normalizer import UNSPECIFIED_COMPANY
from commonlib.json_helpers import strip_code_fence
from commonlib.modality_extractor import normalize_modalities


class ExtractionValidationError(ValueError):
    pass


EXTRACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "required_technologies": {"type": "array", "items": {"type": "string"}},
        "optional_technologies": {"type": "array", "items": {"type": "string"}},
        "salary": {"type": ["string", "null"]},
        "modality": {"type": "array", "items": {"type": "string", "enum": sorted(VALID_MODALITIES)}, "uniqueItems": True},
        "hybrid_info": {"type": ["string", "null"]},
    },
    "required": ["required_technologies", "optional_technologies", "salary", "modality", "hybrid_info"],
    "additionalProperties": False,
}

COMPANY_SCHEMA = {
    "type": "object",
    "properties": {"company": {"type": ["string", "null"]}},
    "required": ["company"],
    "additionalProperties": False,
}

MAX_COMPANY_LEN = 100
_UNKNOWN_COMPANIES = {UNSPECIFIED_COMPANY, "unknown", "n/a", "na", "none", "null", "not specified", "not informed",
                      "no informado", "sin empresa", "empresa", "company", "the company"}

_TECHNOLOGY_FIELDS = ("required_technologies", "optional_technologies")
_REQUIRED_FIELDS = (*_TECHNOLOGY_FIELDS, "salary", "modality", "hybrid_info")

EXTRACTION_PROMPT = """Analyze the following job offer and extract structured information.
Return only one valid JSON object with exactly these fields: required_technologies, optional_technologies, salary, modality, and hybrid_info.
Only include software, hardware, data or engineering technologies explicitly named in the offer text: programming languages, frameworks, libraries, databases, cloud platforms, operating systems and tools.
Never include benefits, perks, soft skills, academic degrees, disciplines or company-culture items.
Never add technologies that are merely implied or commonly associated with the role, and do not translate technology names: keep them as written in the offer.
If the offer does not clearly separate required from optional technologies, put every named technology in required_technologies and leave optional_technologies empty.
Both technology fields must be JSON arrays of non-empty strings; use an empty array when none are stated.
Salary must be a string or null. Modality must be a JSON array listing every work arrangement the offer allows,
using only REMOTE, HYBRID, and ON_SITE; a job may allow several at once (for example ["REMOTE", "HYBRID"]),
and the array must be empty when no arrangement is stated.
Hybrid_info must be a string or null: when the offer allows hybrid work, describe the concrete arrangement the offer itself states
(number of days per week in the office or remote, schedule, or the offer's own hybrid wording), in the offer's language.
Never invent details and never repeat or paraphrase these instructions; quote only arrangement details from the offer.
A fully remote offer is not hybrid, and neither is one that merely says hybrid without stating an arrangement: use null.
Use null when the offer is not hybrid or states no arrangement details.
Do not include markdown, explanations, nested objects, or any other fields.

Job Offer:
{markdown}"""


def build_extraction_prompt(title: str, markdown: str) -> str:
    return EXTRACTION_PROMPT.format(markdown=f"# {title} \n {markdown}")


_strip_code_fence = strip_code_fence


def validate_extraction_result(result: Any) -> dict[str, Any]:
    if not isinstance(result, dict):
        raise ExtractionValidationError("response must be a JSON object")
    missing = [field for field in _REQUIRED_FIELDS if field not in result]
    if missing:
        raise ExtractionValidationError(f"missing fields: {', '.join(missing)}")
    extra = [field for field in result if field not in _REQUIRED_FIELDS]
    if extra:
        raise ExtractionValidationError(f"unexpected fields: {', '.join(map(str, extra))}")
    for field in _TECHNOLOGY_FIELDS:
        values = result[field]
        if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
            raise ExtractionValidationError(f"{field} must be an array of non-empty strings")
    salary = result["salary"]
    if salary is not None and not isinstance(salary, str):
        raise ExtractionValidationError("salary must be a string or null")
    modality = result["modality"]
    if not isinstance(modality, list) or any(not isinstance(value, str) for value in modality):
        raise ExtractionValidationError("modality must be an array of REMOTE, HYBRID, or ON_SITE")
    if any(value.upper().strip() not in VALID_MODALITIES for value in modality):
        raise ExtractionValidationError("modality must be an array of REMOTE, HYBRID, or ON_SITE")
    result["modality"] = normalize_modalities(modality)
    hybrid_info = result["hybrid_info"]
    if hybrid_info is not None and not isinstance(hybrid_info, str):
        raise ExtractionValidationError("hybrid_info must be a string or null")
    if isinstance(hybrid_info, str):
        hybrid_info = hybrid_info.strip()
        if len(hybrid_info) > MAX_HYBRID_INFO_LEN:
            raise ExtractionValidationError(f"hybrid_info exceeds {MAX_HYBRID_INFO_LEN} characters")
        result["hybrid_info"] = hybrid_info or None
    return result


def parse_extraction_result(raw: str) -> dict[str, Any]:
    if not isinstance(raw, str) or not raw.strip():
        raise ExtractionValidationError("response is empty")
    try:
        result = json.loads(_strip_code_fence(raw.strip()))
    except (TypeError, json.JSONDecodeError) as ex:
        raise ExtractionValidationError(f"invalid JSON: {getattr(ex, 'msg', str(ex))}") from ex
    return validate_extraction_result(result)


def parse_company_result(raw: str) -> str | None:
    """Parses a company guess, returning None when no company could be determined."""
    if not isinstance(raw, str) or not raw.strip():
        raise ExtractionValidationError("response is empty")
    try:
        result = json.loads(_strip_code_fence(raw.strip()))
    except (TypeError, json.JSONDecodeError) as ex:
        raise ExtractionValidationError(f"invalid JSON: {getattr(ex, 'msg', str(ex))}") from ex
    if not isinstance(result, dict):
        raise ExtractionValidationError("response must be a JSON object")
    if "company" not in result:
        raise ExtractionValidationError("missing fields: company")
    company = result["company"]
    if company is not None and not isinstance(company, str):
        raise ExtractionValidationError("company must be a string or null")
    if company is None:
        return None
    company = company.strip()
    if not company or company.lower() in _UNKNOWN_COMPANIES:
        return None
    if len(company) > MAX_COMPANY_LEN:
        raise ExtractionValidationError(f"company exceeds {MAX_COMPANY_LEN} characters")
    return company


def _query_retry(query: Callable[[str], Any], prompt: str, parse: Callable[[str], Any],
                 max_attempts: int = 2, log=None) -> tuple[Any, Any]:
    attempts = max(1, max_attempts)
    for attempt in range(attempts):
        raw = query(prompt if attempt == 0 else f"{prompt}\n\nThe previous response was invalid. Return exactly one valid JSON object matching the requested structure.")
        if raw is None:
            return None, None
        try:
            if getattr(raw, "done_reason", None) == "length":
                raise ExtractionValidationError("response reached the output token limit")
            return parse(getattr(raw, "text", raw)), raw
        except ExtractionValidationError as ex:
            if attempt == attempts - 1:
                raise
            if log:
                log.warning("ai.structured_retry", attempt=attempt + 1, max_attempts=attempts, error=str(ex))
    return None, None


def query_and_parse(
    query: Callable[[str], Any], prompt: str, max_attempts: int = 2, log=None
) -> tuple[dict[str, Any] | None, Any]:
    return _query_retry(query, prompt, parse_extraction_result, max_attempts, log)


def query_company(
    query: Callable[[str], Any], prompt: str, max_attempts: int = 2, log=None
) -> tuple[str | None, Any]:
    return _query_retry(query, prompt, parse_company_result, max_attempts, log)
