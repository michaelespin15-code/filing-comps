"""Draw the values to check, before any output exists. Fixed seed, so the list can be re-drawn."""
import csv
import random
from pathlib import Path

SEED = 20261222
COMPANIES = ["MCD", "SBUX", "CMG", "YUM", "DRI", "DPZ", "TXRH", "WEN", "WING", "SHAK"]
FISCAL_YEARS = [2022, 2023, 2024]
LINE_ITEMS = [
    "revenue", "operating_income", "depreciation_amortization", "net_income", "total_debt",
    "operating_lease_liabilities", "cash", "diluted_shares", "capital_spending",
    "operating_cash_flow",
]


def draw():
    keys = [(t, y, item) for t in COMPANIES for y in FISCAL_YEARS for item in LINE_ITEMS]
    picked = random.Random(SEED).sample(keys, 90)
    return [("first", *k) for k in picked[:60]] + [("fresh", *k) for k in picked[60:]]


def main():
    with open(Path(__file__).with_name("sample.csv"), "w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["draw", "ticker", "fiscal_year", "line_item"])
        writer.writerows(draw())


if __name__ == "__main__":
    main()
