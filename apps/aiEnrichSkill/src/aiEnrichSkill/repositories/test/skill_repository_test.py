from unittest.mock import MagicMock, patch

import pytest

from ..skill_repository import PENDING_LEARNING_PATH_QUERY, UPDATE_LEARNING_PATH_QUERY, SkillRepository

@pytest.mark.parametrize("rows, empty_only, expected_query", [
    ([("Fix Protocol",)], False, "enrich_requested = 1"),
    (None, True, "description IS NULL OR description = ''"),
])
def test_fetch_pending_skill_names(rows, empty_only, expected_query):
    mysql = MagicMock()
    mysql.fetchAll.return_value = rows
    assert SkillRepository(mysql).fetch_pending_skill_names(10, empty_description_only=empty_only) == [row[0] for row in rows or []]
    query, params = mysql.fetchAll.call_args[0]
    assert expected_query in query
    assert "ai_enriched = 0 OR ai_enriched IS NULL" in query
    assert "verified = 1" in query
    assert "verified = 0" not in query
    assert "ORDER BY enrich_requested DESC, modified DESC" in query
    assert params == (10,)

def test_fetch_pending_learning_path_names_uses_empty_only_query():
    mysql = MagicMock()
    mysql.fetchAll.return_value = [("Python",), ("Docker",)]
    repository = SkillRepository(mysql)
    assert repository.fetch_pending_learning_path_names(2) == ["Python", "Docker"]
    args = mysql.fetchAll.call_args[0]
    assert args[0] == PENDING_LEARNING_PATH_QUERY
    assert args[1] == (2,)
    assert "ai_enriched = 1" in PENDING_LEARNING_PATH_QUERY
    assert "JSON_LENGTH(learning_path) = 0" in PENDING_LEARNING_PATH_QUERY
    assert "ORDER BY disabled ASC, name ASC" in PENDING_LEARNING_PATH_QUERY

def test_has_requested_and_pending_enrichment():
    mysql = MagicMock()
    mysql.fetchAll.side_effect = [[("React",)], [], [("Python",)], [], [("NewSkill",)], []]
    repository = SkillRepository(mysql)
    assert repository.has_requested_enrichment() is True
    assert repository.has_requested_enrichment() is False
    assert "enrich_requested = 1" in mysql.fetchAll.call_args[0][0]
    assert repository.has_pending_enrichment() is True
    assert repository.has_pending_enrichment() is False
    query = mysql.fetchAll.call_args[0][0]
    assert "ai_enriched = 0 OR ai_enriched IS NULL" in query
    assert "verified = 1" in query
    assert "description IS NULL OR description = ''" in query
    assert repository.has_unverified_skills() is True
    assert repository.has_unverified_skills() is False
    assert "COALESCE(verified,0) = 0" in mysql.fetchAll.call_args[0][0]
    mysql.fetchAll.side_effect = None
    mysql.fetchAll.return_value = [("Eclipse RCP",)]
    assert repository.fetch_requested_skill_names(5) == ["Eclipse RCP"]

def test_fetch_all_requested_skill_names_skips_ordering():
    mysql = MagicMock()
    mysql.fetchAll.return_value = [("Eclipse RCP",), ("Python",)]
    assert SkillRepository(mysql).fetch_all_requested_skill_names() == ["Eclipse RCP", "Python"]
    query = mysql.fetchAll.call_args[0][0]
    assert "enrich_requested = 1" in query
    assert "ORDER BY" not in query

def test_save_learning_path_serializes_json_and_guards_curated_links():
    mysql = MagicMock()
    SkillRepository(mysql).save_learning_path("Python", ["https://docs.python.org/"])
    args = mysql.executeAndCommit.call_args[0]
    assert args[0] == UPDATE_LEARNING_PATH_QUERY
    assert args[1] == ['[{"url": "https://docs.python.org/", "source": "unknown"}]', "Python"]
    assert "JSON_LENGTH(learning_path) = 0" in UPDATE_LEARNING_PATH_QUERY

def test_fetch_categories_normalizes_stored_vocabulary():
    mysql = MagicMock()
    mysql.fetchAll.return_value = [("Tools, Frameworks",), ("Category: AI",), ("AI, Big Data.",)]
    assert SkillRepository(mysql).fetch_categories() == ["Tool", "Framework", "AI", "Big Data"]
    assert "job_skills" in mysql.fetchAll.call_args[0][0]

@pytest.mark.parametrize("reason, expected", [("bad output", "bad output"), ("x" * 600, "x" * 500)])
def test_fail_skill_marks_enriched_and_stores_reason(reason, expected):
    mysql = MagicMock()
    SkillRepository(mysql).fail_skill("Python", reason)
    query, params = mysql.executeAndCommit.call_args[0]
    assert "SET ai_enriched = 1" in query
    assert "enrich_error = %s" in query
    assert "verified = 1 OR enrich_requested = 1" in query
    assert params == [expected, "Python"]

@pytest.mark.parametrize("learning_path, expected_args, has_learning_path_field", [
    pytest.param([], ["Desc", "Cat", "Python"], False, id="no_links"),
    pytest.param(["https://python.org"], ["Desc", "Cat", '[{"url": "https://python.org", "source": "unknown"}]', "Python"], True, id="with_links"),
    pytest.param([{"url": "https://python.org", "source": "duckduckgo"}], ["Desc", "Cat", '[{"url": "https://python.org", "source": "duckduckgo"}]', "Python"], True, id="with_source"),
])
def test_save_skill_result(learning_path, expected_args, has_learning_path_field):
    mysql = MagicMock()
    SkillRepository(mysql).save_skill_result("Python", "Desc", "Cat", learning_path)
    args = mysql.executeAndCommit.call_args[0]
    assert args[1] == expected_args
    assert ("learning_path" in args[0]) is has_learning_path_field

@pytest.mark.parametrize("category, expected", [
    ("Category: Tools,Frameworks.", "Tool, Framework"),
    (", ".join(f"Label {i}" for i in range(30)), "Label 0, Label 1, Label 2, Label 3"),
    (", ".join(["Tool", "Framework", "Library", "Cloud", "Data", "AI", "Testing", "Security"] * 5), "Tool, Framework, Library, Cloud"),
])
def test_save_skill_result_normalizes_category_before_writing(category, expected):
    mysql = MagicMock()
    SkillRepository(mysql).save_skill_result("Python", "Desc", category, [])
    assert mysql.executeAndCommit.call_args[0][1][1] == expected

def test_save_category_normalizes_and_caps_labels():
    mysql = MagicMock()
    SkillRepository(mysql).save_category("Ragas", "Tools, Frameworks, Cloud, Testing, AI, Data")
    assert mysql.executeAndCommit.call_args[0][1][0] == "Tool, Framework, Cloud, Testing"

@patch("aiEnrichSkill.repositories.skill_repository.get_skill_context", return_value="Django, Flask")
def test_fetch_skill_context_delegates_to_commonlib(mock_context):
    mysql = MagicMock()
    assert SkillRepository(mysql).fetch_skill_context("Python") == "Django, Flask"
    mock_context.assert_called_once_with(mysql, "Python")

def test_fetch_pending_category_review_names_uses_empty_or_generic_query():
    from ..skill_repository import PENDING_CATEGORY_REVIEW_QUERY
    mysql = MagicMock()
    mysql.fetchAll.return_value = [("Ragas",)]
    assert SkillRepository(mysql).fetch_pending_category_review_names(5) == ["Ragas"]
    assert mysql.fetchAll.call_args[0] == (PENDING_CATEGORY_REVIEW_QUERY, (5,))
    assert "TRIM(category) = ''" in PENDING_CATEGORY_REVIEW_QUERY
    assert "ai_enriched = 1" in PENDING_CATEGORY_REVIEW_QUERY

def test_fetch_skill_category_input_returns_row_or_none():
    mysql = MagicMock()
    mysql.fetchOne.return_value = ("Ragas", "", "Eval framework")
    assert SkillRepository(mysql).fetch_skill_category_input("Ragas") == ("Ragas", "", "Eval framework")
    mysql.fetchOne.return_value = None
    assert SkillRepository(mysql).fetch_skill_category_input("Missing") is None

def test_save_category_updates_only_category():
    mysql = MagicMock()
    SkillRepository(mysql).save_category("Ragas", "Framework, AI")
    query, params = mysql.executeAndCommit.call_args[0]
    assert query == "UPDATE job_skills SET category = %s WHERE LOWER(name) = LOWER(%s)"
    assert params == ["Framework, AI", "Ragas"]

def test_fetch_pending_duplicate_names_reads_only_unverified_rows():
    mysql = MagicMock()
    mysql.fetchAll.return_value = [("Camel",)]
    assert SkillRepository(mysql).fetch_pending_duplicate_names(5) == ["Camel"]
    query, params = mysql.fetchAll.call_args[0]
    assert "COALESCE(verified,0) = 0" in query
    assert "ORDER BY enrich_requested DESC, name ASC" in query and params == (5,)

def test_mark_skills_verified_updates_each_name():
    mysql = MagicMock()
    SkillRepository(mysql).mark_skills_verified(["Camel", "S3"])
    assert mysql.executeAndCommit.call_count == 2
    assert mysql.executeAndCommit.call_args[0][0] == "UPDATE job_skills SET verified = 1 WHERE LOWER(name) = LOWER(%s)"

def test_merge_skill_copies_missing_metadata_deletes_alias_and_renames_jobs():
    mysql = MagicMock()
    mysql.fetchOne.side_effect = [
        ("Camel", "desc", "Framework", None, 1, 0, 1),
        ("Apache Camel", "", "", None, 0, 1, 0),
    ]
    mysql.fetchAll.side_effect = [
        [(1, "Camel, Kafka", "Camel")],
        [],
    ]
    assert SkillRepository(mysql).merge_skill("Camel", "Apache Camel") is True
    assert mysql.executeAndCommit.call_count == 3
    merge_query, merge_args = mysql.executeAndCommit.call_args_list[0][0]
    assert "verified = GREATEST" in merge_query
    assert merge_args == ["desc", "Framework", None, 1, 0, 1, "Apache Camel"]
    assert mysql.executeAndCommit.call_args_list[1][0][0] == "DELETE FROM job_skills WHERE LOWER(name) = LOWER(%s)"
    update_query, update_args = mysql.executeAndCommit.call_args_list[2][0]
    assert "UPDATE jobs SET" in update_query
    assert update_args == ["Apache Camel, Kafka", "Apache Camel", 1]

def test_merge_skill_returns_false_for_missing_rows_or_same_name():
    mysql = MagicMock()
    mysql.fetchOne.side_effect = [None, ("Python",)]
    assert SkillRepository(mysql).merge_skill("Missing", "Python") is False
    mysql.fetchOne.side_effect = None
    assert SkillRepository(mysql).merge_skill("Python", "Python") is False
    mysql.executeAndCommit.assert_not_called()

@pytest.mark.parametrize("rows, expected_query", [
    ([("Verified Skill",)], "verified = 1"),
    (None, "description IS NULL OR description = ''"),
    ([("Skill B",), ("Skill A",)], "ORDER BY modified DESC, name ASC"),
])
def test_fetch_auto_pending_skill_names(rows, expected_query):
    mysql = MagicMock()
    mysql.fetchAll.return_value = rows
    result = SkillRepository(mysql).fetch_auto_pending_skill_names(2, empty_description_only=expected_query.startswith("description"))
    assert result == [row[0] for row in rows or []]
    query, params = mysql.fetchAll.call_args[0]
    assert expected_query in query
    assert "ai_enriched = 0 OR ai_enriched IS NULL" in query
    assert "enrich_requested = 1" not in query
    assert params == (2,)

