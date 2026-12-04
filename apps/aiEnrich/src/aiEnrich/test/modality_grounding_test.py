from unittest.mock import MagicMock

import pytest

from ..modality_grounding import resolve_modality


def extraction(modality):
    return {"required_technologies": [], "optional_technologies": [], "salary": None, "modality": modality, "hybrid_info": None}


@pytest.mark.parametrize("model_modality, markdown, expected", [
    (["HYBRID"], "Oferta 100% remoto.", ["REMOTE"]),              # a hallucinated arrangement never wins
    (["REMOTE"], "Modelo híbrido.", ["HYBRID"]),                  # the offer's own cue replaces the stale one
    ([], "Remoto o híbrido.", ["REMOTE", "HYBRID"]),              # an empty model array is filled deterministically
    (None, "Trabajo presencial en Madrid.", ["ON_SITE"]),         # null from the model is not treated as "no offer data"
    (["ON_SITE"], "Backend in Java.", ["ON_SITE"]),               # no cue in the offer: the model value is kept
    (None, "Backend in Java.", None),                             # nothing found anywhere: COALESCE keeps the scrape-time value
])
def test_deterministic_value_wins_when_the_offer_states_a_cue(model_modality, markdown, expected):
    result = resolve_modality(extraction(model_modality), "Job", "", markdown)
    assert result["modality"] == expected


def test_title_remote_claim_beats_a_hybrid_sentence_in_the_description():
    markdown = "Nuestro modelo híbrido combina oficina y teletrabajo."
    assert resolve_modality(extraction(["HYBRID"]), "Backend 100% remoto", "", markdown)["modality"] == ["REMOTE"]


def test_spanish_feminine_remote_cue_overrides_the_model():
    assert resolve_modality(extraction(["HYBRID"]), "Analista 100% remota", "", "Modelo híbrido.")["modality"] == ["REMOTE"]


def test_spanish_feminine_hybrid_cue_overrides_the_model():
    assert resolve_modality(extraction(["REMOTE"]), "Analista Programador/a java (modalidad hibrida)", "", "")["modality"] == ["HYBRID"]


def test_location_column_is_part_of_the_deterministic_reading():
    assert resolve_modality(extraction(["ON_SITE"]), "Job", "Remote", "Backend in Java.")["modality"] == ["REMOTE"]


def test_override_is_logged_with_both_values():
    log = MagicMock()
    resolve_modality(extraction(["HYBRID"]), "Job", "", "Oferta 100% remoto.", log=log)
    log.info.assert_called_once_with("ai.modality_override", deterministic=["REMOTE"], model=["HYBRID"])


def test_matching_value_is_not_logged_as_an_override():
    log = MagicMock()
    resolve_modality(extraction(["REMOTE"]), "Job", "", "Oferta 100% remoto.", log=log)
    log.info.assert_not_called()


def test_hybrid_info_description_never_adds_a_modality():
    result = extraction(["HYBRID"])
    result["hybrid_info"] = "2 días en oficina / 3 días de teletrabajo"
    assert resolve_modality(result, "AI Engineer", "", "Híbrido, Jornada completa")["modality"] == ["HYBRID"]


def test_returns_the_same_result_dict():
    result = extraction(None)
    assert resolve_modality(result, "Job", "", "Remoto.") is result
