"""Compare the values read from the filing documents with what the models answer.

Each value is compared with the models run as of the day that document was filed.
"""
import csv
from datetime import date
from pathlib import Path

from filing_comps import warehouse

PROOF = Path(__file__).parent


def tool_value(db, row):
    found = db.execute("""select value from line_items where ticker = ? and fiscal_year = ?
                          and period = 'FY' and line_item = ?""",
                       [row["ticker"], int(row["fiscal_year"]), row["line_item"]]).fetchone()
    return found[0] if found else None


def verdict(reading, answer):
    """A line that is absent from the statement matches only a missing or zero answer."""
    if reading == "none":
        return "match" if not answer else "mismatch"
    if answer is None:
        return "mismatch"
    return "match" if abs(float(reading) - answer) <= 0.0005 * abs(float(reading)) else "mismatch"


def score(readings):
    databases, results = {}, []
    for row in readings:
        if not row["value"]:
            results.append({**row, "tool_value": "", "result": "not read"})
            continue
        if row["filed"] not in databases:
            databases[row["filed"]] = warehouse.build(as_of=date.fromisoformat(row["filed"]))
        answer = tool_value(databases[row["filed"]], row)
        results.append({**row, "tool_value": "" if answer is None else f"{answer:.10g}",
                        "result": verdict(row["value"], answer)})
    return results


def summary(results):
    lines = []
    for draw in ("first", "fresh"):
        rows = [r for r in results if r["draw"] == draw]
        read = [r for r in rows if r["result"] != "not read"]
        matched = [r for r in read if r["result"] == "match"]
        lines.append(f"{draw}: {len(matched)} of {len(read)} read values match "
                     f"({len(rows) - len(read)} of {len(rows)} drawn values not read)")
    return "\n".join(lines)


def main(out="results.csv"):
    with open(PROOF / "readings.csv", newline="") as handle:
        results = score(list(csv.DictReader(handle)))
    with open(PROOF / out, "w", newline="") as handle:
        writer = csv.DictWriter(handle, list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print(summary(results))
    for row in results:
        if row["result"] == "mismatch":
            print(row["draw"], row["ticker"], row["fiscal_year"], row["line_item"],
                  "read", row["value"], "tool", row["tool_value"] or "missing")


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:])
