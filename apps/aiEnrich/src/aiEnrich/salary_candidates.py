"""Deterministic salary candidates from the offer text.

The model sometimes answers null while the offer states the pay (a silent miss), and a
bare numeric scan returns headcounts, review counts, vacation days, benefit budgets and
street addresses. Every unit with a number is therefore gated and scored from its own
cues and ranked: a money amount with a currency, a salary label or a pay period raises
a candidate, negative cues (employees, reviews, holidays, training) sink it.
"""
import re

MAX_SALARY_LEN = 200

_CURRENCY = re.compile(r"€|\$|£|\b(?:eur|euros?|usd|gbp|d[oó]lares?|dollars?)\b", re.I)
# A money token attaches a currency or a thousands shorthand to its own number, so a bare
# count ("20 working days", "Avenida ... 15, 41005 Sevilla") is never mistaken for pay.
_MONEY_TOKEN = re.compile(
    r"(?:€|\$|£)\s*\d[\d.,']*|\d[\d.,']*\s*(?:€|\$|£|\beur\b|\beuros?\b|\busd\b|\bgbp\b|[kK]\b)|\b(?:eur|usd|gbp)\s*\d", re.I,
)
_LABEL = re.compile(r"\b(?:salario|salary|sueldo|retribuci[oó]n|remuneraci[oó]n|compensation|wage|pay|brutos?|netos?|gross)\b", re.I)
_NEGATIVE = re.compile(
    r"(?:emplead|employees?|usuarios?|users?|reviews?|rese[ñn]as?|vacaciones?|vacation|holiday|time off|paid leave|pto"
    r"|years? of experience|a[ñn]os? de experiencia|countries|pa[íi]ses|funding|revenue|facturaci[oó]n"
    r"|millones|millions?|gpus?|discount|descuento|donations?|training|formaci[oó]n|cursos?|courses?|learning|volunteer|24/7"
    r"|baja m[ée]dica|sick leave|jornada intensiva|intensive working hours|workload|working days|hiring process"
    r"|professional development|presupuesto|budget|horas?\s*(?:a la|por|/)\s*semana|hours?\s*(?:/|per)\s*week|\d+\s*%)", re.I)
_BENEFIT = re.compile(
    r"\b(?:beneficios?|benefits?|seguros?|insurance|equity|tickets?|gimnasio|gym|wellness|relocation|guarder[íi]a|childcare)\b", re.I)
_ADDRESS = re.compile(r"\b(?:avenida|avda|calle|plaza|paseo|pol[íi]gono|street|road)\b", re.I)
# One-off perks that carry a currency and a plausible amount but are not the offer's pay.
# The pay label is checked separately: "Salario base 40.000 € + bonus anual" still counts.
_PERK_PAYMENT = re.compile(
    r"\b(?:referrals?|sign[- ]?on|signing|relocation)\b|\bone[- ]time\b|\bhome[- ]?office\b|\bhomeoffice\b"
    r"|\b(?:equipment|stipend|allowances?)\b|\b(?:certificaci[oó]n|certificaciones|certificados?|certifications?)\b"
    r"|\brewards?\b|\bpremios?\b|\bperks?\b|\bwelcome (?:pack|kit)\b", re.I,
)
# (plausible range for the stated period, period cue); a yearly salary is 5-6 digits,
# an hourly rate 2-3, so the range makes "40 €/hora" and "250 €/día" valid amounts.
_PERIODS = (
    ((5, 500), re.compile(r"\b(?:horas?|hours?|hourly|hrs?)\b|/\s*h(?:ora|our)?\b", re.I)),
    ((20, 2000), re.compile(r"\b(?:d[íi]as?|days?|daily|jornada)\b", re.I)),
    ((200, 30000), re.compile(r"\b(?:mes(?:es)?|months?|monthly|mensual)\b", re.I)),
    ((6000, 1000000), re.compile(r"\b(?:a[ñn]os?|anual|annual|yearly|annually|year|yr|gross|brutos?)\b", re.I)),
)
_AMOUNT = re.compile(r"(?<![\w.])(\d{1,3}(?:[.,']\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*[kK]\b|\d+(?:[.,]\d+)?)(?![\w])")
# Thousands groups plus an optional decimal tail; a page can mix separators (`59.520.00`, `46'000`).
_GROUPED = re.compile(r"(\d{1,3}(?:[.,']\d{3})+)(?:[.,](\d{1,2}))?")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_EDGE_NOISE = re.compile(r"^[#>*_:\-\s]+|[\s*_\-]+$")
MIN_SCORE = 4  # candidates at or above this are stored when the model leaves a gap


def amount_value(raw: str) -> float:
    """Normalizes `18.000`, `18,000`, `59.520,00`, `100k` and `40` to a plain number.
    A malformed amount returns `0` instead of raising, so one odd page never stops a batch."""
    text = raw.lower().replace(" ", "")
    multiplier = 1000 if text.endswith("k") else 1
    text = text.rstrip("k")
    grouped = _GROUPED.fullmatch(text)
    if grouped:
        whole, decimals = grouped.groups()
        text = re.sub(r"[.,']", "", whole) + (f".{decimals}" if decimals else "")
    else:
        text = text.replace(",", ".")
    try:
        return float(text) * multiplier
    except ValueError:
        return 0.0


def amounts(text) -> list[float]:
    """Every money-like number in `text`, normalized for comparison."""
    return [amount_value(match.group(1)) for match in _AMOUNT.finditer(str(text or ""))]


def _period_range(unit: str):
    for period_range, pattern in _PERIODS:
        if pattern.search(unit):
            return period_range
    return None


def _is_plausible(value: float, period_range) -> bool:
    # Without a period only magnitudes that cannot be days or headcounts are accepted.
    low, high = period_range or (100, 2000000)
    return low <= value <= high


def is_salary_value(text) -> bool:
    """True only when the text states pay: an amount with a currency, a label or a pay period.

    Prose, addresses and benefits are rejected: "our hiring process lasts 20 working days",
    "Avenida ... 15, 41005 Sevilla" and "€1,200/year for your professional development"
    all carry numbers, but none of them is the salary of the offer.
    """
    value = str(text or "").strip()
    numbers = amounts(value)
    if not numbers:
        return False
    if _PERK_PAYMENT.search(value) and not _LABEL.search(value):
        return False
    if _NEGATIVE.search(value) or _ADDRESS.search(value):
        return False
    money = bool(_MONEY_TOKEN.search(value))
    if not (money or _LABEL.search(value)):
        return False
    if _BENEFIT.search(value) and not money:
        return False
    period_range = _period_range(value)
    return any(_is_plausible(number, period_range) for number in numbers)


def score_unit(unit: str, values: list[float]) -> int:
    """Ranking score of one text unit; below MIN_SCORE it is not trusted as a salary."""
    labeled = bool(_LABEL.search(unit))
    currency = bool(_CURRENCY.search(unit))
    period_range = _period_range(unit)
    score = 0
    if labeled:
        score += 3
    if currency:
        score += 2
    if period_range:
        score += 2
    if len(values) >= 2:
        score += 2
    plausible = any(_is_plausible(value, period_range) for value in values)
    score += 2 if plausible and (currency or period_range) else (1 if plausible else -2)
    if _NEGATIVE.search(unit):
        score -= 6
    if not (currency or period_range or labeled):
        score -= 2
    return score


def _units(markdown):
    for line in str(markdown or "").splitlines():
        line = " ".join(line.replace("**", "").replace("__", "").split())
        for unit in _SENTENCE_END.split(line):
            unit = _EDGE_NOISE.sub("", unit)
            if unit:
                yield unit


def _clip(unit: str, matches) -> str:
    """Keeps a readable window around the amounts when the unit is a whole paragraph."""
    if len(unit) <= MAX_SALARY_LEN:
        return unit
    start = max(0, matches[0].start() - 60)
    end = min(len(unit), matches[-1].end() + 60)
    text = unit[start:end].strip()[:MAX_SALARY_LEN]
    return text.rsplit(" ", 1)[0] if " " in text else text


def find_salary_candidates(markdown) -> list[dict]:
    """Ranked `{"text", "score"}` candidates; ties keep the offer's own order."""
    candidates = []
    for unit in _units(markdown):
        matches = list(_AMOUNT.finditer(unit))
        if not matches or not is_salary_value(unit):
            continue
        score = score_unit(unit, [amount_value(match.group(1)) for match in matches])
        candidates.append({"text": _clip(unit, matches), "score": score})
    return sorted(candidates, key=lambda candidate: -candidate["score"])


def has_salary_cue(markdown) -> bool:
    """True when the offer talks about pay, whether or not an amount could be trusted."""
    text = str(markdown or "")
    return bool(_LABEL.search(text) or _CURRENCY.search(text))
