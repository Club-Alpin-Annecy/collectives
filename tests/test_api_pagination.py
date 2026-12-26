"""Tests of pagination and sorting parameters of the API tables."""

# pylint: disable=unused-argument

import pytest
from werkzeug.datastructures import MultiDict

from collectives.api.common import MAX_PAGE, MAX_PAGE_SIZE, pagination_args
from collectives.models import Registration, RegistrationLevels, RegistrationStatus, db

PAGINATED_PATHS = (
    "/api/users/",
    "/api/leaders/",
    "/api/badges/",
    "/api/events/",
    "/api/payments/list",
    "/api/retex/mine",
    "/api/retex/supervised",
    "/api/user/{user_id}/events",
    "/api/leader/{user_id}/events",
)

BAD_QUERIES = (
    "",
    "?page=abc&size=xyz",
    "?page=&size=",
    "?page=-3&size=-5",
    "?page=99999999999999999999&size=99999999999999999999",
)


@pytest.mark.parametrize(
    "query, expected",
    (
        ({}, (1, 10)),
        ({"page": "abc", "size": "xyz"}, (1, 10)),
        ({"page": "0", "size": "0"}, (1, 10)),
        ({"page": "-3", "size": "-5"}, (1, 10)),
        ({"page": "2", "size": "500"}, (2, 500)),
        ({"page": "9999999999999999999", "size": "9999"}, (MAX_PAGE, MAX_PAGE_SIZE)),
    ),
)
def test_pagination_args(query, expected):
    """Page and size are read, defaulted and bounded."""
    assert pagination_args(MultiDict(query), default_size=10) == expected


@pytest.mark.parametrize("path", PAGINATED_PATHS)
def test_invalid_pagination_parameters(
    admin_client, admin_user, enable_payment, enable_retex, path
):
    """Missing or invalid page and size do not make a request fail."""
    path = path.format(user_id=admin_user.id)
    for query in BAD_QUERIES:
        response = admin_client.get(path + query)
        assert response.status_code == 200, query


def test_page_zero_is_first_page(admin_client, event1, event2):
    """``page=0`` gives the same events as the first page."""
    first_page = admin_client.get("/api/events/?page=1&size=1").json
    assert admin_client.get("/api/events/?page=0&size=1").json == first_page
    assert first_page["data"][0]["id"] == event1.id


def test_page_size_is_bounded(admin_client, event1, event2, monkeypatch):
    """A page never holds more than ``MAX_PAGE_SIZE`` items."""
    monkeypatch.setattr("collectives.api.common.MAX_PAGE_SIZE", 1)

    response = admin_client.get("/api/events/?size=50").json

    assert len(response["data"]) == 1
    assert response["last_page"] == 2


@pytest.mark.parametrize(
    "path, fields",
    (
        ("/api/leaders/", ("user.full_name", "activity_type.name", "name")),
        (
            "/api/badges/",
            (
                "user.full_name",
                "grantor.full_name",
                "activity_type.name",
                "name",
                "level",
                "expiration_date",
            ),
        ),
        ("/api/users/", ("mail", "first_name", "last_name", "enabled")),
        ("/api/user/{user_id}/events", ("title", "start", "registration.status")),
        ("/api/leader/{user_id}/events", ("title", "start")),
    ),
)
def test_sorters(admin_client, admin_user, path, fields):
    """Sortable columns of the tables are accepted, other names are ignored."""
    path = path.format(user_id=admin_user.id)
    for field in (*fields, "user.avatar_uri", "unknown", "__class__"):
        for direction in ("asc", "desc"):
            response = admin_client.get(
                f"{path}?sorters[0][field]={field}&sorters[0][dir]={direction}"
            )
            assert response.status_code == 200, f"{field} {direction}"


def self_registration(user):
    """An active registration of this user."""
    return Registration(
        user_id=user.id,
        status=RegistrationStatus.Active,
        level=RegistrationLevels.Normal,
        is_self=True,
    )


@pytest.mark.parametrize("path", ("/api/user/{}/events", "/api/leader/{}/events"))
def test_event_tables_sorted_by_title(leader_client, leader_user, event1, event2, path):
    """The event tables of the profile pages are sorted as asked."""
    event1.title = "B"
    event2.title = "A"
    event1.registrations.append(self_registration(leader_user))
    event2.registrations.append(self_registration(leader_user))
    db.session.commit()
    url = path.format(leader_user.id) + "?sorters[0][field]=title&sorters[0][dir]="

    ascending = leader_client.get(url + "asc").json["data"]
    descending = leader_client.get(url + "desc").json["data"]

    assert [event["title"] for event in ascending] == ["A", "B"]
    assert [event["title"] for event in descending] == ["B", "A"]
