"""LLM prompt and parser for duplicate skill names (aliases), with no hardcoded aliases."""
import json

from commonlib.json_helpers import strip_code_fence


def build_duplicate_messages(names: list[str], pending: list[str] | None = None) -> list[dict]:
    """Ask the model to map duplicate skill names to the canonical name from the same list."""
    system = (
        "You detect duplicate technical skill names in a catalog.\n"
        "Two names are duplicates when they refer to the same technology, for example an abbreviation and its expanded form, "
        "or the same product with and without its vendor prefix. Compare only the given names; never invent names.\n"
        "Choose the most established, complete official name as the canonical name. "
        "When a new skill duplicates a known skill, keep the known skill as canonical.\n"
        "Return ONLY a valid JSON object that maps each duplicate alias to its canonical name, using names exactly as listed. "
        "Return {} when there are no duplicates."
    )
    user = f"Skill names:\n{json.dumps(list(names), ensure_ascii=False)}"
    if pending:
        user += f"\n\nNew skills to check:\n{json.dumps(list(pending), ensure_ascii=False)}"
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def parse_duplicate_pairs(raw, names: list[str], pending: list[str] | None = None) -> list[tuple[str, str]]:
    """Validate the model answer into `(alias, canonical)` pairs of existing names.

    Only pairs involving a pending skill are kept; when the model picks a pending name as
    canonical for an existing skill, the pair is reversed so the existing name stays canonical.
    """
    if not isinstance(raw, str) or not raw.strip():
        return []
    try:
        data = json.loads(strip_code_fence(raw.strip()))
    except (ValueError, TypeError):
        return []
    if isinstance(data, list):
        items = [(item.get("alias"), item.get("canonical")) for item in data if isinstance(item, dict)]
    elif isinstance(data, dict):
        items = list(data.items())
    else:
        return []
    lookup = {str(name).strip().lower(): str(name).strip() for name in names}
    pending_keys = {str(name).strip().lower() for name in (pending or [])}
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for raw_alias, raw_canonical in items:
        alias = lookup.get(str(raw_alias).strip().lower())
        canonical = lookup.get(str(raw_canonical).strip().lower())
        if not alias or not canonical or alias.lower() == canonical.lower():
            continue
        alias_key, canonical_key = alias.lower(), canonical.lower()
        if pending_keys:
            if alias_key not in pending_keys and canonical_key not in pending_keys:
                continue
            if canonical_key in pending_keys and alias_key not in pending_keys:
                alias, canonical = canonical, alias
                alias_key, canonical_key = canonical_key, alias_key
        if (alias_key, canonical_key) in seen:
            continue
        seen.add((alias_key, canonical_key))
        pairs.append((alias, canonical))
    return pairs
