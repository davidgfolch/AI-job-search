from commonlib.skill.skill_duplicates import build_duplicate_messages, parse_duplicate_pairs


def test_build_duplicate_messages_lists_names_and_pending():
    messages = build_duplicate_messages(["Camel", "Apache Camel"], ["Apache Camel"])
    assert messages[0]["role"] == "system"
    assert "hardcoded" not in messages[0]["content"]
    assert "Camel" in messages[1]["content"]
    assert "New skills to check" in messages[1]["content"]


def test_parse_duplicate_pairs_validates_existing_names_and_case():
    pairs = parse_duplicate_pairs('{"camel": "Apache Camel"}', ["Camel", "Apache Camel"], ["Camel"])
    assert pairs == [("Camel", "Apache Camel")]


def test_parse_duplicate_pairs_keeps_known_skill_as_canonical():
    pairs = parse_duplicate_pairs('{"Apache Camel": "Camel"}', ["Camel", "Apache Camel"], ["Apache Camel"])
    assert pairs == [("Apache Camel", "Camel")]


def test_parse_duplicate_pairs_ignores_invented_and_unrelated_names():
    names = ["Camel", "Apache Camel", "Python"]
    assert parse_duplicate_pairs('{"Camel": "Invented", "Python": "Java"}', names, ["Camel"]) == []
    assert parse_duplicate_pairs("not json", names, ["Camel"]) == []
    assert parse_duplicate_pairs("", names, ["Camel"]) == []


def test_parse_duplicate_pairs_supports_list_payload_and_skips_self_pairs():
    raw = '[{"alias": "S3", "canonical": "Amazon S3"}, {"alias": "S3", "canonical": "S3"}]'
    assert parse_duplicate_pairs(raw, ["S3", "Amazon S3"], ["S3"]) == [("S3", "Amazon S3")]
