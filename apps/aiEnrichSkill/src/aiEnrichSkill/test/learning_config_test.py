from unittest.mock import patch

from ..learning_config import get_dedup_batch, get_dedup_enabled


def test_dedup_defaults():
    assert get_dedup_enabled() is True
    with patch("aiEnrichSkill.learning_config.getEnv", return_value="25"):
        assert get_dedup_batch() == 25
