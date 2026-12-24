from typing import Any

from commonlib.skill.skill_category import normalize_categories, normalize_category
from commonlib.skill.skill_names import split_skill_names


def _split_skills(value: Any) -> list[str]:
    if not isinstance(value, str):
        return []
    return split_skill_names(value)


def _category_names(raw: Any) -> list[str]:
    return normalize_categories(raw)


def _build_category_map(skill_catalog: list[dict]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for skill in skill_catalog:
        name = str(skill.get("name") or "").strip()
        if not name:
            continue
        result[name.lower()] = _category_names(skill.get("category"))
    return result


def aggregate_skill_demand(rows: list[dict], skill_catalog: list[dict], mode: str = "required",
                           category: str = "All", limit: int = 50) -> dict[str, Any]:
    safe_mode = mode if mode in ("required", "optional", "all") else "required"
    safe_limit = max(1, min(int(limit or 50), 200))
    category_map = _build_category_map(skill_catalog)
    counts: dict[str, dict[str, Any]] = {}
    for row in rows:
        row_id = (row.get("_src", ""), row.get("id"))
        names: list[str] = []
        if safe_mode in ("required", "all"):
            names += _split_skills(row.get("required_technologies"))
        if safe_mode in ("optional", "all"):
            names += _split_skills(row.get("optional_technologies"))
        seen: set[str] = set()
        for name in names:
            key = name.lower()
            if key in seen:
                continue
            seen.add(key)
            entry = counts.setdefault(key, {"name": name, "count": 0, "ids": set(), "category": category_map.get(key, [])})
            if row_id[1] is None or row_id not in entry["ids"]:
                if row_id[1] is not None:
                    entry["ids"].add(row_id)
                entry["count"] += 1
    requested = normalize_category(category)
    items = []
    for entry in counts.values():
        cats = entry["category"]
        if requested and requested != "All" and requested.lower() not in {cat.lower() for cat in cats}:
            continue
        items.append({"name": entry["name"], "count": entry["count"], "category": ", ".join(cats)})
    items.sort(key=lambda item: (-item["count"], item["name"].lower()))
    categories = sorted({cat for skill in skill_catalog for cat in _category_names(skill.get("category"))})
    return {"items": items[:safe_limit], "categories": ["All"] + categories}
