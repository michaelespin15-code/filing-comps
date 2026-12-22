import pytest

from filing_comps import warehouse


@pytest.fixture(scope="session")
def db():
    """The models over the saved filings, as of the day the snapshot was taken."""
    return warehouse.build(as_of="2026-12-22")


@pytest.fixture(scope="session")
def answer(db):
    def one(ticker, fiscal_year, period, line_item, database=db):
        row = database.execute(
            """select value from line_items where ticker = ? and fiscal_year = ?
               and period = ? and line_item = ?""",
            [ticker, fiscal_year, period, line_item]).fetchone()
        return row[0] if row else None
    return one
