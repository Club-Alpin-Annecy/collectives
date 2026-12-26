"""Varous helping function for openpyxl"""

from collections.abc import Iterable
from typing import Any

from openpyxl.cell import Cell
from openpyxl.cell.cell import TYPE_STRING
from openpyxl.worksheet.worksheet import Worksheet


def _text_cell(worksheet: Worksheet, value: Any) -> Any:
    """Build a text cell for a string value.

    openpyxl guesses the cell type from a string: one starting with ``=`` would
    be written as a formula.

    Args:
        worksheet: The worksheet the value will be written to.
        value: The value to write.

    Returns:
        A text cell holding the unchanged string, which also stays text when it
        is edited in the spreadsheet. Other values are returned as they are.
    """
    if not isinstance(value, str):
        return value

    cell = Cell(worksheet, value=value)
    cell.data_type = TYPE_STRING
    cell.quotePrefix = True
    return cell


def append_row(worksheet: Worksheet, values: Iterable[Any]) -> None:
    """Append a row to a worksheet, storing every string as text.

    Every row of an export should be written with this function rather than
    with ``worksheet.append``, so that what users have typed is never
    interpreted by the spreadsheet application.

    Args:
        worksheet: The worksheet to write to.
        values: The values of the row, one per column.
    """
    worksheet.append([_text_cell(worksheet, value) for value in values])


def columns_best_fit(worksheet: Worksheet, row_blacklist: list) -> None:
    """Make all columns best fit regarding their content.

    :param worksheet: The worksheet to work on
    :param row_blacklist: List of row indexes that should not take part into the fit."""
    for column in worksheet.columns:
        max_length = max(
            len(str(cell.value)) for cell in column if cell.row not in row_blacklist
        )
        worksheet.column_dimensions[column[0].column_letter].width = (
            max_length + 2
        ) * 1.2
