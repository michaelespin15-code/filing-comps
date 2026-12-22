"""Draw docs/comps.png from the sample workbook: formulas recalculated by pycel, shown by Chrome.

A rendering of the Comps sheet, not a screenshot of Excel.
"""
import html
import subprocess
import sys
import tempfile
from pathlib import Path

import openpyxl

from filing_comps.recalc import calculator
from filing_comps.workbook import COMPS_HEADER_ROW

DOCS = Path(__file__).parent


def shown(value, number_format):
    if value is None or value == "" or isinstance(value, str):
        return html.escape(value or "")
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    if "%" in number_format:
        return f"{value:.1%}"
    if '"x"' in number_format:
        return f"{value:.1f}x"
    if ",," in number_format:
        return f"{value / 1e6:,.0f}"
    if "$" in number_format:
        return f"${value:,.2f}"
    return f"{value:,.0f}"


def table(path):
    sheet = openpyxl.load_workbook(path)["Comps"]
    excel = calculator(path)
    lines = []
    for row in sheet.iter_rows(min_row=COMPS_HEADER_ROW):
        tag = "th" if row[0].row == COMPS_HEADER_ROW else "td"
        cells = []
        for cell in row:
            value = cell.value
            if isinstance(value, str) and value.startswith("="):
                value = excel.evaluate(f"Comps!{cell.coordinate}")
            cells.append(f"<{tag}>{shown(value, cell.number_format)}</{tag}>")
        kind = "statistic" if row[0].font.bold and row[0].row > COMPS_HEADER_ROW else ""
        lines.append(f'<tr class="{kind}">{"".join(cells)}</tr>')
    notes = "".join(f"<p>{html.escape(str(sheet.cell(n, 1).value))}</p>" for n in (2, 3, 4, 5))
    return f"<h1>{sheet['A1'].value}</h1>{notes}<table>{''.join(lines)}</table>"


STYLE = """body{font:13px Calibri,Carlito,Arial,sans-serif;margin:20px;color:#000}
h1{font-size:17px;margin:0 0 4px}p{margin:0;color:#595959;font-style:italic;font-size:12px}
table{border-collapse:collapse;margin-top:12px;width:100%}
th{background:#1F3864;color:#fff;vertical-align:bottom;padding:5px 7px;text-align:right}
td{padding:4px 7px;text-align:right;border-bottom:1px solid #e0e0e0;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
tr.statistic td{font-weight:bold;background:#f2f2f2}"""


def main():
    workbook_path = DOCS / "sample-comps.xlsx"
    with tempfile.TemporaryDirectory() as folder:
        page = Path(folder) / "comps.html"
        page.write_text(f"<meta charset=utf-8><style>{STYLE}</style>{table(workbook_path)}")
        chrome = sys.argv[1] if len(sys.argv) > 1 else "google-chrome"
        subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                        f"--user-data-dir={folder}/profile", "--window-size=1500,580",
                        f"--screenshot={DOCS / 'comps.png'}", page.as_uri()], check=True)


if __name__ == "__main__":
    main()
