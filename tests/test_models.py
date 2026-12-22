from filing_comps import warehouse

M = 1_000_000


def test_a_fact_repeated_in_later_filings_is_kept_once_and_credited_to_the_first(db):
    where = """ticker = 'SBUX' and tag = 'Revenues' and end_date = '2022-10-02'
               and start_date = '2021-10-04'"""
    assert db.execute(f"select count(*) from raw_facts where {where}").fetchone()[0] == 3
    assert db.execute(f"select value, filed::varchar from facts_current where {where}"
                      ).fetchall() == [(32250.3 * M, "2022-11-18")]


def test_as_of_reproduces_shares_from_before_chipotles_50_for_1_split(db, answer):
    before = warehouse.build(as_of="2024-03-01")
    assert answer("CMG", 2023, "FY", "diluted_shares", before) == 27_710_000
    assert answer("CMG", 2023, "FY", "diluted_shares") == 1_385_500_000
    assert db.execute("""select first_value, value, restated from facts_current
        where ticker = 'CMG' and tag = 'WeightedAverageNumberOfDilutedSharesOutstanding'
        and start_date = '2023-01-01' and end_date = '2023-12-31'"""
                      ).fetchone() == (27_710_000, 1_385_500_000, True)


def test_q4_is_the_year_less_nine_months(db, answer):
    year = answer("SBUX", 2024, "FY", "revenue")
    assert year == 36176.2 * M
    # The filed nine months, which is 0.1 million off the three quarters added up.
    assert answer("SBUX", 2024, "Q4", "revenue") == year - 27102.3 * M
    assert db.execute("""select derived from line_items where ticker = 'SBUX'
        and fiscal_year = 2024 and period = 'Q4' and line_item = 'revenue'""").fetchone()[0]


def test_cash_flow_quarters_come_from_year_to_date_filings(answer):
    quarters = [answer("SHAK", 2024, f"Q{n}", "operating_cash_flow") for n in range(1, 5)]
    assert round(sum(quarters)) == 171_155_000
    assert max(quarters) < 171_155_000 / 2


def test_a_quarter_and_a_year_to_date_under_one_tag_are_not_confused(db):
    values = db.execute("""select basis, value from flow_facts where ticker = 'SBUX'
        and tag = 'Revenues' and fiscal_year = 2024 and quarter_no = 2 order by basis""").fetchall()
    assert [basis for basis, _ in values] == ["quarter", "ytd"]
    assert values[0][1] < values[1][1]


def test_fiscal_years_follow_the_company_not_the_calendar(db):
    def year(ticker, fiscal_year):
        return db.execute("""select year_end::varchar, has_53_weeks from fiscal_years
            where ticker = ? and fiscal_year = ?""", [ticker, fiscal_year]).fetchone()
    assert year("SBUX", 2021) == ("2021-10-03", True)
    assert year("SBUX", 2022) == ("2022-10-02", False)
    assert year("SBUX", 2023) == ("2023-10-01", False)
    # Domino's year that ended on 1 January 2023 is its 2022.
    assert year("DPZ", 2022) == ("2023-01-01", False)
    assert db.execute("""select count(*) from (select ticker, fiscal_year from fiscal_years
        group by 1, 2 having count(*) > 1)""").fetchone()[0] == 0


def test_a_company_that_changes_tag_still_has_every_year(db):
    found = db.execute("""select fiscal_year, tags from line_items where ticker = 'TXRH'
        and line_item = 'net_income' and period = 'FY' and fiscal_year in (2022, 2023)
        order by 1""").fetchall()
    assert found == [(2022, "NetIncomeLoss"),
                     (2023, "NetIncomeLossAvailableToCommonStockholdersBasic")]


def test_what_was_not_filed_stays_missing(db):
    # Yum's 2024 report gives no current lease liability, so there is no total yet.
    early = warehouse.build(as_of="2025-06-30", tickers=["YUM"])
    assert early.execute("""select count(*) from line_items where fiscal_year = 2024
        and period = 'FY' and line_item = 'operating_lease_liabilities'""").fetchone()[0] == 0
    assert db.execute("select debt from comps_inputs where ticker = 'CMG'").fetchone()[0] is None
    assert db.execute("select debt_to_ebitda from ratios where ticker = 'CMG'"
                      ).fetchone()[0] is None


def test_mcdonalds_depreciation_is_the_cash_flow_total(answer):
    assert answer("MCD", 2024, "FY", "depreciation_amortization") == 2097 * M


def test_mcdonalds_share_count_filed_in_millions_is_scaled(answer):
    assert answer("MCD", 2024, "FY", "diluted_shares") == 721.9 * M


def test_trailing_twelve_months_needs_four_consecutive_quarters(db):
    assert db.execute("""select count(*) from ttm t where value is not null and (
        select count(*) from quarters q where q.ticker = t.ticker and q.line_item = t.line_item
        and q.quarter_index between t.quarter_index - 3 and t.quarter_index) <> 4"""
                      ).fetchone()[0] == 0


def test_filed_quarters_add_up_to_filed_totals_except_two_known_cases(db):
    total, failed = db.execute("""select count(*), count(*) filter (not ties)
        from tie_outs""").fetchone()
    assert (total, failed) == (664, 2)


def test_a_year_dated_two_ways_is_not_counted_twice(answer):
    assert answer("DPZ", 2022, "FY", "revenue") == 4537.158 * M


def test_only_the_quarters_beyond_the_gap_are_flagged(db):
    found = db.execute("""select ticker, fiscal_year, period from unusual_quarters
                          order by ticker, quarter_index""").fetchall()
    assert found == [("DRI", 2021, "Q4"), ("SBUX", 2021, "Q3"), ("WING", 2025, "Q1"),
                     ("WING", 2026, "Q1"), ("YUM", 2026, "Q3")]


def test_income_above_revenue_is_flagged_without_a_year_earlier_quarter():
    alone = warehouse.build(as_of="2026-12-22", tickers=["YUM"])
    alone.execute("delete from quarters where not (fiscal_year = 2026 and period = 'Q3')")
    alone.execute((warehouse.MODELS / "09_unusual_quarters.sql").read_text())
    assert alone.execute("select move, operating_ratio > 1 from unusual_quarters"
                         ).fetchall() == [(None, True)]
