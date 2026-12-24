"""Deterministic modality precedence over the model's reading.

The scrapper already derives the modality from the offer text with a fixed rule set. The
model re-reads the same text, so its answer used to replace that value even when it
hallucinated an arrangement ("hybrid" on an offer titled "100% remoto"). The same rules
now run again at enrichment time and win whenever they find a cue; the model's array is
only stored when the text states no recognisable arrangement.

Re-running the extractor instead of comparing the stored column keeps the rule current:
jobs scraped before a rule change are corrected during enrichment.
"""
from commonlib.modality_extractor import extract_modalities


def resolve_modality(result: dict, title: str, location: str, markdown: str, log=None) -> dict:
    """Store the deterministic modality in `result`; drop a model-only guess with no text cue.

    An empty deterministic result means the offer states no recognisable arrangement, so a
    model value is a hallucination risk (e.g. REMOTE on an on-site offer) and is cleared.
    """
    deterministic = extract_modalities(title, location, markdown)
    if not deterministic:
        model_value = result.get("modality") or []
        if model_value:
            if log is not None:
                log.info("ai.modality_cleared", model=model_value)
            result["modality"] = []
        return result
    model_value = result.get("modality") or []
    if model_value and list(model_value) != deterministic and log is not None:
        log.info("ai.modality_override", deterministic=deterministic, model=model_value)
    result["modality"] = deterministic
    return result
