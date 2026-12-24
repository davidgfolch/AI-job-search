from commonlib.skill.skill_category import MAX_CATEGORY_LABELS, normalize_categories

MAX_LABELS = MAX_CATEGORY_LABELS
MAX_DESCRIPTION_CHARS = 700
MAX_CONTEXT_CHARS = 500


def build_category_review_messages(name: str, current: str, description: str, context: str, vocabulary: str) -> list[dict]:
    """Prompt for the LLM to review and normalize one skill's category labels."""
    system = (
        "You are an expert technical recruiter and software engineer.\n"
        "Assign one to three short category labels to a technical skill.\n"
        "Rules:\n"
        "- Output ONLY the labels, comma-separated, most important first.\n"
        f"- Reuse labels from this vocabulary when they fit: [{vocabulary}]\n"
        "- You MAY add a new short, generic label when none fits.\n"
        "- Use singular names (Tool, not Tools).\n"
        "- Only include a label when the description or context clearly supports it.\n"
        "- A skill can have several types (for example a cloud library is 'Library, Cloud, Tool').\n"
        "- Never output 'Other' or 'Uncategorized'."
    )
    parts = [f"Skill: {name}"]
    if current:
        parts.append(f"Current categories: {current}")
    if description:
        parts.append(f"Description: {str(description)[:MAX_DESCRIPTION_CHARS]}")
    if context:
        parts.append(f"Context: {str(context)[:MAX_CONTEXT_CHARS]}")
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "\n".join(parts)},
    ]


def parse_category_review(raw: str, max_labels: int = MAX_LABELS) -> str:
    """Take the first non-empty response line and normalize its labels."""
    if not raw:
        return ""
    for line in str(raw).strip().splitlines():
        if line.strip():
            labels = normalize_categories(line, max_labels=max_labels)
            return ", ".join(labels)
    return ""
