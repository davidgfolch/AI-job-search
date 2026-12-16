import pytest
from unittest.mock import patch

from ...config import get_learning_path_system_prompt, get_reprocess_categories, get_skill_system_prompt
from ..mappers import build_learning_path_prompt_messages, build_skill_prompt_messages


@pytest.mark.parametrize("context, expect_context", [
    pytest.param("Django, Flask", True, id="with_context"),
    pytest.param("", False, id="no_context"),
])
@patch("aiEnrichSkill.domain.mappers.get_skill_system_prompt")
def test_build_skill_prompt_messages(mock_prompt, context, expect_context):
    mock_prompt.return_value = "System prompt here"

    messages = build_skill_prompt_messages("Python", context)

    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[0]["content"] == "System prompt here"
    assert messages[1]["role"] == "user"
    assert "Python" in messages[1]["content"]
    if expect_context:
        assert context in messages[1]["content"]
    else:
        assert "Context" not in messages[1]["content"]


@patch("aiEnrichSkill.domain.mappers.get_skill_system_prompt")
def test_build_skill_prompt_messages_passes_live_categories(mock_prompt):
    build_skill_prompt_messages("Python", "", "AI, Security")
    mock_prompt.assert_called_once_with("AI, Security")


@pytest.mark.parametrize("context, expect_context", [
    pytest.param("Django, Flask", True, id="with_context"),
    pytest.param("", False, id="no_context"),
])
@patch("aiEnrichSkill.domain.mappers.get_learning_path_system_prompt")
def test_build_learning_path_prompt_messages(mock_prompt, context, expect_context):
    mock_prompt.return_value = "Learning path system prompt"

    messages = build_learning_path_prompt_messages("Python", context)

    assert len(messages) == 2
    assert messages[0] == {"role": "system", "content": "Learning path system prompt"}
    assert messages[1]["role"] == "user"
    assert "Python" in messages[1]["content"]
    assert "learning path" in messages[1]["content"].lower()
    if expect_context:
        assert context in messages[1]["content"]
    else:
        assert "Context" not in messages[1]["content"]


def test_build_learning_path_prompt_messages_context_optional():
    with patch("aiEnrichSkill.domain.mappers.get_learning_path_system_prompt", return_value="prompt"):
        messages = build_learning_path_prompt_messages("Python")
    assert len(messages) == 2


def test_learning_path_prompt_requires_deep_links_and_docs_first():
    with patch("aiEnrichSkill.config.get_learning_path_max", return_value=3):
        prompt = get_learning_path_system_prompt()
    assert "official documentation" in prompt
    assert "bare homepage" in prompt
    assert "secondary alternative" in prompt
    assert "context line" in prompt


@patch("aiEnrichSkill.config.get_learning_path_max", return_value=3)
@patch("aiEnrichSkill.config.get_skill_categories", return_value="Language")
@patch("aiEnrichSkill.config.get_learning_paths_enabled", return_value=True)
def test_skill_prompt_forbids_generic_homepages(_enabled, _categories, _max):
    prompt = get_skill_system_prompt()
    assert "deep link" in prompt
    assert "bare homepage" in prompt
    assert "secondary to documentation" in prompt


@patch("aiEnrichSkill.config.get_learning_path_max", return_value=3)
@patch("aiEnrichSkill.config.get_learning_paths_enabled", return_value=False)
@patch("aiEnrichSkill.config.get_skill_categories", return_value="Language")
def test_skill_prompt_prefers_live_categories(_categories, _enabled, _max):
    prompt = get_skill_system_prompt("AI, Security")
    assert "AI, Security" in prompt
    assert "Language" not in prompt
    assert "comma-separated list of 1 to 4 short category labels" in prompt
    assert "you MAY invent a new short, generic label" in prompt
    assert "Never use 'Other' or 'Uncategorized'" in prompt


@patch("aiEnrichSkill.config.getEnvBool", return_value=False)
def test_get_reprocess_categories_defaults_false(mock_env):
    assert get_reprocess_categories() is False
    mock_env.assert_called_once_with("AI_ENRICHSKILL_REPROCESS_CATEGORIES", False)
