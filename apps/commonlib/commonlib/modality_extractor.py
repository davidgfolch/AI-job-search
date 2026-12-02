"""Deterministic modality extraction.

A job offer can allow more than one modality at once (``"remote or hybrid
collaboration"``), so the extractor returns every modality the text states
instead of collapsing them into a single value. It intentionally avoids LLMs
and zero-shot models: the result is reproducible and suitable for filter rules.

Two rules keep one arrangement from being stored as several:

* the source's own summary line (``Híbrido, Jornada completa``) states the
  arrangement, so it wins over the description printed below it;
* a description of how a hybrid split works (``2 días en oficina y 3 días de
  teletrabajo``) describes one arrangement, not two modalities.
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

# The sources print their own summary line first ("Híbrido, Jornada completa",
# "47K €/yr - 55K €/yr, En remoto, Jornada completa"). That line states the
# arrangement of the offer, so the description below it must not add a modality.
_SUMMARY_LINE_MAX = 120
_CONTRACT_TERMS = re.compile(r"\b(?:jornada\s+(?:completa|parcial|reducida)|full[\s-]?time|part[\s-]?time)\b", re.I)
_SEGMENTS = re.compile(r"(?<=[.!?;])\s+|\n+")
# A description that offers the arrangements as alternatives states more than one modality.
_ALTERNATIVE_CUES = re.compile(r"\b(?:opci[oó]n|posible|posibilidad|o|or|either|also|tambi[eé]n|adem[aá]s)\b", re.I)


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


def _summary_line_cues(markdown: str) -> tuple[bool, bool, bool] | None:
    """Cues of the offer's own summary line, or None when the first line is not one."""
    first = next((line.strip() for line in str(markdown or "").splitlines() if line.strip()), "")
    if not first or len(first) > _SUMMARY_LINE_MAX or first.startswith("#") or not _CONTRACT_TERMS.search(first):
        return None
    cues = _cues(first)
    return cues if any(cues) else None


def _arrangement_cues(text: str) -> tuple[bool, bool, bool]:
    """Cues with a hybrid-split description read as the single arrangement it describes.

    An offer that is hybrid normally explains the split ("El modelo híbrido combina 4 días
    en oficina y 1 día de teletrabajo"). Counting both sides of that explanation stored
    several modalities for one arrangement, so a segment stating a hybrid cue together with an
    office or remote element collapses to HYBRID. A segment that presents the arrangements as
    alternatives ("híbrido con opción en remoto") is not a split description and keeps both.
    """
    remote = hybrid = onsite = False
    for segment in _SEGMENTS.split(str(text or "")):
        segment_remote, segment_hybrid, segment_onsite = _cues(segment)
        if segment_hybrid and (segment_remote or segment_onsite) and not _ALTERNATIVE_CUES.search(segment):
            hybrid = True
            continue
        remote = remote or segment_remote
        hybrid = hybrid or segment_hybrid
        onsite = onsite or segment_onsite
    return remote, hybrid, onsite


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
    summary = _summary_line_cues(markdown)
    if summary:
        return _flags_to_modalities(*summary)
    title_cues = _cues(str(title or ""))
    if title_cues[0]:
        # A remote claim in the title is authoritative: offers titled "100% remoto" are
        # routinely diluted by a token "modelo híbrido" sentence in the description.
        return _flags_to_modalities(*title_cues)
    return _flags_to_modalities(*_arrangement_cues(text))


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
    """Format modalities as the comma-separated MySQL SET value, ``None`` when empty"""
    return ",".join(normalize_modalities(value)) or None
