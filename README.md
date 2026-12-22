# filing-comps

Name some public companies, get a comparable-companies workbook built from their SEC filings: filed
numbers typed once with a link, every calculation a live Excel formula. Ten US restaurant chains.
Not investment advice.

**Margins do not compare cleanly here.** A franchisor books royalties and rent with few costs against
them; an operator books every sale with food and labor. In fiscal 2025 McDonald's operating margin
was 46.1%, Yum's 31.3% and Texas Roadhouse's 8.1%. The model is not the whole story: Wendy's, mostly
franchised, had 15.8%, under company-operated Chipotle's 16.2%.

**A correct number can mislead.** Yum's latest 12 months show a 49.5% operating margin, read
correctly from the filings, but they include a $1,683M pre-tax gain on selling Pizza Hut
([Yum's Q3 2026 release](https://s2.q4cdn.com/890585342/files/content_files/YUM-3Q26-Earnings-Release.pdf)).
Without it the margin is 30.4% and debt/EBITDA 4.72x, not 2.99x. "Check first" now names a quarter
whose margin is over 30 points from a year earlier, or whose income tops revenue: 5 of 230
comparable quarters, 2 in the last 12 months (Yum; Wingstop, where the year-earlier quarter is the
odd one). You type the gain on Inputs; nothing is removed for you, and P/E keeps it.

**Question:** can a few SQL models read XBRL facts and give the number the filing shows?
**Result:** of 90 values drawn with a fixed seed before any output existed, 59 could be read from
the annual report itself, and the tool matched 58 of them on its first tag mapping:

| draw | read | match | not read |
|---|---|---|---|
| first 60 | 38 | 38 | 22 |
| fresh 30, held back | 21 | 20 | 9 |

The one miss is Yum's lease liability: the filing's lease note gives $953M, the tool says missing.
**This score flatters the tool.** McDonald's, Darden and Domino's were never read (their sites refused
the download), and two real errors sat in McDonald's: D&A of $447M instead of $2,097M, and a share
count a million times too small. Both were found by looking at the output, then fixed.

**One finding.** Shake Shack's debt is 1.46x EBITDA (FY2025). Add lease liabilities to debt and it
reads 5.14x. But EBITDA is already after rent, so that counts rent twice; adding operating lease
cost back gives 3.37x. About half of the jump was the method. Weakness: one year, a crude
rent add-back. McDonald's and Chipotle cannot be compared this way: McDonald's has tagged no
lease cost since 2019, and Chipotle tags only total lease cost, which includes variable rent.

![The Comps sheet](docs/comps.png)

(A rendering of `docs/sample-comps.xlsx` recalculated in Python, not an Excel screenshot.)
## How it works

```
data.sec.gov companyfacts  ->  data/facts.csv.gz (as filed: accession, form, date, tag)
                                      |
DuckDB   01 facts known on the as-of date, one row per period
         02 fiscal years from the 10-Ks      03 quarter or year-to-date
         04 signed terms (Q4 = year - 9 months)  05 one tag per line item (data/tag_map.csv)
         06 trailing twelve months   07 ratios   08 tie-outs   09 unusual quarters
                                      |
openpyxl Inputs (your prices) -> Filed -> Financials -> Comps, plus Checks
```

## Run it

```
pip install -e ".[dev]"
filing-comps build MCD SBUX CMG --out comps.xlsx
filing-comps build CMG WING --as-of 2024-03-01 --out then.xlsx   # what was known then
pytest -q
python proof/report_numbers.py      # regenerates proof/numbers.txt
```

Prices ship blank (no free source): fill the yellow cells. A viewer that does not calculate shows blanks.

## How the number was measured

`proof/draw_sample.py` drew company, fiscal year (2022 to 2024) and line item, committed first.
`proof/readings.csv` is a second reading from each annual report PDF, not the XBRL API.
`proof/score.py` compares them with the models as of that filing date; a match is within 0.05%.

**Tie-outs:** filed quarters against filed year-to-date totals: 664 checked, 2 failed (McDonald's 2026
capital spending, $3M and $4M). Derived Q4s are excluded, they add up by construction. An earlier run
had 4: two were our bug (Domino's 2022 numbers doubled), which the reading also missed.

## Limits

- Only annual values were read; quarters and 12-month figures rest on tests and tie-outs.
- A match proves the tag and period choice, not the filing: both sides come from one company.
- Missing stays missing: Chipotle's debt, EV and leverage are blank until you type the debt on Inputs.
- A derived quarter can absorb a restatement if the year was restated and the quarters were not.
- EBITDA is operating income plus D&A, with no company adjustments unless you type one.
- The flag misses smaller one-offs. Yum's Q2 2026 net margin moved 20 points and is not flagged.
  The 30 point line was chosen on this snapshot, in the gap between moves of 28 and 34 points.
- Starbucks cash includes restricted cash. Filing links were built from accession numbers, not opened.
- MEDIAN and QUARTILE use our stand-ins (`recalc.py`); never opened in Excel or LibreOffice.
- Another ticker needs a `data/companies.csv` line, `filing-comps fetch`, maybe new tag rows.
