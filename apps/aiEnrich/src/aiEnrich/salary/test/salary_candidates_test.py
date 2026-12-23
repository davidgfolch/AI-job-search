import pytest

from ..salary_candidates import MAX_SALARY_LEN, MIN_SCORE, amount_value, find_salary_candidates, has_salary_cue, is_salary_value


def best(markdown):
    candidates = find_salary_candidates(markdown)
    return candidates[0]["text"] if candidates and candidates[0]["score"] >= MIN_SCORE else None


@pytest.mark.parametrize("raw, value", [
    ("18.000", 18000), ("18,000", 18000), ("1.234.567", 1234567), ("100k", 100000),
    ("45K", 45000), ("40", 40), ("250", 250), ("1,5", 1.5),
    ("59.520,00", 59520), ("1.234.567,89", 1234567.89), ("59.520.00", 59520),
    ("46'000", 46000), ("1'234'567", 1234567),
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


@pytest.mark.parametrize("markdown", [
    "🤝 Referral bonuses: up to €6,000 per candidate and €5,000 per client.",
    "New Hire Home-Office Setup: One-time USD $500",
    "You Will Also Enjoy 🎓 We cover your certifications and reward technical achievements up to €1,500.",
])
def test_rejects_one_off_perks_as_salary(markdown):
    """A referral bonus or a home-office setup carries a currency, but it is not the offer's pay."""
    assert best(markdown) is None


def test_pay_that_shares_a_line_with_a_bonus_is_still_a_salary():
    assert best("Salario base 40.000 € + bonus anual") == "Salario base 40.000 € + bonus anual"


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


@pytest.mark.parametrize("text", [
    "Salario : 18.000€ - 18.000€ Bruto/año",
    "Salary: $85,000 per year",
    "Tarifa: 40 €/hora",
    "250 €/día",
    "Salario: 30.000",
    "De 60.000 € a 90.000 € al año",
    "€48/h",
    "£100-140k + Equity",
    "28K €/año",
    "57K €/yr - 90,5K €/yr",
    "96K USD/yr - 192K USD/yr",
    "30.000 brutos/año",
    "60-70K",
    "EUR 46'000",
])
def test_is_salary_value_accepts_stated_pay(text):
    assert is_salary_value(text)


@pytest.mark.parametrize("text", [
    "Intensive working hours (Jornada intensiva) in August: during this month we work from 8:00 to 15:00",
    "On average, our hiring process lasts 20 working days.",
    "+ 25 días tras 3 años.",
    "De Trabajo híbrido in Avenida San Francisco Javier 15, 41005 Sevilla, Sevilla provincia",
    "€ 100% del salario en caso de baja médica.",
    "€1,200/year for your professional development (trainings, events)",
    "Your First 12 Months *By 90 days*Audit of every workflow and tool across the group",
    "Flexible schedule 35 Hours / Week ?",
    "Workload: Full-time (40 hours/week)",
    "Entre 30.000 - 36.000",
])
def test_is_salary_value_rejects_prose_benefits_and_addresses(text):
    assert not is_salary_value(text)


def test_schedule_line_is_never_stored_as_salary():
    markdown = "Benefits\nIntensive working hours (Jornada intensiva) in August: during this month we work from 8:00 to 15:00"
    assert best(markdown) is None
