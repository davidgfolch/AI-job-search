from commonlib.skill.skill_category_review import build_category_review_messages, parse_category_review


def test_build_category_review_messages_includes_bounded_fields():
    messages = build_category_review_messages("Acp", "Library", "D" * 1000, "C" * 800, "Tool, Library")
    system, user = messages[0]["content"], messages[1]["content"]
    assert "MAY add a new short, generic label" in system
    assert "Tool, Library" in system
    assert "Current categories: Library" in user
    assert "D" * 700 in user and "D" * 701 not in user
    assert "C" * 500 in user and "C" * 501 not in user


def test_parse_category_review_takes_first_line_and_normalizes():
    raw = "\nTools, Libraries, Cloud, Security, AI\nsecond line"
    assert parse_category_review(raw) == "Tool, Library, Cloud, Security"


def test_parse_category_review_rejects_empty_and_ignored():
    assert parse_category_review("") == ""
    assert parse_category_review("Other") == ""
