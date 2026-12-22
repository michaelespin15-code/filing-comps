"""Turn SEC responses into two small CSV files: the facts exactly as filed, and the filing list."""
import csv
import gzip
import io
from pathlib import Path

from filing_comps import sec

DATA = Path(__file__).parent / "data"
FIRST_PERIOD_END = "2020-01-01"
FACT_COLUMNS = ["ticker", "tag", "unit", "start_date", "end_date", "value", "accession", "form", "filed"]
FILING_COLUMNS = ["ticker", "accession", "form", "filed", "url"]


def read_csv(name):
    with open(DATA / name, newline="") as handle:
        return list(csv.DictReader(handle))


def fact_rows(ticker, companyfacts, tags):
    for tag, concept in companyfacts["facts"]["us-gaap"].items():
        if tag not in tags:
            continue
        for unit, facts in concept["units"].items():
            for fact in facts:
                if fact["end"] >= FIRST_PERIOD_END:
                    yield [ticker, tag, unit, fact.get("start", ""), fact["end"], fact["val"],
                           fact["accn"], fact["form"], fact["filed"]]


def filing_rows(ticker, cik, fact_list, submissions):
    """One link per filing. Older filings missing from the recent list link to their folder."""
    recent = submissions["filings"]["recent"]
    documents = dict(zip(recent["accessionNumber"], recent["primaryDocument"]))
    filings = {row[6]: (row[7], row[8]) for row in fact_list}
    for accession, (form, filed) in sorted(filings.items()):
        folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/"
        yield [ticker, accession, form, filed, folder + documents.get(accession, "")]


def write_gzip_csv(path, columns, rows):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    path.write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))


def refresh(cache_dir, out_dir=DATA):
    tags = {row["tag"] for row in read_csv("tag_map.csv")}
    facts, filings = [], []
    for company in read_csv("companies.csv"):
        ticker, cik = company["ticker"], int(company["cik"])
        submissions = sec.get_json(sec.SUBMISSIONS_URL.format(cik=cik), cache_dir)
        if ticker not in submissions["tickers"]:
            raise SystemExit(f"SEC lists CIK {cik} as {submissions['tickers']}, not {ticker}")
        companyfacts = sec.get_json(sec.FACTS_URL.format(cik=cik), cache_dir)
        rows = list(fact_rows(ticker, companyfacts, tags))
        facts += rows
        filings += filing_rows(ticker, cik, rows, submissions)
    write_gzip_csv(Path(out_dir) / "facts.csv.gz", FACT_COLUMNS, facts)
    write_gzip_csv(Path(out_dir) / "filings.csv.gz", FILING_COLUMNS, filings)
    return len(facts), len(filings)
