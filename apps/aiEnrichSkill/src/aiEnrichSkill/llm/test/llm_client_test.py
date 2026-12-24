from unittest.mock import patch, MagicMock

from ...config import get_max_new_tokens
from ..llm_client import get_pipeline, MODEL_ID
from .. import llm_client


@patch("aiEnrichSkill.llm.llm_client.AutoTokenizer")
@patch("aiEnrichSkill.llm.llm_client.AutoModelForCausalLM")
@patch("aiEnrichSkill.llm.llm_client.pipeline")
@patch("aiEnrichSkill.llm.llm_client.torch")
@patch("aiEnrichSkill.llm.llm_client.get_batch_size", return_value=4)
def test_get_pipeline_initialization(mock_batch_size, mock_torch, mock_pipeline, mock_model, mock_tokenizer):
    llm_client._PIPELINE = None
    tokenizer = MagicMock()
    mock_tokenizer.from_pretrained.return_value = tokenizer
    model = MagicMock()
    mock_model.from_pretrained.return_value = model
    pipeline_instance = MagicMock()
    mock_pipeline.return_value = pipeline_instance
    mock_torch.cuda.is_available.return_value = False
    mock_torch.float32 = "float32"
    mock_torch.float16 = "float16"

    result = get_pipeline()

    assert result == pipeline_instance
    mock_tokenizer.from_pretrained.assert_called_once_with(MODEL_ID, padding_side='left')
    mock_model.from_pretrained.assert_called_once()
    args, kwargs = mock_model.from_pretrained.call_args
    assert args[0] == MODEL_ID
    assert kwargs['device_map'] == "auto"
    mock_pipeline.assert_called_once()
    args, kwargs = mock_pipeline.call_args
    assert args[0] == "text-generation"
    assert 'max_new_tokens' not in kwargs
    assert 'max_length' not in kwargs
    assert kwargs['clean_up_tokenization_spaces'] is False
    assert kwargs['batch_size'] == 4
    generation_config = pipeline_instance.generation_config
    assert generation_config.max_length is None
    assert generation_config.max_new_tokens == get_max_new_tokens()
    assert generation_config.temperature == 0.1
    assert generation_config.top_p == 0.9
    assert generation_config.repetition_penalty == 1.1


@patch("aiEnrichSkill.llm.llm_client.AutoTokenizer")
@patch("aiEnrichSkill.llm.llm_client.AutoModelForCausalLM")
@patch("aiEnrichSkill.llm.llm_client.pipeline")
@patch("aiEnrichSkill.llm.llm_client.torch")
def test_get_pipeline_singleton(mock_torch, mock_pipeline, mock_model, mock_tokenizer):
    llm_client._PIPELINE = None
    tokenizer = MagicMock()
    mock_tokenizer.from_pretrained.return_value = tokenizer
    model = MagicMock()
    mock_model.from_pretrained.return_value = model
    pipeline_instance = MagicMock()
    mock_pipeline.return_value = pipeline_instance
    mock_torch.cuda.is_available.return_value = False
    mock_torch.float32 = "float32"
    mock_torch.float16 = "float16"

    instance1 = get_pipeline()
    instance2 = get_pipeline()

    assert instance1 is instance2
    mock_tokenizer.from_pretrained.assert_called_once()
    mock_model.from_pretrained.assert_called_once()
    mock_pipeline.assert_called_once()


@patch("aiEnrichSkill.llm.llm_client.AutoTokenizer")
@patch("aiEnrichSkill.llm.llm_client.AutoModelForCausalLM")
@patch("aiEnrichSkill.llm.llm_client.pipeline")
@patch("aiEnrichSkill.llm.llm_client.torch")
def test_get_pipeline_pad_token_set(mock_torch, mock_pipeline, mock_model, mock_tokenizer):
    llm_client._PIPELINE = None
    tokenizer = MagicMock()
    tokenizer.pad_token = None
    tokenizer.eos_token = "<eos>"
    mock_tokenizer.from_pretrained.return_value = tokenizer
    model = MagicMock()
    mock_model.from_pretrained.return_value = model
    mock_pipeline.return_value = MagicMock()
    mock_torch.cuda.is_available.return_value = False
    mock_torch.float32 = "float32"
    mock_torch.float16 = "float16"

    get_pipeline()

    assert tokenizer.pad_token == "<eos>"


@patch("aiEnrichSkill.llm.llm_client.AutoTokenizer")
@patch("aiEnrichSkill.llm.llm_client.AutoModelForCausalLM")
@patch("aiEnrichSkill.llm.llm_client.pipeline")
@patch("aiEnrichSkill.llm.llm_client.torch")
def test_get_pipeline_cuda_available(mock_torch, mock_pipeline, mock_model, mock_tokenizer):
    llm_client._PIPELINE = None
    tokenizer = MagicMock()
    mock_tokenizer.from_pretrained.return_value = tokenizer
    model = MagicMock()
    mock_model.from_pretrained.return_value = model
    mock_pipeline.return_value = MagicMock()
    mock_torch.cuda.is_available.return_value = True
    mock_torch.float32 = "float32"
    mock_torch.float16 = "float16"

    get_pipeline()

    call_kwargs = mock_model.from_pretrained.call_args[1]
    assert call_kwargs['dtype'] == "float16"
