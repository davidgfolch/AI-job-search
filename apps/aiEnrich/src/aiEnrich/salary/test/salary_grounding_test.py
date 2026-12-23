from unittest.mock import MagicMock, patch

import pytest

from ...dataExtractor import _process_job_safe
from ..salary_grounding import resolve_salary
from ...test.dataExtractor_mocks import enrich_repo, process_job_patches

OFFER = "Requisitos: Java\nSalario : 18.000€ - 18.000€ Bruto/año\nBeneficios"
CANDIDATE = "Salario : 18.000€ - 18.000€ Bruto/año"
NO_SALARY_OFFER = "Remote, Full-time. Backend in Java and React."
PAYLOAD = {"required_technologies": [], "optional_technologies": [], "salary": "50.000€", "modality": ["REMOTE"], "hybrid_info": None}


def resolve(model_salary, markdown=OFFER, scraped=None, log=None):
    return resolve_salary({"salary": model_salary}, markdown, scraped, log=log)["salary"]


@pytest.mark.parametrize("scraped, model_salary, expected", [
    ("18.000€/año", "35.000€", "18.000€/año"),        # the scrapper's value is authoritative
    ("A valorar", CANDIDATE, CANDIDATE),             # no digits: ignored, grounded model kept
    (None, CANDIDATE, CANDIDATE),                     # grounded model value kept
    (None, "50.000€", CANDIDATE),                     # ungrounded model value replaced
    (None, None, CANDIDATE),                          # model left a gap: deterministic fallback
    (None, "salario no especificado", CANDIDATE),     # no amount to ground, no scraped value
])
def test_precedence(scraped, model_salary, expected):
    assert resolve(model_salary, scraped=scraped) == expected


@pytest.mark.parametrize("scraped, markdown", [
    ("🤝 Referral bonuses: up to €6,000 per candidate and €5,000 per client.", "Requisitos: Java"),
    ("New Hire Home-Office Setup: One-time USD $500", "Remote role. Java and React."),
    ("Salario: De Trabajo híbrido in Plaza Catalunya 1, 08002 Barcelona, Barcelona provincia", "Trabajo híbrido. Java."),
])
def test_scraped_non_salary_is_rejected(scraped, markdown):
    assert resolve(None, markdown=markdown, scraped=scraped) is None


def test_a_schedule_is_never_stored_as_the_salary():
    offer = "Requisitos: Java\nJornada intensiva en agosto: trabajamos de 8:00 a 15:00"
    assert resolve("Jornada intensiva en agosto: trabajamos de 8:00 a 15:00", markdown=offer) is None


def test_a_one_off_perk_is_never_stored_as_the_salary():
    perk = "🤝 Referral bonuses: up to €6,000 per candidate and €5,000 per client."
    offer = f"Requisitos: Java\n{perk}"
    assert resolve(perk, markdown=offer) is None


def test_returns_none_when_the_offer_states_no_salary():
    assert resolve(None, markdown=NO_SALARY_OFFER) is None
    assert resolve("50.000€", markdown=NO_SALARY_OFFER) is None


def test_logs_an_ungrounded_model_value():
    log = MagicMock()
    resolve("50.000€", log=log)
    log.warning.assert_called_once_with("ai.ungrounded_salary", salary="50.000€")


def test_logs_a_silent_miss_when_a_cue_remains_empty():
    log = MagicMock()
    assert resolve(None, markdown="Salario: a valorar", log=log) is None
    log.warning.assert_called_once_with("ai.silent_miss", field="salary")


def test_does_not_log_a_silent_miss_when_nothing_indicates_a_salary():
    log = MagicMock()
    resolve(None, markdown=NO_SALARY_OFFER, log=log)
    log.warning.assert_not_called()


def test_does_not_log_a_silent_miss_when_the_salary_is_filled():
    log = MagicMock()
    resolve(None, log=log)
    log.warning.assert_not_called()


def test_scraped_salary_reaches_update_enrichment():
    repo = enrich_repo()
    repo.get_job_to_enrich.return_value = (1, "Job", "Desc", "Comp", "18.000€ Bruto/año")
    with process_job_patches(fake_save=False, fake_parse=True) as deps:
        deps.query_and_parse.return_value = (PAYLOAD, MagicMock())
        _process_job_safe(repo, 1, 1, 0, "enrich")
    assert repo.update_enrichment.call_args.args[1] == "18.000€ Bruto/año"


def test_salary_is_filled_from_the_offer_when_the_model_returns_null():
    repo = enrich_repo()
    payload = {**PAYLOAD, "salary": None}
    with process_job_patches(fake_save=False, fake_parse=True) as deps, \
         patch("aiEnrich.dataExtractor.mapJob", return_value=("Job", "Comp", OFFER)):
        deps.query_and_parse.return_value = (payload, MagicMock())
        _process_job_safe(repo, 1, 1, 0, "enrich")
    assert repo.update_enrichment.call_args.args[1] == "18.000€ - 18.000€ Bruto/año"
