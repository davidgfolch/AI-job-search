from unittest.mock import patch

from services.skill_category_review_service import generate_category_review


@patch("services.skill_category_review_service.resolve_ollama_url", return_value="http://localhost:11434")
@patch("services.skill_category_review_service.query_ollama", return_value="Framework, AI")
@patch("services.skill_category_review_service.getEnvFile", side_effect=lambda key, default=None: "ollama" if key == "AI_ENRICHSKILL_BACKEND" else default)
def test_generate_category_review_ollama_normalizes_labels(_env, mock_query, _resolve):
    result = generate_category_review("Ragas", "", "Eval framework", "Job context", "Framework, AI")
    assert result == "Framework, AI"
    mock_query.assert_called_once()
    assert mock_query.call_args.kwargs["json_mode"] is False


@patch("services.skill_category_review_service.getEnvFile", return_value="ollama")
@patch("services.skill_category_review_service.query_ollama", return_value=None)
@patch("services.skill_category_review_service.resolve_ollama_url", return_value="http://localhost:11434")
def test_generate_category_review_returns_empty_when_model_fails(_resolve, _query, _env):
    assert generate_category_review("Ragas", "", "Desc", "", "") == ""
