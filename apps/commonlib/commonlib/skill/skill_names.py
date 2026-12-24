"""Helpers to compare, clean and merge skill names without any fixed catalog."""

import re

MAX_SKILL_NAME_LEN = 255
MAX_SKILL_NAME_WORDS = 3
_EDGE_PUNCT = " \t\r\n,;:!?()[]{}\"'`"
_PLACEHOLDER_NAMES = {
    "etc", "etcetera", "n/a", "na", "n.a", "n a", "none", "null", "unknown",
    "other", "others", "varios", "varias", "misc", "miscellaneous",
    "more", "and more", "tbd", "todo", "sin especificar", "not specified",
    "later", "higher", "above", "newer", "older",
}
_SPLIT_AND_OR = re.compile(r"\s+(?:and|or)\s+", re.IGNORECASE)
_VERSION_LIKE = re.compile(r"^(?:v(?:ersion)?\.?\s*)?\d[\d.x+]*$", re.IGNORECASE)
_VERSION_RANGE = re.compile(r"^v(?:ersion)?\.?\s*\d[\d.x+\s-]*$", re.IGNORECASE)
_VERSION_PHRASE = re.compile(r"^(?:version|ver|v)\s*\d", re.IGNORECASE)


def clean_skill_name(value) -> str:
    """Collapse whitespace, trim edge punctuation and cap a skill name at the column length."""
    text = " ".join(str(value or "").split())
    if text.startswith(".") and re.match(r"\.[A-Za-z]", text):
        text = "." + text[1:].strip(_EDGE_PUNCT)
    else:
        text = text.strip(_EDGE_PUNCT)
    if text.endswith(".") and not re.search(r"[A-Za-z0-9]\.[A-Za-z0-9]", text):
        text = text.rstrip(".").rstrip()
    return text[:MAX_SKILL_NAME_LEN].strip()


def is_auto_registerable_skill_name(value) -> bool:
    """Automatic enrichment only stores short, real skill tokens (max 3 words)."""
    name = clean_skill_name(value)
    return is_valid_skill_name(name) and len(name.split()) <= MAX_SKILL_NAME_WORDS


def is_valid_skill_name(value) -> bool:
    """Reject empty, placeholder and punctuation-only skill names."""
    name = clean_skill_name(value)
    if not name:
        return False
    key = name.casefold().rstrip(".")
    if key in _PLACEHOLDER_NAMES:
        return False
    if not any(ch.isalnum() for ch in name):
        return False
    if _VERSION_LIKE.fullmatch(name):
        return False
    if _VERSION_PHRASE.match(name):
        return False
    return True


def _is_mnemonic_slash(token: str) -> bool:
    parts = [p for p in token.split("/") if p]
    return len(parts) > 1 and all(re.fullmatch(r"[A-Z0-9]{1,3}", p) for p in parts)


def _split_outside_commas(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            if depth > 0:
                depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def _expand_parens(token: str) -> list[str]:
    """Return token plus any parenthesized segments as separate candidates."""
    out: list[str] = []
    buf: list[str] = []
    depth = 0
    inner: list[str] = []
    for ch in token:
        if ch == "(":
            if depth == 0:
                out.append("".join(buf))
                buf = []
                inner = []
            else:
                inner.append(ch)
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
                if depth == 0:
                    out.extend(_split_outside_commas("".join(inner)))
                    inner = []
                else:
                    inner.append(ch)
            else:
                buf.append(ch)
        elif depth > 0:
            inner.append(ch)
        else:
            buf.append(ch)
    if depth > 0 and inner:
        out.extend(_split_outside_commas("".join(inner)))
    out.append("".join(buf))
    return [p for p in (s.strip() for s in out) if p]


def _split_composite(token: str) -> list[str]:
    parts: list[str] = []
    for expanded in _expand_parens(token):
        for piece in _SPLIT_AND_OR.split(expanded):
            piece = piece.strip()
            if not piece:
                continue
            if _VERSION_PHRASE.match(piece) or _VERSION_LIKE.fullmatch(piece) or _VERSION_RANGE.fullmatch(piece):
                continue
            if "/" in piece and not _is_mnemonic_slash(piece):
                parts.extend(p.strip() for p in piece.split("/") if p.strip())
            else:
                parts.append(piece)
    return parts


def split_skill_names(value) -> list[str]:
    """Parse skills into unique, cleaned names; splits commas (outside parens), paren groups, slash composites, and and/or."""
    if isinstance(value, (list, tuple, set)):
        items = list(value)
    elif isinstance(value, str):
        items = _split_outside_commas(value)
    else:
        return []
    names: list[str] = []
    seen: set[str] = set()
    for item in items:
        for part in _split_composite(str(item)):
            name = clean_skill_name(part)
            if not is_valid_skill_name(name):
                continue
            key = name.casefold()
            if key not in seen:
                seen.add(key)
                names.append(name)
    return names


def replace_skill_token(value, old_name: str, new_name: str) -> str | None:
    """Replace an exact comma-separated skill token; return None when nothing changed."""
    if not isinstance(value, str) or not value.strip():
        return None
    old_key = clean_skill_name(old_name).lower()
    old_raw = " ".join(str(old_name or "").split()).lower()
    if not old_key and not old_raw:
        return None
    tokens: list[str] = []
    changed = False
    for part in _split_outside_commas(value):
        token = part.strip()
        token_key = clean_skill_name(token).lower()
        if token.lower() == old_key or token.lower() == old_raw or token_key == old_key:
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
