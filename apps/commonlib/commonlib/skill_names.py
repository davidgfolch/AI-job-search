"""Helpers to compare, clean and merge skill names without any fixed catalog."""

MAX_SKILL_NAME_LEN = 255


def clean_skill_name(value) -> str:
    """Collapse whitespace and cap a skill name at the column length."""
    text = " ".join(str(value or "").split())
    return text[:MAX_SKILL_NAME_LEN]


def split_skill_names(value) -> list[str]:
    """Parse a comma-separated string or a list into unique non-empty skill names."""
    if isinstance(value, (list, tuple, set)):
        items = value
    elif isinstance(value, str):
        items = value.split(",")
    else:
        return []
    names: list[str] = []
    seen: set[str] = set()
    for item in items:
        name = clean_skill_name(item)
        if name and name.lower() not in seen:
            seen.add(name.lower())
            names.append(name)
    return names


def parse_search_keywords(raw) -> list[str]:
    """Split the business job search setting into unique keywords."""
    keywords: list[str] = []
    seen: set[str] = set()
    for part in str(raw or "").split(","):
        keyword = " ".join(part.split())
        if keyword and keyword.lower() not in seen:
            seen.add(keyword.lower())
            keywords.append(keyword)
    return keywords


def replace_skill_token(value, old_name: str, new_name: str) -> str | None:
    """Replace an exact comma-separated skill token; return None when nothing changed."""
    if not isinstance(value, str) or not value.strip():
        return None
    old_key = clean_skill_name(old_name).lower()
    if not old_key:
        return None
    tokens: list[str] = []
    changed = False
    for part in value.split(","):
        token = part.strip()
        if token.lower() == old_key:
            token = new_name
            changed = True
        tokens.append(token)
    if not changed:
        return None
    result: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        key = token.lower()
        if token and key not in seen:
            seen.add(key)
            result.append(token)
    return ", ".join(result)
