import argparse
from datetime import date

from filing_comps import snapshot, warehouse, workbook


def known_tickers():
    return [company["ticker"] for company in snapshot.read_csv("companies.csv")]


def build(args):
    tickers = [ticker.upper() for ticker in args.tickers]
    unknown = sorted(set(tickers) - set(known_tickers()))
    if unknown:
        raise SystemExit(f"Not in companies.csv: {', '.join(unknown)}. Add ticker and CIK there, "
                         "then run: filing-comps fetch")
    db = warehouse.build(as_of=args.as_of, tickers=tickers)
    found = {row[0] for row in db.execute("select ticker from latest_quarter").fetchall()}
    if set(tickers) - found:
        raise SystemExit(f"Nothing filed by {args.as_of} for: "
                         f"{', '.join(sorted(set(tickers) - found))}")
    workbook.write(db, tickers, args.out)
    print(f"Wrote {args.out} for {len(tickers)} companies")


def fetch(args):
    facts, filings = snapshot.refresh(args.cache)
    print(f"Saved {facts} facts from {filings} filings")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="filing-comps")
    commands = parser.add_subparsers(required=True)
    make = commands.add_parser("build", help="write a comps workbook from the saved filings")
    make.add_argument("tickers", nargs="+")
    make.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    make.add_argument("--out", default="comps.xlsx")
    make.set_defaults(run=build)
    pull = commands.add_parser("fetch", help="download the filings again from data.sec.gov")
    pull.add_argument("--cache", default=".sec-cache")
    pull.set_defaults(run=fetch)
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
