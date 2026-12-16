from commonlib.skill_names import clean_skill_name, parse_search_keywords, replace_skill_token, split_skill_names


def test_clean_skill_name_collapses_whitespace_and_supports_non_string_values():
    assert clean_skill_name("  Apache   Camel ") == "Apache Camel"
    assert clean_skill_name(None) == ""
    assert len(clean_skill_name("x" * 300)) == 255


def test_split_skill_names_accepts_lists_and_comma_strings_without_duplicates():
    assert split_skill_names(["Python", " python ", "Docker"]) == ["Python", "Docker"]
    assert split_skill_names("Python, , Docker") == ["Python", "Docker"]
    assert split_skill_names(None) == []


def test_parse_search_keywords_trims_and_deduplicates():
    assert parse_search_keywords("java, python, Java, senior  engineer") == ["java", "python", "senior engineer"]
    assert parse_search_keywords(None) == []


def test_replace_skill_token_replaces_only_exact_tokens():
    assert replace_skill_token("Camel, Kafka", "Camel", "Apache Camel") == "Apache Camel, Kafka"
    assert replace_skill_token("apache camel, Kafka", "Apache Camel", "Camel") == "Camel, Kafka"
    assert replace_skill_token("Apache Camel, Kafka", "Camel", "Camel") is None
    assert replace_skill_token(None, "Camel", "Apache Camel") is None
    assert replace_skill_token("Kafka, S3, S3", "S3", "Amazon S3") == "Kafka, Amazon S3"
