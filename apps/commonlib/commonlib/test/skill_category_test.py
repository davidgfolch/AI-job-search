import pytest

from commonlib.skill_category import normalize_categories, normalize_category


@pytest.mark.parametrize("raw, expected", [
    ("  backend  ", "Backend"),
    ("Category: Framework", "Framework"),
    ("**Tool**", "Tool"),
    ("Tools.", "Tool"),
    ("languages", "Programming Language"),
    ("CI/CD", "CI/CD"),
    ("AI", "AI"),
    ("Other", ""),
    ("Uncategorized", ""),
    ("", ""),
    (None, ""),
])
def test_normalize_category(raw, expected):
    assert normalize_category(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("Tools,Frameworks, Libraries.", ["Tool", "Framework", "Library"]),
    ("Category: Tools, Platforms, Architecture, Cloud, Architecture, Soft Skills.",
     ["Tool", "Platform", "Architecture", "Cloud", "Soft Skills"]),
    ("Tool, Tools, tool", ["Tool"]),
    ("Other, Uncategorized, Tool", ["Tool"]),
    (None, []),
])
def test_normalize_categories(raw, expected):
    assert normalize_categories(raw) == expected
