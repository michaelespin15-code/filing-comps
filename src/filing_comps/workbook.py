"""Write the workbook. Filed numbers are typed once, on the Filed sheet; all else is a formula."""
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BLUE = Font(color="0000FF")
BOLD = Font(bold=True)
TITLE = Font(bold=True, size=14)
DERIVED = Font(italic=True)
NOTE = Font(italic=True, size=9, color="595959")
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(bold=True, color="FFFFFF")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
RULE = Border(top=Side(style="thin", color="808080"))

MILLIONS = '#,##0,,;(#,##0,,);"0"'
SHARES = '#,##0.0,,'
PERCENT = '0.0%;-0.0%'
MULTIPLE = '0.0"x";-0.0"x"'
DOLLARS = '$#,##0.00'

ITEMS = [
    ("revenue", "Revenue"), ("operating_income", "Operating income"),
    ("depreciation_amortization", "Depreciation and amortization"), ("ebitda", "EBITDA"),
    ("net_income", "Net income"), ("operating_lease_cost", "Operating lease cost"),
    ("operating_cash_flow", "Operating cash flow"), ("capital_spending", "Capital spending"),
    ("cash", "Cash"), ("total_debt", "Total debt"),
    ("operating_lease_liabilities", "Operating lease liabilities"),
    ("diluted_shares", "Diluted shares (millions)"),
]
NOT_SUMMED = {"cash", "total_debt", "operating_lease_liabilities", "diluted_shares"}
YEAR_COLUMNS = 3
QUARTER_COLUMNS = 8
FIRST_COLUMN = 2
TTM = FIRST_COLUMN + YEAR_COLUMNS + QUARTER_COLUMNS
PRIOR_TTM = TTM + 1


def rows(db, sql, params=()):
    result = db.execute(sql, list(params))
    names = [column[0] for column in result.description]
    return [dict(zip(names, row)) for row in result.fetchall()]


def header(sheet, row, labels):
    for column, label in enumerate(labels, 1):
        cell = sheet.cell(row, column, label)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(wrap_text=True, vertical="center",
                                   horizontal="left" if column == 1 else "right")


def widths(sheet, values):
    for column, width in enumerate(values, 1):
        sheet.column_dimensions[get_column_letter(column)].width = width


def printable(sheet, freeze):
    sheet.freeze_panes = freeze
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.sheet_view.showGridLines = False


def write_filed(sheet, db):
    """Returns where each fact landed, so formulas can point at it."""
    header(sheet, 1, ["Company", "XBRL tag", "Period start", "Period end", "Value as filed",
                      "Unit", "Form", "Filed", "Accession", "Source", "Later restated"])
    facts = rows(db, """
        with used as (
            select fact_id from line_terms
            union select unnest(quarter_facts) from tie_outs
            union select total_fact from tie_outs)
        select f.*, s.url from facts_current f join used using (fact_id)
        left join filings s on s.ticker = f.ticker and s.accession = f.accession
        order by f.ticker, f.tag, f.end_date, f.days""")
    cells, links = {}, {}
    for row, fact in enumerate(facts, 2):
        values = [fact["ticker"], fact["tag"], fact["start_date"], fact["end_date"],
                  fact["value"], fact["unit"], fact["form"], fact["filed"], fact["accession"],
                  "open filing", "yes" if fact["restated"] else ""]
        for column, value in enumerate(values, 1):
            sheet.cell(row, column, value)
        sheet.cell(row, 3).number_format = sheet.cell(row, 4).number_format = "yyyy-mm-dd"
        sheet.cell(row, 8).number_format = "yyyy-mm-dd"
        sheet.cell(row, 5).number_format = "#,##0"
        sheet.cell(row, 5).font = BLUE
        sheet.cell(row, 10).hyperlink = fact["url"]
        sheet.cell(row, 10).style = "Hyperlink"
        cells[fact["fact_id"]] = f"Filed!$E${row}"
        links[fact["fact_id"]] = fact["url"]
    widths(sheet, [9, 62, 13, 13, 18, 8, 8, 12, 22, 12, 13])
    sheet.auto_filter.ref = f"A1:K{len(facts) + 1}"
    printable(sheet, "A2")
    return cells, links


def signed_sum(terms, cells):
    parts = [("-" if term["sign"] < 0 else "+") + cells[term["fact_id"]]
             + (f"*{term['scale']}" if term["scale"] != 1 else "") for term in terms]
    return "=" + "".join(parts).lstrip("+")


def company_periods(db, ticker):
    latest = rows(db, "select quarter_index from latest_quarter where ticker = ?", [ticker])[0]
    newest = latest["quarter_index"]
    quarters = [(index // 4, f"Q{index % 4 + 1}")
                for index in range(newest - QUARTER_COLUMNS + 1, newest + 1)]
    closed = rows(db, """select distinct fiscal_year from line_items
                         where ticker = ? and period = 'FY' and line_item = 'revenue'
                         order by 1 desc limit ?""", [ticker, YEAR_COLUMNS])
    years = [(row["fiscal_year"], "FY") for row in reversed(closed)]
    return [None] * (YEAR_COLUMNS - len(years)) + years + quarters


def period_label(db, ticker, period):
    if period is None:
        return ""
    year, name = period
    long_year = rows(db, """select 1 from fiscal_years
                            where ticker = ? and fiscal_year = ? and has_53_weeks""",
                     [ticker, year])
    label = f"FY{year}" if name == "FY" else f"FY{year} {name}"
    return label + (" (53 wk)" if long_year else "")


def write_company_block(sheet, db, company, top, cells, links):
    """One company's rows. Returns {line_item: row} for the Comps formulas."""
    ticker = company["ticker"]
    periods = company_periods(db, ticker)
    sheet.cell(top, 1, f"{company['name']} ({ticker})").font = TITLE
    header(sheet, top + 1, ["$ millions"] + [period_label(db, ticker, p) for p in periods]
           + ["Last 12 months", "Prior 12 months"])
    item_rows = {item: top + 2 + offset for offset, (item, _) in enumerate(ITEMS)}
    terms = {}
    for term in rows(db, "select * from line_terms where ticker = ? order by sign desc, fact_id",
                     [ticker]):
        key = (term["line_item"], term["fiscal_year"], term["period"])
        terms.setdefault(key, []).append(term)
    for item, label in ITEMS:
        row = item_rows[item]
        sheet.cell(row, 1, label)
        number_format = SHARES if item == "diluted_shares" else MILLIONS
        for column, period in enumerate(periods, FIRST_COLUMN):
            cell = sheet.cell(row, column)
            cell.number_format = number_format
            if item == "ebitda":
                letter = get_column_letter(column)
                income = f"{letter}{item_rows['operating_income']}"
                da = f"{letter}{item_rows['depreciation_amortization']}"
                cell.value = f'=IF(COUNT({income},{da})<2,"",{income}+{da})'
            elif period and (item, *period) in terms:
                used = terms[(item, *period)]
                cell.value = signed_sum(used, cells)
                cell.hyperlink = links[used[0]["fact_id"]]
                if used[0]["source"] == "derived":
                    cell.font = DERIVED
        if item not in NOT_SUMMED:
            last = TTM - 1
            for column, end in ((TTM, last), (PRIOR_TTM, last - 4)):
                span = f"{get_column_letter(end - 3)}{row}:{get_column_letter(end)}{row}"
                cell = sheet.cell(row, column, f'=IF(COUNT({span})<4,"",SUM({span}))')
                cell.number_format = number_format
                cell.font = BOLD
    return item_rows


def write_financials(sheet, db, companies, cells, links):
    sheet.cell(1, 1, "Click a number to open its filing. Italic: derived by subtracting one "
                     "year-to-date filing from the next. Blank: not found under a mapped tag.")
    sheet.cell(1, 1).font = NOTE
    blocks, top = {}, 3
    for company in companies:
        blocks[company["ticker"]] = write_company_block(sheet, db, company, top, cells, links)
        top += len(ITEMS) + 3
    widths(sheet, [30] + [13] * (PRIOR_TTM - 1))
    printable(sheet, "B2")
    return blocks


def write_inputs(sheet, companies):
    header(sheet, 1, ["Ticker", "Company", "Business model", "Share price ($)",
                      "Total debt ($) if not tagged",
                      "One-off gain in 12-month operating income ($), to remove"])
    for row, company in enumerate(companies, 2):
        for column, key in enumerate(["ticker", "name", "model"], 1):
            sheet.cell(row, column, company[key])
        for column, number_format in ((4, DOLLARS), (5, "#,##0"), (6, "#,##0")):
            cell = sheet.cell(row, column)
            cell.fill, cell.font, cell.number_format = INPUT_FILL, BLUE, number_format
    note = sheet.cell(len(companies) + 3, 1,
                      "Fill the yellow cells. Prices ship blank: no free licensed source. "
                      "Enter debt (including 0) only after reading the balance sheet. "
                      "Enter a gain only after reading what it was.")
    note.font = NOTE
    sheet.row_dimensions[1].height = 45
    widths(sheet, [9, 24, 34, 18, 28, 32])
    printable(sheet, "B2")


COMPS_HEADINGS = [
    "Company", "Quarter ended", "Revenue $M (12 mo)", "Revenue growth", "Operating margin",
    "EBITDA $M", "EBITDA margin", "Total debt $M", "Lease liabilities $M", "Debt / EBITDA",
    "Lease-adjusted leverage", "Share price", "Enterprise value $M",
    "EV / EBITDA", "P/E", "53-week year", "Check first",
]
COMPS_FORMATS = [None, "yyyy-mm-dd", MILLIONS, PERCENT, PERCENT, MILLIONS, PERCENT, MILLIONS,
                 MILLIONS, MULTIPLE, MULTIPLE, DOLLARS, MILLIONS, MULTIPLE, MULTIPLE, None, None]
STATISTICS = [("Median", "MEDIAN({})"), ("Lower quartile", "QUARTILE({},1)"),
              ("Upper quartile", "QUARTILE({},3)")]
STATISTIC_COLUMNS = "DEGJKNO"
COMPS_HEADER_ROW = 6


def quarter_name(quarter):
    return f"FY{quarter['fiscal_year']} {quarter['period']}"


def flagged_quarters(db, ticker):
    """Unusual quarters that sit inside the 12 months the Comps sheet adds up."""
    return rows(db, """select * from unusual_quarters where ticker = ? and in_last_12_months
                       order by quarter_index""", [ticker])


def check_first(quarters, input_row):
    names = ", ".join(quarter_name(quarter) for quarter in quarters)
    both = f"{names} (adjusted)" if names else "adjusted"
    return f'=IF(COUNT(Inputs!$F${input_row})=1,"{both}","{names}")'


def comps_formulas(block, input_row, row):
    ttm, prior = get_column_letter(TTM), get_column_letter(PRIOR_TTM)
    newest = get_column_letter(TTM - 1)

    def at(item, column=ttm):
        return f"Financials!${column}${block[item]}"

    def when(cells, expression):
        return f'=IF(COUNT({",".join(cells)})<{len(cells)},"",{expression})'

    debt, leases = f"H{row}", f"I{row}"
    revenue, ebitda, price = f"C{row}", f"F{row}", f"L{row}"
    shares, cash = at("diluted_shares", newest), at("cash", newest)
    year_shares = at("diluted_shares", get_column_letter(FIRST_COLUMN + YEAR_COLUMNS - 1))
    # Q4 has no filed share count; fall back to the fiscal year that just closed.
    shares = f'IF(COUNT({shares})=1,{shares},{year_shares})'
    market = f"{price}*{shares}"
    typed_debt = f"Inputs!$E${input_row}"
    filed_debt = at("total_debt", newest)
    leverage_inputs = [debt, leases, ebitda, at("operating_lease_cost")]
    typed_gain = f"Inputs!$F${input_row}"
    gain = f"IF(COUNT({typed_gain})=1,{typed_gain},0)"
    return {
        "C": when([at("revenue")], at("revenue")),
        "D": when([at("revenue"), at("revenue", prior)],
                  f"{at('revenue')}/{at('revenue', prior)}-1"),
        "E": when([at("operating_income"), revenue], f"({at('operating_income')}-{gain})/{revenue}"),
        "F": when([at("ebitda")], f"{at('ebitda')}-{gain}"),
        "G": when([ebitda, revenue], f"{ebitda}/{revenue}"),
        "H": f'=IF(COUNT({filed_debt})=1,{filed_debt},IF(COUNT({typed_debt})=1,{typed_debt},""))',
        "I": when([at("operating_lease_liabilities", newest)],
                  at("operating_lease_liabilities", newest)),
        "J": when([debt, ebitda], f"{debt}/{ebitda}"),
        "K": when(leverage_inputs,
                  f"({debt}+{leases})/({ebitda}+{leverage_inputs[3]})"),
        "L": when([f"Inputs!$D${input_row}"], f"Inputs!$D${input_row}"),
        "M": f'=IF(COUNT({price},{debt},{cash})<3,"",{market}+{debt}-{cash})',
        "N": when([f"M{row}", ebitda], f"M{row}/{ebitda}"),
        "O": f'=IF(COUNT({price},{at("net_income")})<2,"",'
             f'IF({at("net_income")}<=0,"n.m.",{market}/{at("net_income")}))',
    }


def write_comps(sheet, db, companies, blocks):
    sheet.cell(1, 1, "Comparable companies, trailing twelve months").font = TITLE
    sheet.cell(2, 1, f"Built from SEC filings made on or before {as_of(db)}. EBITDA is operating "
                     "income plus depreciation and amortization.").font = NOTE
    sheet.cell(3, 1, "Leases are shown separately and are not in debt, EV or Debt / EBITDA. "
                     "Blank means an input was not found. Not investment advice.").font = NOTE
    sheet.cell(4, 1, "Lease-adjusted leverage is (debt + leases) / (EBITDA + operating lease cost). "
                     "53-week year: one falls in the 24 months compared.").font = NOTE
    sheet.cell(5, 1, "Check first: a quarter whose margin is far from a year earlier; see Checks. "
                     "A gain typed on Inputs leaves margins, EBITDA and its multiples, "
                     "not P/E.").font = NOTE
    header(sheet, COMPS_HEADER_ROW, COMPS_HEADINGS)
    sheet.row_dimensions[COMPS_HEADER_ROW].height = 45
    first = COMPS_HEADER_ROW + 1
    for offset, company in enumerate(companies):
        row, ticker = first + offset, company["ticker"]
        latest = rows(db, "select * from latest_quarter where ticker = ?", [ticker])[0]
        long_year = rows(db, """select 1 from fiscal_years where ticker = ? and has_53_weeks
                                and year_end > cast(? as date) - interval 735 day""",
                         [ticker, latest["period_end"]])
        sheet.cell(row, 1, company["name"])
        sheet.cell(row, 2, latest["period_end"])
        sheet.cell(row, 16, "yes" if long_year else "")
        sheet.cell(row, 17, check_first(flagged_quarters(db, ticker), offset + 2))
        for column, formula in comps_formulas(blocks[ticker], offset + 2, row).items():
            sheet[f"{column}{row}"] = formula
    last = first + len(companies) - 1
    for offset, (label, function) in enumerate(STATISTICS):
        row = last + 1 + offset
        sheet.cell(row, 1, label).font = BOLD
        for column in STATISTIC_COLUMNS:
            formula = function.format(f"{column}{first}:{column}{last}")
            sheet[f"{column}{row}"] = f'=IF(COUNT({column}{first}:{column}{last})=0,"",{formula})'
    for column in range(1, len(COMPS_HEADINGS) + 1):
        for row in range(first, last + 4):
            cell = sheet.cell(row, column)
            if COMPS_FORMATS[column - 1]:
                cell.number_format = COMPS_FORMATS[column - 1]
            if column > 1:
                cell.alignment = Alignment(horizontal="right")
        sheet.cell(last + 1, column).border = RULE
    widths(sheet, [22, 13, 12, 10, 10, 10, 10, 10, 11, 10, 16, 9, 12, 9, 8, 13, 24])
    printable(sheet, f"B{COMPS_HEADER_ROW + 1}")


FLAG_HEADINGS = ["Company", "Unusual quarter in the last 12 months",
                 "Operating income / revenue", "Same quarter a year earlier",
                 "Net income / revenue", "Same quarter a year earlier"]


def quarter_ratio(block, item, index, newest):
    """A formula over the Financials cells of one quarter, by its quarter_index."""
    column = get_column_letter(TTM - 1 - (newest - index))
    top, bottom = f"Financials!{column}{block[item]}", f"Financials!{column}{block['revenue']}"
    return f'=IF(COUNT({top},{bottom})<2,"",{top}/{bottom})'


def write_flags(sheet, db, companies, blocks, top):
    """Returns the first free row below the list."""
    header(sheet, top, FLAG_HEADINGS)
    sheet.row_dimensions[top].height = 30
    row = top
    for company in companies:
        ticker = company["ticker"]
        newest = rows(db, "select * from latest_quarter where ticker = ?",
                      [ticker])[0]["quarter_index"]
        for quarter in flagged_quarters(db, ticker):
            row += 1
            sheet.cell(row, 1, ticker)
            sheet.cell(row, 2, quarter_name(quarter))
            column = 3
            for item in ["operating_income", "net_income"]:
                for index in [quarter["quarter_index"], quarter["quarter_index"] - 4]:
                    cell = sheet.cell(row, column,
                                      quarter_ratio(blocks[ticker], item, index, newest))
                    cell.number_format = PERCENT
                    column += 1
    if row == top:
        row += 1
        sheet.cell(row, 1, "None")
    note = sheet.cell(row + 1, 1, "Either of the two quarters can be the unusual one. Read the "
                                  "filing before adjusting anything.")
    note.font = NOTE
    return row + 3


def write_checks(sheet, db, companies, blocks, cells):
    header(sheet, 1, ["Company", "Blank cells in the newest quarter", "Quarter tie-outs",
                      "Tie-outs that fail"])
    ties = rows(db, "select * from tie_outs order by ticker, tag, fiscal_year, quarters")
    first_tie = write_flags(sheet, db, companies, blocks, len(companies) + 3)
    last_tie = first_tie + max(len(ties), 1)
    newest = get_column_letter(TTM - 1)
    for row, company in enumerate(companies, 2):
        block = blocks[company["ticker"]]
        span = f"Financials!{newest}{min(block.values())}:{newest}{max(block.values())}"
        sheet.cell(row, 1, company["ticker"])
        sheet.cell(row, 2, f"=COUNTBLANK({span})")
        sheet.cell(row, 3, f"=COUNTIF($A${first_tie + 1}:$A${last_tie},A{row})")
        sheet.cell(row, 4, f'=COUNTIFS($A${first_tie + 1}:$A${last_tie},A{row},'
                           f'$G${first_tie + 1}:$G${last_tie},"no")')
    header(sheet, first_tie, ["Company", "XBRL tag (fiscal year, quarters)",
                              "Sum of filed quarters", "Filed year to date", "Difference",
                              "Allowed", "Ties"])
    for row, tie in enumerate(ties, first_tie + 1):
        sheet.cell(row, 1, tie["ticker"])
        sheet.cell(row, 2, f"{tie['tag']} (FY{tie['fiscal_year']}, {tie['quarters']})")
        sheet.cell(row, 3, "=" + "+".join(cells[fact] for fact in tie["quarter_facts"]))
        sheet.cell(row, 4, f"={cells[tie['total_fact']]}")
        sheet.cell(row, 5, f"=C{row}-D{row}")
        sheet.cell(row, 6, f"=MAX(1000000,0.001*ABS(D{row}))")
        sheet.cell(row, 7, f'=IF(ABS(E{row})<=F{row},"yes","no")')
        for column in range(3, 7):
            sheet.cell(row, column).number_format = "#,##0"
    widths(sheet, [10, 66, 22, 20, 14, 12, 8])
    printable(sheet, "A2")


def as_of(db):
    return db.execute("select as_of from params").fetchone()[0]


def write(db, tickers, path):
    order = {ticker: position for position, ticker in enumerate(tickers)}
    companies = sorted((c for c in rows(db, "select * from companies") if c["ticker"] in order),
                       key=lambda company: order[company["ticker"]])
    book = Workbook()
    comps = book.active
    comps.title = "Comps"
    inputs, financials, filed, checks = (book.create_sheet(name)
                                         for name in ["Inputs", "Financials", "Filed", "Checks"])
    cells, links = write_filed(filed, db)
    blocks = write_financials(financials, db, companies, cells, links)
    write_inputs(inputs, companies)
    write_comps(comps, db, companies, blocks)
    write_checks(checks, db, companies, blocks, cells)
    book.properties.creator = "filing-comps"
    book.properties.created = book.properties.modified = datetime.combine(as_of(db),
                                                                          datetime.min.time())
    book.save(path)
