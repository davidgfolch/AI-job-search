import pytest

from commonlib.skill.skill_names import clean_skill_name, is_auto_registerable_skill_name, is_valid_skill_name, replace_skill_token, split_skill_names


def test_clean_skill_name_collapses_whitespace_and_supports_non_string_values():
    assert clean_skill_name("  Apache   Camel ") == "Apache Camel"
    assert clean_skill_name(None) == ""
    assert len(clean_skill_name("x" * 300)) == 255


def test_is_auto_registerable_skill_name_allows_up_to_three_words():
    assert is_auto_registerable_skill_name("Python")
    assert is_auto_registerable_skill_name("Apache Camel")
    assert is_auto_registerable_skill_name("Google Cloud Platform")
    assert not is_auto_registerable_skill_name("one two three four")
    assert not is_auto_registerable_skill_name("  spaced   out   four   words  ")
    assert not is_auto_registerable_skill_name("")


def test_split_skill_names_accepts_lists_and_comma_strings_without_duplicates():
    assert split_skill_names(["Python", " python ", "Docker"]) == ["Python", "Docker"]
    assert split_skill_names("Python, , Docker") == ["Python", "Docker"]
    assert split_skill_names(None) == []


@pytest.mark.parametrize("raw, expected", [
    ("Java/Spring", ["Java", "Spring"]),
    ("HTML/CSS", ["HTML", "CSS"]),
    ("java and spring", ["java", "spring"]),
    ("java or spring", ["java", "spring"]),
    ("Java/Spring, etc., Docker", ["Java", "Spring", "Docker"]),
    ("CI/CD", ["CI/CD"]),
    (["React/Node.js"], ["React", "Node.js"]),
])
def test_split_skill_names_splits_composites_and_keeps_mnemonics(raw, expected):
    assert split_skill_names(raw) == expected


@pytest.mark.parametrize("raw, expected", [
    ("Make (Integromat)", ["Make", "Integromat"]),
    ("Make (Integromat", ["Make", "Integromat"]),
    ("C# (.NET)", ["C#", ".NET"]),
    ("Retrieval-Augmented Generation (RAG)", ["Retrieval-Augmented Generation", "RAG"]),
    ("Java (v.11- 21+)", ["Java"]),
    ("Fortran (90+)", ["Fortran"]),
    ("Python (Django)", ["Python", "Django"]),
    ("Domain-Driven Design (DDD)", ["Domain-Driven Design", "DDD"]),
    ("DDD (Domain-Driven Design)", ["DDD", "Domain-Driven Design"]),
    (["AWS (S3, EC2)", "Docker"], ["AWS", "S3", "EC2", "Docker"]),
    ("Siemens Opcenter APS (Preactor, DELMIA Ortems, Asprova)", ["Siemens Opcenter APS", "Preactor", "DELMIA Ortems", "Asprova"]),
])
def test_split_skill_names_extracts_parenthesized_skills(raw, expected):
    assert split_skill_names(raw) == expected


@pytest.mark.parametrize("value", [
    "etc", "etc.", "etc...) ", "N/A", "n.a.", "none", "null", "unknown", "other", "...", "and more", "Version 8 or later", "version 8 or later", "v2+",
])
def test_placeholder_and_version_tokens_are_rejected(value):
    assert not is_valid_skill_name(value)
    assert split_skill_names([value]) == []


def test_clean_skill_name_preserves_dot_prefixed_languages():
    assert clean_skill_name(".NET") == ".NET"
    assert clean_skill_name("  .net core  ") == ".net core"
    assert split_skill_names("  .NET, C#, C++  ") == [".NET", "C#", "C++"]


def test_replace_skill_token_replaces_only_exact_tokens():
    assert replace_skill_token("Camel, Kafka", "Camel", "Apache Camel") == "Apache Camel, Kafka"
    assert replace_skill_token("apache camel, Kafka", "Apache Camel", "Camel") == "Camel, Kafka"
    assert replace_skill_token("Apache Camel, Kafka", "Camel", "Camel") is None
    assert replace_skill_token(None, "Camel", "Apache Camel") is None
    assert replace_skill_token("Kafka, S3, S3", "S3", "Amazon S3") == "Kafka, Amazon S3"
    assert replace_skill_token("Make (Integromat), Docker", "Make (Integromat)", "Make") == "Make, Docker"
