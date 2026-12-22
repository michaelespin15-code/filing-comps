"""Recalculate the workbook's formulas in Python (pycel) and compare them with the SQL."""
from functools import cache

import openpyxl
import pytest

from filing_comps import workbook
from filing_comps.recalc import calculator

PRICE = 100.0
COMPS = {"C": "revenue", "F": None, "H": "debt", "I": "leases"}
RATIOS = {"D": "revenue_growth", "E": "operating_margin", "G": "ebitda_margin",
          "J": "debt_to_ebitda", "K": "lease_adjusted_leverage", "N": "ev_to_ebitda",
          "O": "price_to_earnings"}


@pytest.fixture(scope="module")
def built(db, tmp_path_factory):
    folder = tmp_path_factory.mktemp("book")
    tickers = [row[0] for row in db.execute("select ticker from companies").fetchall()]
    workbook.write(db, tickers, folder / "blank.xlsx")
    book = openpyxl.load_workbook(folder / "blank.xlsx")
    for row in range(2, len(tickers) + 2):
        book["Inputs"].cell(row, 4, PRICE)
    book.save(folder / "priced.xlsx")
    db.execute("delete from prices")
    db.executemany("insert into prices values (?, ?)", [[t, PRICE] for t in tickers])
    yield folder, tickers
    db.execute("delete from prices")


def formulas(path):
    book = openpyxl.load_workbook(path)
    return [(sheet.title, cell.coordinate) for sheet in book for row in sheet for cell in row
            if isinstance(cell.value, str) and cell.value.startswith("=")]


# Loading the workbook into pycel is the slow part, so each file is calculated once.
@cache
def calculate(path):
    excel = calculator(path)
    return {(sheet, cell): excel.evaluate(f"{sheet}!{cell}") for sheet, cell in formulas(path)}


@pytest.mark.parametrize("name", ["blank.xlsx", "priced.xlsx"])
def test_no_formula_returns_an_error(built, name):
    values = calculate(built[0] / name)
    errors = {key: v for key, v in values.items() if isinstance(v, str) and v.startswith("#")}
    assert len(values) > 2000 and not errors


def test_without_prices_the_multiples_are_blank(built):
    values = calculate(built[0] / "blank.xlsx")
    rows = range(6, 6 + len(built[1]))
    assert {values[("Comps", f"{column}{row}")] for column in "MNO" for row in rows} == {""}


def test_comps_sheet_equals_the_sql(db, built):
    folder, tickers = built
    values = calculate(folder / "priced.xlsx")
    for offset, ticker in enumerate(tickers):
        expected = workbook.rows(db, """select * from comps_inputs join ratios using
                                        (ticker, period_end) where ticker = ?""", [ticker])[0]
        for column, name in {**COMPS, **RATIOS}.items():
            if name is None:
                continue
            found = values[("Comps", f"{column}{6 + offset}")]
            if expected[name] is None:
                assert found in ("", "n.m."), (ticker, name, found)
            else:
                assert found == pytest.approx(expected[name]), (ticker, name)


def test_median_and_quartiles_cover_the_company_rows(db, built):
    folder, tickers = built
    values = calculate(folder / "priced.xlsx")
    margins = [values[("Comps", f"E{6 + n}")] for n in range(len(tickers))]
    median, lower, upper = db.execute("""select median(operating_margin),
        quantile_cont(operating_margin, 0.25), quantile_cont(operating_margin, 0.75)
        from ratios""").fetchone()
    below = 6 + len(margins)
    assert [values[("Comps", f"E{below + n}")] for n in range(3)] == pytest.approx(
        [median, lower, upper])


def test_every_quarter_on_the_financials_sheet_equals_the_sql(db, built):
    folder, tickers = built
    book = openpyxl.load_workbook(folder / "blank.xlsx")
    values = calculate(folder / "blank.xlsx")
    sheet, labels = book["Financials"], {label: item for item, label in workbook.ITEMS}
    checked, ticker, periods = 0, None, []
    for row in sheet.iter_rows():
        title = str(row[0].value or "")
        if title.endswith(")") and "(" in title and title.split("(")[-1][:-1] in tickers:
            ticker = title.split("(")[-1][:-1]
        elif title == "$ millions":
            periods = [str(cell.value or "").split() for cell in row[1:12]]
        elif title in labels and labels[title] != "ebitda":
            for cell, label in zip(row[1:12], periods):
                if not label:
                    continue
                period = label[1] if len(label) > 1 and label[1].startswith("Q") else "FY"
                expected = db.execute("""select value from line_items where ticker = ?
                    and fiscal_year = ? and period = ? and line_item = ?""",
                    [ticker, int(label[0][2:]), period, labels[title]]).fetchone()
                found = values.get(("Financials", cell.coordinate))
                if expected is None:
                    assert cell.value is None, (ticker, title, label)
                else:
                    assert found == pytest.approx(expected[0]), (ticker, title, label)
                    checked += 1
    assert checked > 1000
