import re

_TRAILING_PUNCT = ".,;:!?\"'`*"
_IGNORED = frozenset({"other", "uncategorized", "none", "n/a"})
_PLURALS = {
    "tools": "Tool",
    "frameworks": "Framework",
    "libraries": "Library",
    "databases": "Database",
    "platforms": "Platform",
    "methodologies": "Methodology",
    "others": "Other",
    "languages": "Programming Language",
}


def normalize_category(value: str) -> str:
    """Strip parser artifacts and singularize known plurals without imposing a fixed taxonomy."""
    text = re.sub(r"^\s*[-*#]*\s*category\s*:\s*", "", str(value or ""), flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip().strip(_TRAILING_PUNCT).strip()
    if not text or text.lower() in _IGNORED:
        return ""
    return _PLURALS.get(text.lower()) or text[0].upper() + text[1:]


def normalize_categories(raw) -> list[str]:
    """Split a free-text category field into unique normalized labels, in original order."""
    names: list[str] = []
    seen: set[str] = set()
    for part in str(raw or "").split(","):
        name = normalize_category(part)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return names
