"""Tests of the spreadsheet helpers and of the cells written by the exports."""

from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace

import openpyxl
import pytest

from collectives.utils.export import (
    export_badges,
    export_retex,
    export_roles,
    export_users,
    export_users_registered,
)
from collectives.utils.openpyxl import append_row

TEXTS = ["=1+1", "+33612345678", "-", "-2", "@club", "#N/A", "Sortie = plaisir"]
"""Strings which must be read back unchanged, as text."""


def _reload(workbook):
    buffer = BytesIO()
    workbook.save(buffer)
    return openpyxl.load_workbook(buffer).active


def _assert_text(cell, value):
    assert cell.value == value
    assert cell.data_type == "s"
    assert cell.quotePrefix


@pytest.mark.parametrize("value", TEXTS)
def test_append_row_stores_strings_as_text(value):
    """Strings are neither modified nor turned into formulas or errors."""
    workbook = openpyxl.Workbook()
    append_row(workbook.active, [value])

    _assert_text(_reload(workbook)["A1"], value)


def test_append_row_keeps_other_types():
    """Numbers, dates and empty values keep their type, rows keep their order."""
    workbook = openpyxl.Workbook()
    append_row(workbook.active, ["Titre"])
    append_row(workbook.active, [12, Decimal("-5.50"), None, datetime(2026, 4, 15)])

    worksheet = _reload(workbook)
    assert [cell.value for cell in worksheet[2]] == [
        12,
        -5.5,
        None,
        datetime(2026, 4, 15),
    ]
    assert [cell.data_type for cell in worksheet[2]] == ["n", "n", "n", "d"]


def test_exports_store_user_texts_as_text():
    """Every export of collectives.utils.export writes user texts as text."""
    user = SimpleNamespace(
        license="740020780001",
        first_name="=1+1",
        last_name="=2+2",
        mail="user@example.org",
        phone="+33612345678",
        emergency_contact_name="=3+3",
        emergency_contact_phone="-",
        full_name=lambda: "=1+1 =2+2",
    )
    activity_type = SimpleNamespace(name="Alpinisme")
    role = SimpleNamespace(user=user, activity_type=activity_type, name="=ROLE")
    badge = SimpleNamespace(
        user=user,
        activity_type=activity_type,
        name="=BADGE",
        level_name="-",
        expiration_date=date(2027, 9, 30),
    )
    event = SimpleNamespace(
        start=datetime(2026, 6, 1, 8, 0),
        title="=TITLE",
        activity_type_names="Alpinisme",
        main_leader=user,
        retex=SimpleNamespace(
            status=SimpleNamespace(display_name=lambda: "Publié"),
            description="=DESCRIPTION",
        ),
        active_registrations=lambda: [SimpleNamespace(user=user)],
    )

    expected_texts = {
        export_roles([role]): {"B2": "=1+1", "E2": "+33612345678", "G2": "=ROLE"},
        export_badges([badge]): {"C2": "=2+2", "G2": "=BADGE", "H2": "-"},
        export_users([user]): {"B2": "=1+1", "C2": "=2+2", "E2": "+33612345678"},
        export_retex([event]): {
            "B2": "=TITLE",
            "D2": "=1+1 =2+2",
            "F2": "=DESCRIPTION",
        },
        export_users_registered(event): {
            "B2": "=1+1",
            "D2": "+33612345678",
            "F2": "=3+3 (-)",
        },
    }

    for buffer, cells in expected_texts.items():
        worksheet = openpyxl.load_workbook(buffer).active
        for coordinate, value in cells.items():
            _assert_text(worksheet[coordinate], value)
