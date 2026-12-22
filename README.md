# filing-comps

Name some public companies, get a comparable-companies workbook built from their SEC filings:
filed numbers typed once with a link to the filing, every calculation a live Excel formula.
Ten US restaurant chains are included. Not investment advice.

**Margins do not compare cleanly here.** A franchisor books royalties and rent with few costs
against them; an operator books every sale with food and labor. McDonald's and Yum show operating
margins near 47% to 50% and Texas Roadhouse under 8%, mostly from that mix, not from skill.

**Question:** can a few SQL models read XBRL facts and give the number the filing shows?

**Result:** of 90 values drawn with a fixed seed before any output existed, 59 could be read from
the annual report itself, and the tool matched 58 of them on its first tag mapping:

| draw | read | match | not read |
|---|---|---|---|
| first 60 | 38 | 38 | 22 |
| fresh 30, held back | 21 | 20 | 9 |

The one miss is Yum's lease liability: the filing's lease note gives $953M, the tool says missing.
**This score flatters the tool.** McDonald's, Darden and Domino's were never read (their sites
refused the download), and two real errors sat in McDonald's: D&A of $447M instead of $2,097M,
and a share count a million times too small. Both were found by looking at the output, then fixed.

**One finding.** Shake Shack's debt is 1.46x EBITDA (FY2025). Add lease liabilities to debt and it
reads 5.14x. But EBITDA is already after rent, so that counts rent twice; adding operating lease
cost back gives 3.37x. About half of the jump was the method. Weakness: one year, a crude
rent add-back, and McDonald's and Chipotle tag no lease cost, so they cannot be compared this way.

![The Comps sheet](docs/comps.png)

(A rendering of `docs/sample-comps.xlsx` recalculated in Python, not an Excel screenshot.)
## How it works

```
data.sec.gov companyfacts  ->  data/facts.csv.gz (as filed: accession, form, date, tag)
                                      |
DuckDB   01 facts known on the as-of date, one row per period
         02 fiscal years from the 10-Ks      03 quarter or year-to-date
         04 signed terms (Q4 = year - 9 months)  05 one tag per line item (data/tag_map.csv)
         06 trailing twelve months   07 ratios   08 tie-outs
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

Share prices ship blank (no free licensed source), so EV, EV/EBITDA and P/E stay blank until you
fill the yellow cells. Excel calculates the formulas on open; a viewer that does not will show
empty cells.

## How the number was measured

`proof/draw_sample.py` picked company, fiscal year (2022 to 2024) and line item, and the list was
committed first. `proof/readings.csv` holds a second reading of the filing: the printed statements
in each company's annual report PDF, not the XBRL API. `proof/score.py` compares each with the
models run as of that report's filing date. A match is within 0.05%.

**Tie-outs:** where quarters were filed separately, they were added and compared with the filed
year-to-date total: 664 checked, 2 failed (McDonald's 2026 capital spending, off by $3M and
$4M). Derived Q4s are excluded; they add up by construction. An earlier run had 4 failures: two were
our bug, Domino's dating its 2022 year two ways, which doubled every 2022 number for it. The reading
above did not catch that either; Domino's was never read.

## Limits

- Only annual values were read. Quarters, derived Q4 and trailing twelve months rest on tests and
  tie-outs, not on a reading.
- A match proves the tag and period choice, not the filing: both sides come from the same company.
- Missing stays missing. Chipotle files no debt tag in recent quarters, so its debt, EV and
  leverage are blank unless you type the debt on Inputs.
- A derived quarter can absorb a restatement if the year was restated and the quarters were not.
- EBITDA is operating income plus D&A, with no company adjustments.
- Cash for Starbucks uses the tag that includes restricted cash.
- Filing links are built from accession numbers and were not opened from here.
- MEDIAN and QUARTILE are checked with our own stand-ins (`recalc.py`); the workbook was not
  opened in Excel or LibreOffice.
- Another ticker needs a line in `data/companies.csv` and `filing-comps fetch`, and its tags may
  need new rows in `data/tag_map.csv`.
