import pytest

from commonlib.skill.skill_category import normalize_categories, normalize_category


@pytest.mark.parametrize("raw, expected", [
    ("  backend  ", "Backend"),
    ("Category: Framework", "Framework"),
    ("**Tool**", "Tool"),
    ("Tools.", "Tool"),
    ("languages", "Language"),
    ("cloud platforms", "Cloud Platform"),
    ("[Library]", "Library"),
    ("Technologies", "Technology"),
    ("authentication", "Authentication"),
    ("Others", ""),
    ("CI/CD", "CI/CD"),
    ("AI", "AI"),
    ("APIs", "API"),
    ("Databases", "Database"),
    ("Libraries", "Library"),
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
     ["Tool", "Platform", "Architecture", "Cloud", "Soft Skill"]),
    ("Tool, Tools, tool", ["Tool"]),
    ("Other, Uncategorized, Tool", ["Tool"]),
    ("[Library], Cloud; Tool", ["Library", "Cloud", "Tool"]),
    (None, []),
])
def test_normalize_categories(raw, expected):
    assert normalize_categories(raw) == expected


def test_normalize_categories_can_cap_label_count():
    raw = "Tool, Library, Cloud, Security, AI, Data"
    assert normalize_categories(raw, max_labels=4) == ["Tool", "Library", "Cloud", "Security"]
