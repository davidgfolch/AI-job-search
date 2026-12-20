from commonlib.skill_names import clean_skill_name, is_auto_registerable_skill_name, replace_skill_token, split_skill_names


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


def test_replace_skill_token_replaces_only_exact_tokens():
    assert replace_skill_token("Camel, Kafka", "Camel", "Apache Camel") == "Apache Camel, Kafka"
    assert replace_skill_token("apache camel, Kafka", "Apache Camel", "Camel") == "Camel, Kafka"
    assert replace_skill_token("Apache Camel, Kafka", "Camel", "Camel") is None
    assert replace_skill_token(None, "Camel", "Apache Camel") is None
    assert replace_skill_token("Kafka, S3, S3", "S3", "Amazon S3") == "Kafka, Amazon S3"
