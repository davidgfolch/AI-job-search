import pytest

from ..salary_candidates import MAX_SALARY_LEN, MIN_SCORE, amount_value, find_salary_candidates, has_salary_cue


def best(markdown):
    candidates = find_salary_candidates(markdown)
    return candidates[0]["text"] if candidates and candidates[0]["score"] >= MIN_SCORE else None


@pytest.mark.parametrize("raw, value", [
    ("18.000", 18000), ("18,000", 18000), ("1.234.567", 1234567), ("100k", 100000),
    ("45K", 45000), ("40", 40), ("250", 250), ("1,5", 1.5),
    ("59.520,00", 59520), ("1.234.567,89", 1234567.89), ("59.520.00", 59520),
])
def test_amount_value_normalizes_money_formats(raw, value):
    assert amount_value(raw) == value


@pytest.mark.parametrize("markdown, expected", [
    ("Salario\n:   18.000€ - 18.000€ Bruto/año", "18.000€ - 18.000€ Bruto/año"),
    ("Salario : 18.000€ - 18.000€ Bruto/año", "Salario : 18.000€ - 18.000€ Bruto/año"),
    ("We offer 42,000 - 124,000 EUR gross annually.", "We offer 42,000 - 124,000 EUR gross annually."),
    ("Tarifa: 40 €/hora", "Tarifa: 40 €/hora"),
    ("250 €/día", "250 €/día"),
    ("Salario: 30.000", "Salario: 30.000"),
    ("**Salary:** $85,000 per year", "Salary: $85,000 per year"),
])
def test_extracts_the_stated_salary(markdown, expected):
    assert best(markdown) == expected


@pytest.mark.parametrize("markdown", [
    "100,000 employees worldwide",
    "based on 60,000 reviews",
    "Up to 40 hours each year to volunteer",
    "Founded in 2019 in Madrid",
    "Salario a valorar",
    "Entre 30.000 - 36.000",
    "10,000 GPUs and 4.5 million users",
    "Modelo remoto con 20% de teletrabajo",
])
def test_rejects_non_salary_numbers(markdown):
    assert best(markdown) is None


def test_mixed_separators_do_not_break_the_scan():
    """A page writing `59.520.00` used to raise ValueError and abort the whole enrichment batch."""
    assert best("Salario: 59.520.00€ Bruto/año") == "Salario: 59.520.00€ Bruto/año"


def test_ranks_the_labeled_line_above_noise():
    markdown = "Somos 500 empleados\nSalario : 45.000€ Bruto/año\n2019 fue un buen año"
    assert best(markdown) == "Salario : 45.000€ Bruto/año"


@pytest.mark.parametrize("markdown, expected", [
    ("Salario: a valorar", True),
    ("Competitive salary, no amount stated", True),
    ("We match up to $2000 for donations", True),
    ("Remote, Full-time. Backend in Java.", False),
    ("", False),
])
def test_has_salary_cue(markdown, expected):
    assert has_salary_cue(markdown) is expected


def test_long_paragraph_is_windowed_around_the_salary():
    markdown = "x" * 150 + " salary range of 45.000€ per year plus bonus " + "y" * 250
    text = best(markdown)
    assert "45.000€" in text
    assert len(text) <= MAX_SALARY_LEN
