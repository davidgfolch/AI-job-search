import ast
from typing import Set


def build_skill_context(rows, skill_name: str) -> str:
    """
    Builds context for a skill from job rows (required, optional technologies, title, text).
    Returns a comma-separated string of unique co-occurring technologies plus short job snippets.
    """
    co_occurring: Set[str] = set()

    for row in rows or []:
        for tech_str in row[:2]:
            if not tech_str:
                continue
            try:
                stripped = str(tech_str).strip()
                if stripped.startswith("[") and stripped.endswith("]"):
                    techs = ast.literal_eval(stripped)
                    if isinstance(techs, list):
                        for tech in techs:
                            if isinstance(tech, str):
                                co_occurring.add(tech.strip())
                        continue
            except (ValueError, SyntaxError):
                pass
            for tech in str(tech_str).split(","):
                cleaned = tech.strip()
                if cleaned:
                    co_occurring.add(cleaned)

    lower_skill = skill_name.lower()
    final_techs = sorted(tech for tech in co_occurring if tech.lower() != lower_skill)
    techs = ", ".join(final_techs[:30])
    return ", ".join(filter(None, [techs, _job_snippets(rows)]))


def _job_snippets(rows, max_snippets: int = 3, max_chars: int = 200) -> str:
    """Short job-title/sentence snippets so the model sees real usage, capped to stay small."""
    snippets: list[str] = []
    for row in rows or []:
        if len(snippets) >= max_snippets:
            break
        if len(row) < 4:
            continue
        title = " ".join(str(row[2] or "").split())
        text = " ".join(str(row[3] or "").split())
        snippet = " — ".join(filter(None, [title, text]))
        if snippet:
            snippets.append(snippet[:max_chars])
    return "Job context: " + " | ".join(snippets) if snippets else ""
