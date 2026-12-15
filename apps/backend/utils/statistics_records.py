"""Helpers to turn statistics DataFrames into JSON-safe response records."""
import math
from typing import Any, Dict, List

import pandas as pd


def _safe_value(value: Any) -> Any:
    """Replace NaN/Infinity and pandas NA with None so the JSON encoder accepts the value."""
    if value is None or value is pd.NA:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return value


def to_records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Return DataFrame rows as dicts with JSON-compliant values (no NaN/Infinity)."""
    if df is None or df.empty:
        return []
    return [{key: _safe_value(value) for key, value in row.items()} for row in df.to_dict(orient="records")]
