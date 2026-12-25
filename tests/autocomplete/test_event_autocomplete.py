"""Event autocomplete API tests.

Covers: title search, ID lookup (#N), punctuation-insensitive search,
reverse-date ordering, and result limit.
"""

from datetime import date, timedelta

import pytest

from collectives.api.event import AUTOCOMPLETE_MAX_RESULTS
from collectives.models import (
    ActivityType,
    Event,
    EventStatus,
    EventType,
    EventVisibility,
    db,
)

# pylint: disable=unused-argument


def get_url(query, max_returns=12, **kwargs):
    """Build the autocomplete URL.

    :param str query: Search term.
    :param int max_returns: Maximum results to request.
    :returns: URL string.
    """
    url = f"/api/event/autocomplete/?q={query}&l={max_returns}"
    for key, value in kwargs.items():
        url += f"&{key}={value}"
    return url


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def three_events_different_dates(app, leader_user):
    """Three events with different start dates for ordering tests."""
    from collectives.models import ActivityType, EventType

    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    event_type = EventType.query.filter_by(name="Collective").first()
    now = date.today()

    events = []
    for i, delta in enumerate([1, 10, 20]):
        event = Event()
        event.title = f"Sortie commune {i}"
        event.start = now + timedelta(days=delta)
        event.end = now + timedelta(days=delta)
        event.registration_open_time = now - timedelta(days=5)
        event.registration_close_time = now + timedelta(days=5)
        event.num_online_slots = 1
        event.activity_types.append(alpinisme)
        event.event_type = event_type
        event.leaders = [leader_user]
        event.main_leader = leader_user
        event.set_rendered_description("desc")
        db.session.add(event)
        events.append(event)

    db.session.commit()
    return events


# ---------------------------------------------------------------------------
# Basic title search
# ---------------------------------------------------------------------------


def test_search_event_by_title(user1_client, event1):
    """A substring of the title should return the matching event."""
    response = user1_client.get(get_url("New collective"))
    assert response.status_code == 200
    assert any(e["id"] == event1.id for e in response.json)


def test_search_event_no_results(user1_client, event1):
    """An unmatched query should return an empty list."""
    response = user1_client.get(get_url("zzznomatch"))
    assert response.status_code == 200
    assert response.json == []


def test_search_requires_two_chars(user1_client, event1):
    """A single-character query (non-ID) should return no results."""
    response = user1_client.get(get_url("N"))
    assert response.status_code == 200
    assert response.json == []


# ---------------------------------------------------------------------------
# Explicit ID lookup  (#N)
# ---------------------------------------------------------------------------


def test_search_event_by_hash_id(user1_client, event1):
    """#<id> should return exactly the event with that id."""
    # Use %23 so the '#' is sent to the server, not treated as a URL fragment
    response = user1_client.get(get_url(f"%23{event1.id}"))
    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["id"] == event1.id


def test_search_event_by_hash_id_no_title_match(user1_client, event1, event2):
    """#<id> must NOT return events whose title contains that number."""
    # Create an event whose title embeds the number; only the exact ID should match
    event2.title = f"Event number {event1.id} in title"
    db.session.commit()

    response = user1_client.get(get_url(f"%23{event1.id}"))
    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["id"] == event1.id


def test_search_event_by_plain_id(user1_client, event1):
    """A plain integer (without #) should also match the event by id."""
    response = user1_client.get(get_url(str(event1.id)))
    assert response.status_code == 200
    assert any(e["id"] == event1.id for e in response.json)


# ---------------------------------------------------------------------------
# Punctuation-insensitive search
# ---------------------------------------------------------------------------


@pytest.fixture
def event_with_punctuation(app, leader_user):
    """Event with apostrophes in the title."""
    from collectives.models import ActivityType, EventType

    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    event_type = EventType.query.filter_by(name="Collective").first()
    now = date.today()

    event = Event()
    event.title = "Ecole d'aventure au Mont-Blanc"
    event.start = now + timedelta(days=5)
    event.end = now + timedelta(days=5)
    event.registration_open_time = now - timedelta(days=5)
    event.registration_close_time = now + timedelta(days=5)
    event.num_online_slots = 1
    event.activity_types.append(alpinisme)
    event.event_type = event_type
    event.leaders = [leader_user]
    event.main_leader = leader_user
    event.set_rendered_description("desc")
    db.session.add(event)
    db.session.commit()
    return event


def test_punctuation_free_query_matches_punctuated_title(
    user1_client, event_with_punctuation
):
    """'Ecole d aventure au Mont Blanc' must match 'Ecole d'aventure au Mont-Blanc'."""
    response = user1_client.get(get_url("Ecole d aventure au Mont Blanc"))
    assert response.status_code == 200
    assert any(e["id"] == event_with_punctuation.id for e in response.json)


def test_punctuated_query_matches_differently_punctuated_title(
    user1_client, event_with_punctuation
):
    """'Ecole d%27aventure au Mont/Blanc' must match 'Ecole d'aventure au Mont-Blanc'."""
    response = user1_client.get(get_url("Ecole d%27aventure au Mont/Blanc"))
    assert response.status_code == 200
    assert any(e["id"] == event_with_punctuation.id for e in response.json)


# ---------------------------------------------------------------------------
# Result ordering
# ---------------------------------------------------------------------------


def test_search_results_sorted_by_reverse_date(
    user1_client, three_events_different_dates
):
    """Results must be sorted by descending start date (most recent first)."""
    response = user1_client.get(get_url("Sortie commune"))
    assert response.status_code == 200
    results = response.json
    assert len(results) == 3

    starts = [r["start"] for r in results]
    assert starts == sorted(starts, reverse=True)


# ---------------------------------------------------------------------------
# Result limit
# ---------------------------------------------------------------------------


def test_search_result_limit(user1_client, app, leader_user):
    """At most l results should be returned."""
    from collectives.models import ActivityType, EventType

    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    event_type = EventType.query.filter_by(name="Collective").first()
    now = date.today()

    for i in range(15):
        e = Event()
        e.title = f"Limitée {i}"
        e.start = now + timedelta(days=i + 1)
        e.end = now + timedelta(days=i + 1)
        e.registration_open_time = now - timedelta(days=5)
        e.registration_close_time = now + timedelta(days=5)
        e.num_online_slots = 1
        e.activity_types.append(alpinisme)
        e.event_type = event_type
        e.leaders = [leader_user]
        e.main_leader = leader_user
        e.set_rendered_description("desc")
        db.session.add(e)
    db.session.commit()

    response = user1_client.get(get_url("Limitée", max_returns=5))
    assert response.status_code == 200
    assert len(response.json) <= 5


# ---------------------------------------------------------------------------
# Access, visibility, literal search and result limit
# ---------------------------------------------------------------------------


def test_autocomplete_requires_login(client, event1):
    """Visitors are sent to the login page."""
    response = client.get(get_url("New collective"))
    assert response.status_code == 302
    assert "/auth/login" in response.location


def test_autocomplete_hides_events_not_visible_to_user(
    user1_client, event1, event2, event3
):
    """Pending events and events restricted to an activity are not suggested to a
    user without rights on them, neither by title nor by id."""
    event2.title = "Sortie en attente"
    event2.status = EventStatus.Pending
    event3.title = "Sortie réservée"
    event3.visibility = EventVisibility.Activity
    db.session.commit()

    for query in ("Sortie", f"%23{event2.id}", f"%23{event3.id}"):
        response = user1_client.get(get_url(query))
        assert response.status_code == 200
        assert response.json == []


def test_autocomplete_leader_finds_own_pending_event(leader_client, event1):
    """A leader can still pick one of their own pending events."""
    event1.status = EventStatus.Pending
    db.session.commit()

    response = leader_client.get(get_url("New collective"))
    assert response.status_code == 200
    assert [event["id"] for event in response.json] == [event1.id]


@pytest.mark.parametrize("query", ["New_collective", "N%25w"])
def test_autocomplete_searches_wildcards_literally(user1_client, event1, query):
    """``%`` and ``_`` are searched as ordinary characters."""
    response = user1_client.get(get_url(query))
    assert response.status_code == 200
    assert response.json == []


def test_autocomplete_bounds_result_count(user1_client, leader_user):
    """A large ``l`` parameter is capped."""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    event_type = EventType.query.filter_by(name="Collective").first()
    today = date.today()

    for i in range(AUTOCOMPLETE_MAX_RESULTS + 5):
        event = Event()
        event.title = f"Plafond {i}"
        event.start = today + timedelta(days=i + 1)
        event.end = today + timedelta(days=i + 1)
        event.registration_open_time = today - timedelta(days=5)
        event.registration_close_time = today + timedelta(days=5)
        event.num_online_slots = 1
        event.activity_types.append(alpinisme)
        event.event_type = event_type
        event.leaders = [leader_user]
        event.main_leader = leader_user
        event.set_rendered_description("desc")
        db.session.add(event)
    db.session.commit()

    response = user1_client.get(get_url("Plafond", max_returns=1000))
    assert response.status_code == 200
    assert len(response.json) == AUTOCOMPLETE_MAX_RESULTS
