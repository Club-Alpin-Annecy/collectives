"""Module to help export informations."""

from io import BytesIO

from openpyxl import Workbook

from collectives.models.badge import Badge
from collectives.utils.misc import deepgetattr
from collectives.utils.openpyxl import append_row


def export_roles(roles):
    """Create an excel with the input role and related user.

    :param roles:
    :type roles: array of :py:class:`collectives.models.role.Role`
    :returns: The excel with all info
    :rtype: :py:class:`io.BytesIO`
    """
    workbook = Workbook()
    worksheet = workbook.active
    fields = {
        "user.license": "Licence",
        "user.first_name": "Prénom",
        "user.last_name": "Nom",
        "user.mail": "Email",
        "user.phone": "Téléphone",
        "activity_type.name": "Activité",
        "name": "Role",
    }
    append_row(worksheet, list(fields.values()))

    for role in roles:
        append_row(worksheet, [deepgetattr(role, field, "-") for field in fields])

    # set column width
    for i in range(ord("A"), ord("A") + len(fields)):
        worksheet.column_dimensions[chr(i)].width = 25

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    return out


def export_badges(badges: list[Badge]) -> BytesIO:
    """Create an excel with the input badge and related user.

    :param badges: List of badges to export
    :returns: The excel with all info
    """
    workbook = Workbook()
    worksheet = workbook.active
    fields = {
        "user.license": "Licence",
        "user.first_name": "Prénom",
        "user.last_name": "Nom",
        "user.mail": "Email",
        "user.phone": "Téléphone",
        "activity_type.name": "Activité",
        "name": "Badge",
        "level_name": "Niveau",
        "expiration_date": "Date Expiration",
    }
    append_row(worksheet, list(fields.values()))

    for badge in badges:
        append_row(
            worksheet,
            [deepgetattr(badge, field, "-", resolve_method=True) for field in fields],
        )

    # set column width
    for i in range(ord("A"), ord("A") + len(fields)):
        worksheet.column_dimensions[chr(i)].width = 25

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    return out


def export_users(users):
    """Create an excel with the input users.

    :param users: List of users to export
    :type users: list of :py:class:`collectives.models.user.User`
    :returns: The excel with all info
    :rtype: :py:class:`io.BytesIO`
    """
    workbook = Workbook()
    worksheet = workbook.active
    fields = {
        "license": "Licence",
        "first_name": "Prénom",
        "last_name": "Nom",
        "mail": "Email",
        "phone": "Téléphone",
    }
    append_row(worksheet, list(fields.values()))

    for user in users:
        append_row(worksheet, [deepgetattr(user, field, "-") for field in fields])

    for i in range(ord("A"), ord("A") + len(fields)):
        worksheet.column_dimensions[chr(i)].width = 25

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    return out


def export_retex(events):
    """Create an Excel document listing retex (and missing retex) for a set of events.

    :param events: List of events to export
    :type events: list of :py:class:`collectives.models.event.Event`
    :returns: The excel with all info
    :rtype: :py:class:`io.BytesIO`
    """
    workbook = Workbook()
    worksheet = workbook.active
    fields = [
        "Date",
        "Titre",
        "Activité(s)",
        "Encadrant principal",
        "Statut",
        "Description",
    ]
    append_row(worksheet, fields)

    for event in events:
        retex = event.retex
        append_row(
            worksheet,
            [
                event.start.strftime("%d/%m/%Y"),
                event.title,
                event.activity_type_names,
                event.main_leader.full_name() if event.main_leader else "-",
                retex.status.display_name() if retex else "Retex Absent",
                retex.description if retex else "",
            ],
        )

    # set column width
    for i in range(ord("A"), ord("A") + len(fields)):
        worksheet.column_dimensions[chr(i)].width = 25

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    return out


def export_users_registered(event):
    """Create an Excel document with the contact information of registered users at an event.

    :param event:
    :type event: :py:class:`collectives.models.event.event`
    :returns: The excel with all info
    :rtype: :py:class:`io.BytesIO`
    """
    workbook = Workbook()
    worksheet = workbook.active
    fields = [
        "Licence",
        "Prénom",
        "Nom",
        "Téléphone",
        "Email",
        "En cas d'accident",
    ]
    append_row(worksheet, fields)

    for reg in event.active_registrations():
        temp = [
            reg.user.license,
            reg.user.first_name,
            reg.user.last_name.upper(),
            reg.user.phone,
            reg.user.mail,
            f"{reg.user.emergency_contact_name} ({reg.user.emergency_contact_phone})",
        ]
        append_row(worksheet, temp)

    # set column width
    for i in range(ord("A"), ord("A") + len(fields)):
        worksheet.column_dimensions[chr(i)].width = 25

    out = BytesIO()
    workbook.save(out)
    out.seek(0)

    return out
