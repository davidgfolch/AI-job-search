from typing import List, Optional, Dict, Any, Tuple

BOOLEAN_FILTER_KEYS = [
    'flagged', 'like', 'ignored', 'seen', 'applied', 'discarded', 'closed',
    'interview_rh', 'interview', 'interview_tech', 'interview_technical_test',
    'interview_technical_test_done', 'ai_enriched', 'easy_apply', 'duplicated'
]

BASE_PENDING_CONDITION = "(ai_enriched IS NULL OR NOT ai_enriched) AND (ai_enrich_error IS NULL OR ai_enrich_error = '') AND NOT (ignored OR discarded OR closed)"


# Reusable filter condition generators
def _col(name: str, alias: str) -> str:
    return f"{alias}.{name}" if alias else f"`{name}`" if "." not in name else name


def get_search_conditions(search_term_provider: str, alias: str = "") -> str:
    """
    Returns SQL condition for search.
    Args:
        search_term_provider: SQL snippet that provides the search term
        alias: Table alias for columns (e.g. 'j')
    """
    t = f"{alias}.title" if alias else "title"
    c = f"{alias}.company" if alias else "company"
    return f"({t} LIKE {search_term_provider} OR {c} LIKE {search_term_provider})"


def get_days_old_condition(days_provider: str, alias: str = "") -> str:
    # Compared directly against the DATE_SUB bound, not DATE(created): wrapping the
    # column in a function makes the predicate non-sargable and rules out index use.
    col = f"{alias}.created" if alias else "created"
    return f"{col} >= DATE_SUB(CURDATE(), INTERVAL {days_provider} DAY)"


def get_salary_condition(salary_provider: str, alias: str = "") -> str:
    col = f"{alias}.salary" if alias else "salary"
    return f"({salary_provider} IS NOT NULL AND {col} RLIKE {salary_provider})"


def get_boolean_condition(field_name: str, value_provider: str, alias: str = "") -> str:
    """
    Args:
        field_name: Column name
        value_provider: SQL snippet providing the value
        alias: Table alias
    """
    if alias:
        return f"{alias}.`{field_name}` = {value_provider}"
    return f"`{field_name}` = {value_provider}"


def get_modality_condition(modality_values: List[str], alias: str = "") -> str:
    """
    Returns SQL condition for modality filter.

    The column is a MySQL SET, so membership is tested with FIND_IN_SET rather
    than IN (``IN`` compares the whole comma-separated value).

    Args:
        modality_values: List of modality values (e.g., ['REMOTE', 'HYBRID', 'NULL'])
        alias: Table alias
    """
    col = f"{alias}.modality" if alias else "modality"
    actual_values = [v for v in modality_values if v != "NULL"]
    conditions = [f"FIND_IN_SET(%s, {col})" for _ in actual_values]
    if "NULL" in modality_values:
        conditions.append(f"{col} IS NULL")
    if len(conditions) == 1:
        return conditions[0]
    return f"({' OR '.join(conditions)})"


def _append_status_conditions(where: List[str], status: str, positive: bool) -> None:
    for s in status.split(","):
        field = s.strip()
        if field == "duplicated":
            where.append("duplicated_id IS NOT NULL" if positive else "duplicated_id IS NULL")
        else:
            where.append(f"`{field}` = {1 if positive else 0}")


def build_jobs_where_clause(
    search: Optional[str],
    status: Optional[str],
    not_status: Optional[str],
    days_old: Optional[int],
    salary: Optional[str],
    sql_filter: Optional[str],
    boolean_filters: Dict[str, Optional[bool]],
    ids: Optional[List[int]] = None,
    created_after: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    modality: Optional[List[str]] = None,
) -> Tuple[List[str], List[Any]]:
    where = []
    params = []
    if search:
        where.append(get_search_conditions("%s"))
        params.extend([f"%{search}%", f"%{search}%"])
    if status:
        _append_status_conditions(where, status, positive=True)
    if not_status:
        _append_status_conditions(where, not_status, positive=False)
    if days_old:
        where.append(get_days_old_condition("%s"))
        params.append(days_old)
    if salary:
        where.append(get_salary_condition("%s"))
        params.extend([salary, salary])
    if sql_filter:
        where.append(f"({sql_filter})")
    if modality:
        where.append(get_modality_condition(modality))
        params.extend([v for v in modality if v != "NULL"])
    if boolean_filters:
        for field_name, field_value in boolean_filters.items():
            if field_value is not None:
                if field_name == "duplicated":
                    where.append("duplicated_id IS NOT NULL" if field_value else "duplicated_id IS NULL")
                else:
                    where.append(get_boolean_condition(field_name, str(1 if field_value else 0)))
    if ids:
        placeholders = ", ".join(["%s"] * len(ids))
        where.append(f"id IN ({placeholders})")
        params.extend(ids)
    if created_after:
        where.append("created > %s")
        params.append(created_after)
    if start_date:
        where.append("created >= %s")
        params.append(start_date)
    if end_date:
        where.append("created < DATE_ADD(DATE(%s), INTERVAL 1 DAY)")
        params.append(end_date)
    if len(where) == 0:
        where.append("1=1")
    return where, params


def parse_job_order(order: Optional[str]) -> Tuple[str, str]:
    allowed_sort_columns = [
        "created", "modified", "salary", "title", "company", "cv_match_percentage"
    ]
    sort_col, sort_dir = "created", "desc"
    if order:
        parts = order.split()
        if len(parts) >= 1 and parts[0] in allowed_sort_columns:
            sort_col = parts[0]
        if len(parts) >= 2 and parts[1].lower() in ["asc", "desc"]:
            sort_dir = parts[1].lower()
    return sort_col, sort_dir


def _strip_status(value: Optional[str]) -> Optional[str]:
    if not value:
        return value
    kept = [s.strip() for s in value.split(',') if s.strip() and s.strip() != 'ai_enriched']
    return ','.join(kept) if kept else None


def strip_ai_enriched(filters: Dict[str, Any]) -> Dict[str, Any]:
    """Returns a copy of the config filters without any ai_enriched condition.

    The enrichment worker must ignore the ai_enriched flag because it is the
    component that sets it; keeping it would select already-enriched jobs.
    """
    clean = dict(filters or {})
    clean.pop('ai_enriched', None)
    if isinstance(clean.get('boolean_filters'), dict):
        boolean_filters = dict(clean['boolean_filters'])
        boolean_filters.pop('ai_enriched', None)
        clean['boolean_filters'] = boolean_filters
    for key in ('status', 'not_status'):
        if key in clean:
            stripped = _strip_status(clean[key])
            if stripped:
                clean[key] = stripped
            else:
                clean.pop(key, None)
    return clean
