import json

import pandas as pd

from utils.statistics_records import to_records


def test_to_records_returns_plain_rows():
    df = pd.DataFrame({"source": ["Linkedin"], "total": [3]})

    assert to_records(df) == [{"source": "Linkedin", "total": 3}]


def test_to_records_replaces_nan_and_infinity_with_none():
    df = pd.DataFrame({"source": [float("nan"), "Indeed"], "total": [1.0, float("inf")]})

    assert to_records(df) == [
        {"source": None, "total": 1.0},
        {"source": "Indeed", "total": None},
    ]


def test_to_records_output_is_json_compliant():
    df = pd.DataFrame({"source": [float("nan")], "total": [2.0]})

    assert json.dumps(to_records(df)) == '[{"source": null, "total": 2.0}]'


def test_to_records_empty_dataframe_returns_empty_list():
    assert to_records(pd.DataFrame()) == []
    assert to_records(None) == []


def test_to_records_replaces_pandas_na():
    df = pd.DataFrame({"source": pd.array(["Linkedin", None], dtype="string"), "total": [1, 2]})

    result = to_records(df)

    assert result[1]["source"] is None


def test_to_records_keeps_zero_values():
    df = pd.DataFrame({"source": ["Linkedin"], "total": [0]})

    result = to_records(df)

    assert result[0]["total"] == 0
