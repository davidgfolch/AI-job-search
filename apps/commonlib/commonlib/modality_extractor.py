"""Deterministic modality extraction.

A job offer can allow more than one modality at once (``"remote or hybrid
collaboration"``), so the extractor returns every modality the text states
instead of collapsing them into a single value. It intentionally avoids LLMs
and zero-shot models: the result is reproducible and suitable for filter rules.
"""

from __future__ import annotations

import re

REMOTE = "REMOTE"
HYBRID = "HYBRID"
ON_SITE = "ON_SITE"

# Canonical order used for storage and for API responses.
MODALITIES = (REMOTE, HYBRID, ON_SITE)

_REMOTE_TERMS = ("teletrabajo", "remoto", "remote", "work from home", "desde casa", "work remotely")
_WORK_NOUNS = r"(?:jornada|trabajo|modalidad|puesto|empleo|vacante|oferta|contrato|posici[oó]n|plaza)"
_INTENSIFIERS = r"(?:totalmente|completamente|parcialmente)"
_FEMININE_REMOTE = r"remot[ao]s?"
_FEMININE_HYBRID = r"h[ií]brid[ao]s?"


def _work_noun_cue(adjective: str) -> re.Pattern[str]:
    """Match a feminine adjective only where the noun it qualifies names the job itself.

    Bare "remota" also appears in "operación remota" or "soporte de forma remota", and
    "híbrida" is a substring of "hibridación" and appears in "flota híbrida" or
    "arquitecturas híbridas": without a governing work noun those forms say nothing about
    the arrangement of the offer.
    """
    return re.compile(rf"\b{_WORK_NOUNS}\b\s*(?:de\s+|es\s+|[\:-;]\s*)?(?:trabajo\s+)?(?:{_INTENSIFIERS}\s+)?(?:100\s*%\s*)?{adjective}\b")


_REMOTE_FEMININE_PATTERNS = (
    re.compile(rf"\b100\s*%\s*{_FEMININE_REMOTE}\b"),
    _work_noun_cue(_FEMININE_REMOTE),
    re.compile(rf"\b{_INTENSIFIERS}\s+{_FEMININE_REMOTE}\b"),
)
_HYBRID_FEMININE_PATTERNS = (_work_noun_cue(_FEMININE_HYBRID),)
_HYBRID_TERMS = ("híbrido", "hibrido", "hybrid", "semi-presencial", "semipresencial", "semi presencial", "mixto")
_ONSITE_TERMS = ("presencial", "on-site", "onsite", "in office", "en oficina", "on site")
# Hybrid spellings that contain the on-site cue "presencial".
_SEMI_ONSITE_TERMS = ("semi-presencial", "semipresencial", "semi presencial")

_EXPLICIT_PATTERN = re.compile(
    r"modalidad(?:\s+de\s+(?:trabajo|empleo))?\s*[:\-]\s*([a-záéíóúüñ0-9 %()/.,-]+)",
    re.IGNORECASE,
)


def _cues(text: str) -> tuple[bool, bool, bool]:
    lowered = (text or "").casefold()
    hybrid = any(term.casefold() in lowered for term in _HYBRID_TERMS) or any(pattern.search(lowered) for pattern in _HYBRID_FEMININE_PATTERNS)
    remote = any(term.casefold() in lowered for term in _REMOTE_TERMS) or any(pattern.search(lowered) for pattern in _REMOTE_FEMININE_PATTERNS)
    # "semipresencial" means hybrid, not on-site: drop those spellings before
    # looking for the on-site cue they contain.
    onsite_text = lowered
    for term in _SEMI_ONSITE_TERMS:
        onsite_text = onsite_text.replace(term, " ")
    onsite = any(term.casefold() in onsite_text for term in _ONSITE_TERMS)
    return remote, hybrid, onsite


def _flags_to_modalities(remote: bool, hybrid: bool, onsite: bool) -> list[str]:
    found = {name for name, flag in zip(MODALITIES, (remote, hybrid, onsite), strict=True) if flag}
    return [name for name in MODALITIES if name in found]


def extract_modalities(title: str = "", location: str = "", markdown: str = "") -> list[str]:
    """Return every modality the offer states, in canonical order.

    An empty list means the modality could not be determined; callers should
    store ``NULL`` and let filter rules treat it as unknown.
    """
    text = "\n".join(str(part or "") for part in (title, location, markdown))
    if match := _EXPLICIT_PATTERN.search(text):
        explicit = _flags_to_modalities(*_cues(match.group(1)))
        if explicit:
            return explicit
    title_cues = _cues(str(title or ""))
    if title_cues[0]:
        # A remote claim in the title is authoritative: offers titled "100% remoto" are
        # routinely diluted by a token "modelo híbrido" sentence in the description.
        return _flags_to_modalities(*title_cues)
    return _flags_to_modalities(*_cues(text))


def normalize_modalities(value: object) -> list[str]:
    """Normalize a DB string, an API list, or a single value into MODALITIES order.

    Accepts ``"REMOTE,HYBRID"``, ``["hybrid", "REMOTE"]`` or ``None``; unknown
    values are dropped and duplicates removed.
    """
    if value is None:
        return []
    if isinstance(value, str):
        parts: list[object] = [value]
    elif isinstance(value, (list, tuple, set, frozenset)):
        parts = list(value)
    else:
        parts = [value]
    found: set[str] = set()
    for part in parts:
        for token in str(part).split(","):
            token = token.strip().upper()
            if token in MODALITIES:
                found.add(token)
    return [name for name in MODALITIES if name in found]


def modalities_to_db(value: object) -> str | None:
    """Format modalities as the comma-separated MySQL SET value, ``None`` when empty."""
    return ",".join(normalize_modalities(value)) or None
