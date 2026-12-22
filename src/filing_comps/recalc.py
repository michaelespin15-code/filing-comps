"""Recalculate a workbook's formulas without Excel, for the tests and the picture.

pycel has no MEDIAN or QUARTILE, so they are written here. The check of those two cells
therefore proves the ranges they cover, not Excel's own arithmetic.
"""
import statistics
import tempfile
from pathlib import Path

import openpyxl
from pycel import ExcelCompiler


def numbers(cells):
    if not isinstance(cells, tuple):
        cells = ((cells,),)
    return [v for row in cells for v in row if isinstance(v, (int, float))]


def countblank(cells):
    # Excel counts both empty cells and formulas that show nothing.
    if not isinstance(cells, tuple):
        cells = ((cells,),)
    return sum(v is None or v == "" for row in cells for v in row)


def median(cells):
    # pycel works out both branches of IF, so an empty range must return, not raise.
    values = numbers(cells)
    return statistics.median(values) if values else "#NUM!"


def quartile(cells, which):
    """Excel's QUARTILE interpolates between the data points, ends included."""
    values = numbers(cells)
    if len(values) < 2:
        return values[0] if values else "#NUM!"
    return statistics.quantiles(values, n=4, method="inclusive")[int(which) - 1]


def calculator(path):
    """pycel reads a linked cell as its URL, not its formula, so it gets a copy without links."""
    book = openpyxl.load_workbook(path)
    for sheet in book:
        for row in sheet.iter_rows():
            for cell in row:
                cell.hyperlink = None
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "unlinked.xlsx"
        book.save(copy)
        return ExcelCompiler(filename=str(copy), plugins=[__name__])
