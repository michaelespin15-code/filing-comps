"""Print every number the README quotes. Writes proof/numbers.txt."""
from pathlib import Path

from score import score, summary

from filing_comps import warehouse

PROOF = Path(__file__).parent


def table(db, sql):
    result = db.execute(sql)
    lines = [" | ".join(column[0] for column in result.description)]
    lines += [" | ".join("-" if v is None else str(v) for v in row) for row in result.fetchall()]
    return "\n".join(lines)


def main():
    import csv
    db = warehouse.build(as_of="2026-12-22")
    with open(PROOF / "readings.csv", newline="") as handle:
        results = score(list(csv.DictReader(handle)))
    sections = [
        "Second reading of the filings, current mapping", summary(results),
        "\nTie-outs: filed quarters added up against the filed year-to-date total",
        table(db, """select quarters, count(*) as checked, count(*) filter (not ties) as failed
                     from tie_outs group by quarters order by quarters"""),
        "\nThe failures",
        table(db, """select ticker, tag, fiscal_year, quarters, sum_of_quarters, filed_total
                     from tie_outs where not ties order by ticker, tag, quarters"""),
        "\nLeverage, latest closed fiscal year (proof/finding.sql)",
        table(db, (PROOF / "finding.sql").read_text()),
    ]
    text = "\n".join(sections) + "\n"
    (PROOF / "numbers.txt").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
