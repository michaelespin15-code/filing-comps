"""Load the filed facts into DuckDB and run the .sql models in order."""
from datetime import date
from pathlib import Path

import duckdb

from filing_comps.snapshot import DATA

MODELS = Path(__file__).parent / "sql"


def build(as_of=None, tickers=None, prices=None, data_dir=DATA, database=":memory:"):
    db = duckdb.connect(database)
    load(db, Path(data_dir), tickers)
    db.execute("create or replace table params as select cast(? as date) as as_of",
               [as_of or date.today()])
    db.execute("create or replace table prices (ticker varchar, price double)")
    for ticker, price in (prices or {}).items():
        db.execute("insert into prices values (?, ?)", [ticker, price])
    for model in sorted(MODELS.glob("*.sql")):
        db.execute(model.read_text())
    return db


def load(db, data_dir, tickers):
    facts = str(data_dir / "facts.csv.gz")
    db.execute(
        "create or replace table raw_facts as select * from read_csv(?, header=true, columns={"
        "'ticker':'varchar','tag':'varchar','unit':'varchar','start_date':'date',"
        "'end_date':'date','value':'double','accession':'varchar','form':'varchar',"
        "'filed':'date'})", [facts])
    if tickers:
        db.execute("delete from raw_facts where not list_contains(?, ticker)", [list(tickers)])
    db.execute("create or replace table filings as select * from read_csv(?, header=true)",
               [str(data_dir / "filings.csv.gz")])
    db.execute("create or replace table tag_map as select * from read_csv(?, header=true)",
               [str(DATA / "tag_map.csv")])
    db.execute("create or replace table companies as select * from read_csv(?, header=true)",
               [str(DATA / "companies.csv")])
