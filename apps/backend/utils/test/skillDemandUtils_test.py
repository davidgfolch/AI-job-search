import pytest

from utils.skillDemandUtils import aggregate_skill_demand


CATALOG = [
    {"name": "Python", "category": "Backend, Data"},
    {"name": "React", "category": "Frontend"},
]


@pytest.mark.parametrize("mode, expected", [
    ("required", {"Python": 2, "SQL": 1, "React": 1}),
    ("optional", {"Docker": 1, "Python": 1, "SQL": 1}),
    ("all", {"Python": 2, "SQL": 2, "React": 1, "Docker": 1}),
])
def test_aggregate_skill_demand_counts_selected_fields(mode, expected):
    rows = [
        {"_src": "job", "id": 1, "required_technologies": "Python, Python, SQL", "optional_technologies": "Docker"},
        {"_src": "snap", "id": 1, "required_technologies": "python, React", "optional_technologies": "Python"},
        {"_src": "snap", "id": 2, "required_technologies": None, "optional_technologies": "SQL"},
    ]
    result = aggregate_skill_demand(rows, CATALOG, mode=mode)
    assert {item["name"]: item["count"] for item in result["items"]} == expected


def test_aggregate_skill_demand_filters_category_and_lists_categories():
    rows = [{"_src": "job", "id": 1, "required_technologies": "React, Python, Unknown", "optional_technologies": ""}]
    result = aggregate_skill_demand(rows, CATALOG, category="Backend")
    assert [item["name"] for item in result["items"]] == ["Python"]
    assert result["categories"] == ["All", "Backend", "Data", "Frontend"]


@pytest.mark.parametrize("limit, expected", [(-5, 1), (1, 1), (500, 2), (None, 2)])
def test_aggregate_skill_demand_clamps_limit(limit, expected):
    rows = [{"_src": "job", "id": 1, "required_technologies": "Python, SQL", "optional_technologies": ""}]
    assert len(aggregate_skill_demand(rows, [], limit=limit)["items"]) == expected


def test_aggregate_skill_demand_counts_each_source_id_once():
    rows = [
        {"_src": "job", "id": 1, "required_technologies": "Python, python"},
        {"_src": "snap", "id": 1, "required_technologies": "Python"},
    ]
    assert aggregate_skill_demand(rows, [])["items"] == [{"name": "Python", "count": 2, "category": ""}]


def test_aggregate_skill_demand_normalizes_category_drift():
    catalog = [{"name": "Python", "category": "Tools. ,Frameworks, Category: Tools"}]
    rows = [{"_src": "job", "id": 1, "required_technologies": "Python"}]
    result = aggregate_skill_demand(rows, catalog, category="tools")
    assert result["items"] == [{"name": "Python", "count": 1, "category": "Tool, Framework"}]
    assert result["categories"] == ["All", "Framework", "Tool"]


def test_aggregate_skill_demand_ignores_nan_values():
    rows = [{"_src": "job", "id": 1, "required_technologies": float("nan"), "optional_technologies": float("nan")}]
    result = aggregate_skill_demand(rows, [], mode="all")
    assert result["items"] == []


def test_aggregate_skill_demand_splits_parenthesized_skills():
    rows = [{"_src": "job", "id": 1, "required_technologies": "Make (Integromat), C# (.NET), Java (v.11- 21+)", "optional_technologies": ""}]
    result = aggregate_skill_demand(rows, [], mode="required")
    assert {item["name"] for item in result["items"]} == {"Make", "Integromat", "C#", ".NET", "Java"}


def test_aggregate_skill_demand_ignores_other_and_uncategorized():
    catalog = [{"name": "Python", "category": "Other, Uncategorized"}]
    rows = [{"_src": "job", "id": 1, "required_technologies": "Python"}]
    result = aggregate_skill_demand(rows, catalog)
    assert result["items"] == [{"name": "Python", "count": 1, "category": ""}]
    assert result["categories"] == ["All"]

