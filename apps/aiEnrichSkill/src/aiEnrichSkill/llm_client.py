import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline
from commonlib.environmentUtil import getEnv
from commonlib.observability import get_logger

from .config import get_hf_model_id

logger = get_logger("aiEnrichSkill.llm_client")

MODEL_ID = get_hf_model_id()
_PIPELINE = None


def get_pipeline():
    global _PIPELINE
    if _PIPELINE is None:
        logger.info("model.loading", model=MODEL_ID)
        tokenizer = AutoTokenizer.from_pretrained(MODEL_ID, padding_side='left')
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        model = AutoModelForCausalLM.from_pretrained(
            MODEL_ID,
            dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            device_map="auto"
        )
        if model.generation_config is not None:
            model.generation_config.max_length = None
        _PIPELINE = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            return_full_text=False,
            clean_up_tokenization_spaces=False,
            batch_size=int(getEnv('AI_ENRICHSKILL_BATCH_SIZE', '10'))
        )
        generation_config = _PIPELINE.generation_config
        generation_config.max_length = None
        generation_config.max_new_tokens = int(getEnv('AI_ENRICHSKILL_MAX_NEW_TOKENS', '2048'))
        generation_config.temperature = float(getEnv('AI_ENRICHSKILL_HF_TEMPERATURE', '0.1'))
        generation_config.top_p = float(getEnv('AI_ENRICHSKILL_HF_TOP_P', '0.9'))
        generation_config.repetition_penalty = float(getEnv('AI_ENRICHSKILL_HF_REPETITION_PENALTY', '1.1'))
        logger.info("model.loaded", model=MODEL_ID)
    return _PIPELINE
