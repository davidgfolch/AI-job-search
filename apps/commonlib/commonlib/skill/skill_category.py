import re

_TRAILING_PUNCT = ".,;:!?\"'`*[]"
_IGNORED = frozenset({"other", "uncategorized", "none", "n/a"})
MAX_CATEGORY_LABELS = 4


def normalize_category(value: str) -> str:
    """Strip parser artifacts and singularize a generic plural, without a fixed taxonomy."""
    text = re.sub(r"^\s*[-*#]*\s*category\s*:\s*", "", str(value or ""), flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text).strip().lstrip("[").strip().strip(_TRAILING_PUNCT).strip()
    if not text or text.lower() in _IGNORED:
        return ""
    capitalized = " ".join(word[0].upper() + word[1:] if word.islower() else word for word in text.split(" "))
    singular = _singularize(capitalized)
    return "" if singular.lower() in _IGNORED else singular


def _singularize(label: str) -> str:
    """Generic English plural cleanup on the last word; unknown names stay unchanged."""
    words = label.split(" ")
    last = words[-1]
    lower = last.lower()
    if len(last) <= 3 or not lower.endswith("s") or lower.endswith(("ss", "us")):
        return label
    if last[:-1].isupper() and last.endswith("s"):
        words[-1] = last[:-1]
    elif any(char.isupper() for char in last[1:]):
        return label
    elif lower.endswith("ies") and len(last) > 3:
        words[-1] = last[:-3] + "y"
    else:
        words[-1] = last[:-1]
    return " ".join(words)


def normalize_categories(raw, max_labels: int | None = None) -> list[str]:
    """Split a free-text category field into unique normalized labels, in original order."""
    names: list[str] = []
    seen: set[str] = set()
    for part in str(raw or "").replace(";", ",").replace("\n", ",").split(","):
        if max_labels is not None and len(names) >= max_labels:
            break
        name = normalize_category(part)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return names
