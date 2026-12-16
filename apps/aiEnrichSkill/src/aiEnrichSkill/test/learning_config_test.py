from unittest.mock import patch

from ..learning_config import (
    get_auto_learn_enabled,
    get_auto_learn_interval,
    get_auto_learn_limit,
    get_dedup_batch,
    get_dedup_enabled,
    get_dedup_max_names,
    get_search_keywords,
)


def test_auto_learn_defaults():
    assert get_auto_learn_enabled() is True
    with patch("aiEnrichSkill.learning_config.getEnv", return_value="120"):
        assert get_auto_learn_interval() == 120
        assert get_auto_learn_limit() == 120


def test_dedup_defaults():
    assert get_dedup_enabled() is True
    with patch("aiEnrichSkill.learning_config.getEnv", return_value="25"):
        assert get_dedup_batch() == 25
        assert get_dedup_max_names() == 25


def test_search_keywords_read_business_setting():
    with patch("aiEnrichSkill.learning_config.getEnvFile", return_value="java, python, java"):
        assert get_search_keywords() == ["java", "python"]
