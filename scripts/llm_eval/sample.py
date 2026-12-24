#!/usr/bin/env python3
"""Read-only sampling of real job offers into a labelling pool.

Uses :class:`commonlib.sql.mysqlUtil.MysqlUtil` so the connection comes from
`COMMONLIB_DB_HOST` and its discovery fallbacks (container service name, host
gateway, LAN scan) exactly like every worker. Only SELECTs run, so the live
`jobs` data is never touched.

The deterministic extractors that already ship in the project are evaluated on
the same rows, so the golden set records what the non-LLM baseline answers
before any model is measured against it.
"""
import argparse
import json
import re
from pathlib import Path

from commonlib.company.company_normalizer import normalize_company_name
from commonlib.modality_extractor import extract_modalities
from commonlib.sql.mysqlUtil import MysqlUtil

from aiEnrich.salary.salary_candidates import find_salary_candidates

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "scripts" / "llm_eval" / "golden" / "pool.json"
# Short enough to label by hand, long enough to state technologies, pay and arrangement.
MIN_CHARS = 500
MAX_CHARS = 2000
DEFAULT_COUNTS = (("Linkedin", 14), ("Indeed", 12), ("Infojobs", 12), ("Tecnoempleo", 7), ("Glassdoor", 7))
COLUMNS = ("id", "web_page", "title", "location", "company", "salary", "markdown")
# The rubbish button on the salary/hybrid_info field of the job detail writes this
# line into `comments` and nulls the field, so those rows are failures a human
# already judged. They are the most valuable cases in the set: a known wrong
# answer from this exact worker. A reason in parentheses is optional.
FAILURE_MARKER = "aienrich error:"
FAILURE_SQL = (
    f"SELECT {', '.join(COLUMNS)}, comments FROM jobs "
    f"WHERE flagged = 1 AND comments LIKE %s ORDER BY modified DESC"
)
_FAILURE_LINE = re.compile(r"aienrich error:\s*(?P<field>[a-z_]+)\s*(?:\((?P<reason>[^)]*)\))?\s*->\s*(?P<value>.*)")


def _slice_sql(wanted: int, with_salary: bool) -> str:
    """One deterministic slice: `wanted` offers of one site, with or without a stored salary.

    The site name is a query parameter, not part of the SQL text.
    """
    salary = "salary IS NOT NULL AND salary <> ''" if with_salary else "salary IS NULL OR salary = ''"
    # Ordering by a hash of the jobId keeps a re-run on the same rows without
    # relying on RAND() or on insertion order. CRC32, not MD5: MySQL 9.6 no
    # longer provides MD5.
    return (
        f"SELECT {', '.join(COLUMNS)} FROM jobs WHERE web_page = %s "
        f"AND CHAR_LENGTH(markdown) BETWEEN %s AND %s AND ({salary}) "
        f"ORDER BY CRC32(CONCAT(jobId, %s)) LIMIT {int(wanted)}"
    )


def sample(counts=DEFAULT_COUNTS) -> tuple[list[tuple], list[tuple]]:
    """Stratified sample plus every human-flagged enrichment failure."""
    rows: list[tuple] = []
    with MysqlUtil() as db:
        for site, wanted in counts:
            with_salary = max(1, wanted // 2)
            for wanted_in_slice, has_salary in ((with_salary, True), (wanted - with_salary, False)):
                params = (site, MIN_CHARS, MAX_CHARS, f"llm-eval-{site}-{has_salary}")
                rows.extend(db.fetchAll(_slice_sql(wanted_in_slice, has_salary), params))
        return rows, db.fetchAll(FAILURE_SQL, (f"%{FAILURE_MARKER}%",))


def _text(value) -> str:
    """Blob columns arrive as bytes on some drivers, as str on others."""
    return value.decode("utf-8") if isinstance(value, bytes) else str(value or "")


def rejected_fields(comments) -> list[dict]:
    """The `aienrich error: field (reason) -> value` lines a human wrote."""
    found = []
    for line in _text(comments).splitlines():
        match = _FAILURE_LINE.search(line)
        if match:
            found.append({
                "field": match.group("field").strip(),
                "reason": (match.group("reason") or "").strip() or None,
                "rejected_value": match.group("value").strip(),
            })
    return found


def to_case(row: tuple) -> dict:
    job_id, source, title, location, company, salary, markdown = row[:7]
    text = _text(markdown)
    candidates = find_salary_candidates(text)
    return {
        "id": f"{source.lower()}-{job_id}",
        "source": source,
        "input": {"title": title, "location": location, "markdown": text},
        "stored": {"company": company, "salary": salary},
        "deterministic": {
            "modality": extract_modalities(title, location, text),
            "salary": candidates[0]["text"] if candidates else None,
            "company": normalize_company_name(company) or None,
        },
        "rejected": rejected_fields(row[7]) if len(row) > 7 else [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    sampled, failures = sample()
    # Keyed by id: a flagged failure can already be in the stratified slice, and
    # then its `rejected` record is what makes it a known-bad case.
    cases = {}
    for row in sampled:
        case = to_case(row)
        cases[case["id"]] = case
    for row in failures:
        case = to_case(row)
        if case["rejected"]:
            cases.setdefault(case["id"], case)["rejected"] = case["rejected"]
    cases = list(cases.values())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {"length_band": [MIN_CHARS, MAX_CHARS], "cases": cases}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} sampled offers to {out}")


if __name__ == "__main__":
    main()
