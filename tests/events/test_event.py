"""Event actions tests."""

import json
import re
from datetime import datetime, timedelta
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest
from bs4 import BeautifulSoup
from flask import url_for
from openpyxl import load_workbook
from PIL import Image

from collectives.models import (
    ActivityType,
    Event,
    EventStatus,
    EventVisibility,
    Payment,
    Question,
    QuestionType,
    Registration,
    RegistrationLevels,
    RegistrationStatus,
    RoleIds,
    db,
)
from collectives.models.user_group import GroupEventCondition, UserGroup
from collectives.utils.time import current_time
from tests import utils
from tests.fixtures.client import login, logout
from tests.fixtures.user import promote_user
from tests.mock.config import configuration_override

# pylint: disable=redefined-outer-name
# pylint: disable=unused-import
from tests.mock.mail import mail_success_monkeypatch


def test_event_access(user1_client, event):
    """Test regular acces to event description"""
    response = user1_client.get(f"/collectives/{event.id}")
    assert response.status_code == 302
    assert response.headers["Location"] == "/collectives/1-new-collective"

    response = user1_client.get(response.headers["Location"])
    assert response.status_code == 200


def test_activity_event_access(user1_client, activity_event):
    """Test regular acces to event description"""

    # Denied access to activity event
    response = user1_client.get(f"/collectives/{activity_event.id}")
    assert response.status_code == 302
    assert response.headers["Location"] == "/collectives/"

    # Remove activity_event activity_type -- should still not have access
    activity_event.activity_types.clear()
    db.session.commit()

    response = user1_client.get(f"/collectives/{activity_event.id}")
    assert response.status_code == 302
    assert response.headers["Location"] == "/collectives/"

    # Give role to user for this activty -- should get access
    promote_user(user1_client.user, RoleIds.Trainee, "Alpinisme")
    db.session.commit()
    response = user1_client.get(f"/collectives/{activity_event.id}")
    assert response.status_code == 302
    assert response.headers["Location"].startswith(f"/collectives/{activity_event.id}")

    # Remove event's activity -- should keep access
    activity_event.activity_types.clear()
    db.session.commit()
    response = user1_client.get(f"/collectives/{activity_event.id}")
    assert response.headers["Location"].startswith(f"/collectives/{activity_event.id}")

    # Set activity_type to another activity -- should lose access
    not_alpinisme = ActivityType.query.filter(ActivityType.name != "Alpinisme").first()
    activity_event.activity_types.append(not_alpinisme)
    db.session.commit()
    response = user1_client.get(f"/collectives/{activity_event.id}")
    assert response.headers["Location"] == "/collectives/"


def test_leader_event_access(leader_client, event, activity_event):
    """Test leader acces to event description"""
    response = leader_client.get(f"/collectives/{event.id}")
    assert response.status_code == 302
    assert response.headers["Location"] == "/collectives/1-new-collective"

    response = leader_client.get(response.headers["Location"])
    assert response.status_code == 200

    # Ok access to activity event
    response = leader_client.get(f"/collectives/{activity_event.id}")
    assert response.status_code == 302
    assert response.headers["Location"].startswith(f"/collectives/{activity_event.id}")

    # Set activity_type to another activity -- should keep access because leading it
    not_alpinisme = ActivityType.query.filter(ActivityType.name != "Alpinisme").first()
    activity_event.activity_types.clear()
    activity_event.activity_types.append(not_alpinisme)
    db.session.commit()
    response = leader_client.get(f"/collectives/{activity_event.id}")
    assert response.headers["Location"].startswith(f"/collectives/{activity_event.id}")


def test_event_deletion(leader_client, event, event1_with_reg):
    """Test leader delete rights"""

    # Leader can delete their event if no reg
    response = leader_client.post(
        url_for("event.delete_event", event_id=event.id), follow_redirects=True
    )
    assert response.status_code == 200
    assert "error message" not in response.text

    # Leader cannot delete event with reg
    response = leader_client.post(
        url_for("event.delete_event", event_id=event1_with_reg.id),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "error message" in response.text


def test_supervisor_event_deletion(
    supervisor_client, event1_with_reg, event2, paying_event, enable_payment
):
    """Test supervisor delete rights"""

    # Supervisor can delete events with registrations
    response = supervisor_client.post(
        url_for("event.delete_event", event_id=event1_with_reg.id),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "error message" not in response.text

    # Cannot delete event with payments

    payment = Payment(
        buyer=supervisor_client.user, item_price=paying_event.payment_items[0].prices[0]
    )
    db.session.add(payment)
    db.session.commit()
    response = supervisor_client.post(
        url_for("event.delete_event", event_id=paying_event.id),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "error message" in response.text
    assert "car des paiements y sont associés" in response.text

    # Cannot delete event with dependent conditions
    group0 = UserGroup()
    gec = GroupEventCondition(event_id=event2.id)
    db.session.add(gec)
    group0.event_conditions.append(gec)
    db.session.add(group0)
    db.session.commit()

    response = supervisor_client.post(
        url_for("event.delete_event", event_id=event2.id),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "error message" in response.text
    assert "car des restrictions" in response.text


def test_unauthenticated(client, event1_with_reg):
    """Test acces to event description by an unauthenticated client"""
    response = client.get(f"/collectives/{event1_with_reg.id}")
    assert response.status_code == 302
    assert (
        response.headers["Location"]
        == f"/auth/login?next=%2Fcollectives%2F{event1_with_reg.id}"
    )

    # External event should be visible to unauthenticated users
    event1_with_reg.visibility = EventVisibility.External
    db.session.add(event1_with_reg)
    db.session.commit()

    response = client.get(f"/collectives/{event1_with_reg.id}-some-valid-slug")
    assert response.status_code == 200


def test_crawler(client, event):
    """Test acces to event description by an unauthenticated crawler"""
    headers = {
        "User-Agent": "facebookexternalhit/1.0 (+http://www.facebook.com/externalhit_uatext.php)"
    }

    event.start = datetime(2072, 10, 20, 0, 0, 0)
    event.end = datetime(2072, 10, 20, 0, 0, 0)

    response = client.get(f"/collectives/{event.id}", headers=headers)
    assert response.status_code == 302
    assert response.headers["Location"] == f"/collectives/{event.id}/preview"

    response_preview = client.get(response.headers["Location"], headers=headers)
    assert response_preview.status_code == 200
    soup = BeautifulSoup(response_preview.text, features="lxml")
    assert (
        soup.select_one('meta[property="og:title"]')["content"]
        == "Collectives: New collective "
    )
    assert (
        soup.select_one('meta[property="og:url"]')["content"]
        == f"/collectives/{event.id}-new-collective"
    )
    assert soup.select_one('meta[property="og:image"]')["content"].startswith(
        "http://localhost/static/caf/logo.svg?v="
    )

    description = soup.select_one('meta[property="og:description"]')["content"]

    assert (
        description == "Collective Alpinisme - jeudi 20 octobre 2072 - 10 places - "
        "Par Romeo CAPO - Lorem ipsum dolor sit amet, consectetur adipiscing elit. "
        "Quisque mollis vitae diam at hendrerit...."
    )

    # Test an event with a photo
    event.photo = "test.jpg"
    response = client.get(response.headers["Location"], headers=headers)
    assert response.status_code == 200
    soup = BeautifulSoup(response.text, features="lxml")
    assert (
        "imgsizer/test.jpg" in soup.select_one('meta[property="og:image"]')["content"]
    )

    # No user agent means not a crawler
    headers = {"User-Agent": ""}
    response = client.get(f"/collectives/{event.id}", headers=headers)
    assert response.status_code == 302
    assert "preview" not in response.headers["Location"]


@pytest.mark.parametrize(
    "size,orientation,shown,phone,screen",
    [
        ((1600, 900), None, (1600, 900), (800, 450), (1600, 900)),
        ((600, 400), None, (600, 400), (600, 400), (600, 400)),
        ((3000, 1000), None, (3000, 1000), (800, 266), (1920, 640)),
        # Turned by the camera
        ((1600, 1200), 6, (1200, 1600), (800, 1066), (1200, 1600)),
        ((1600, 1200), 8, (1200, 1600), (800, 1066), (1200, 1600)),
        ((1600, 1200), 3, (1600, 1200), (800, 600), (1600, 1200)),
    ],
)
def test_event_page_photo(
    user1_client, event, app, tmp_path, size, orientation, shown, phone, screen
):
    """Test the size of the cover photo and of the files served for it."""
    app.upload_set_config["photos"].destination = str(tmp_path)
    app.config["IMAGES_PATH"] = [str(tmp_path)]
    app.config["IMAGES_CACHE"] = str(tmp_path / "cache")
    # A red top left corner, to see which way up the photo is
    image = Image.new("RGB", size, "white")
    image.paste("red", (0, 0, size[0] // 4, size[1] // 4))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    image.save(tmp_path / "cover.jpg", exif=exif)
    event.photo = "cover.jpg"
    db.session.commit()

    response = user1_client.get(f"/collectives/{event.id}", follow_redirects=True)
    soup = BeautifulSoup(response.text, features="lxml")
    island = soup.select_one('[data-react-island="EventPage"] script')
    props = json.loads(island.string)

    def served(url):
        return Image.open(BytesIO(user1_client.get(url).data))

    assert (props["photoWidth"], props["photoHeight"]) == shown
    assert served(props["photoPhoneUrl"]).size == phone
    result = served(props["photoUrl"])
    assert result.size == screen
    corners = {None: (0, 0), 3: (1, 1), 6: (1, 0), 8: (0, 1)}
    x, y = corners[orientation]
    red = result.convert("RGB").getpixel(
        (x * (result.width - 3) + 1, y * (result.height - 3) + 1)
    )
    assert red[0] > 200 and red[1] < 60


def test_event_creation(leader_client):
    """Test regular event creation by a leader"""
    response = leader_client.get("/collectives/add")
    assert response.status_code == 200

    now = current_time()
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    data = {
        "update_activity": "0",
        "event_type_id": "1",
        "single_activity_type": alpinisme.id,
        "leader_actions-0-leader_id": leader_client.user.id,
        "main_leader_id": leader_client.user.id,
        "add_leader": "0",
        "update_leaders": "0",
        "title": "Test collectives",
        "status": int(EventStatus.Confirmed),
        "num_slots": "5",
        "start": (now + timedelta(days=10)).strftime("%Y-%m-%d %X"),
        "end": (now + timedelta(days=10, hours=3)).strftime("%Y-%m-%d %X"),
        "num_online_slots": "4",
        "num_waiting_list": "5",
        "registration_open_time": (now - timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "registration_close_time": (now + timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "description": """**Lorem ipsum** dolor sit amet, consectetur adipiscing elit.
                                Cras sodales ut ipsum sit amet ultrices. Curabitur aliquet
                                id dolor et maximus. Praesent iaculis pretium orci vitae
                                laoreet. Phasellus laoreet iaculis justo, in vulputate augue
                                bibendum et. _Vestibulum dapibus_ posuere sagittis. Praesent
                                commodo facilisis orci. Sed a volutpat ex. Donec in quam ornare,
                                tempus orci in, semper nisl.""",
        "tag_list": "6",
        "search_terms": "",
        "duplicate_event": "",
        "parent_event_id": "",
        "edit_session_id": "ef32c979-57f6-48f8-a8d5-753050ff2f54",
    }
    response = leader_client.post("/collectives/add", data=data, follow_redirects=True)
    assert response.status_code == 200
    assert "collectives/add" not in response.request.path
    props = utils.load_event_page_props(response.text)
    assert props["title"] == data["title"]
    assert props["takenSlots"] == 0
    assert props["numSlots"] == int(data["num_slots"])
    assert "Alpinisme" in [icon["title"] for icon in props["activityIcons"]]
    assert any(t["title"] == "Handicaf" for t in props["tags"])
    assert "<strong>Lorem ipsum</strong>" in props["renderedDescription"]


def test_event_displays_description_and_prices(user1_client, paying_event):
    """Test that description and enabled prices are serialized for the EventPage island."""
    response = user1_client.get(
        f"/collectives/{paying_event.id}", follow_redirects=True
    )
    assert response.status_code == 200
    props = utils.load_event_page_props(response.text)
    assert paying_event.rendered_description == props["renderedDescription"]
    assert "Lorem ipsum" in props["renderedDescription"]
    expected_prices = [
        (item.title, price.title)
        for item in paying_event.payment_items
        for price in item.prices
        if price.enabled
    ]
    actual_prices = [(p["itemTitle"], p["priceTitle"]) for p in props["prices"]]
    assert actual_prices == expected_prices


def test_draft_event_notification_sent_by_default(
    leader_client, mail_success_monkeypatch
):
    """Test that notification is sent when creating a draft event (default config)"""
    response = leader_client.get("/collectives/add")
    assert response.status_code == 200

    now = current_time()
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    data = {
        "update_activity": "0",
        "event_type_id": "1",
        "single_activity_type": alpinisme.id,
        "leader_actions-0-leader_id": leader_client.user.id,
        "main_leader_id": leader_client.user.id,
        "add_leader": "0",
        "update_leaders": "0",
        "title": "Test draft event",
        "status": int(EventStatus.Pending),
        "num_slots": "5",
        "start": (now + timedelta(days=10)).strftime("%Y-%m-%d %X"),
        "end": (now + timedelta(days=10, hours=3)).strftime("%Y-%m-%d %X"),
        "num_online_slots": "4",
        "num_waiting_list": "5",
        "registration_open_time": (now - timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "registration_close_time": (now + timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "description": "Test draft event description",
        "tag_list": "6",
        "search_terms": "",
        "duplicate_event": "",
        "parent_event_id": "",
        "edit_session_id": "test-draft-default",
    }
    response = leader_client.post("/collectives/add", data=data, follow_redirects=True)
    assert response.status_code == 200
    mails_to_activity = mail_success_monkeypatch.sent_to("dev-collectives@cafannecy.fr")
    assert len(mails_to_activity) == 1
    assert "Test draft event" in mails_to_activity[0]["message"]
    assert "En attente" in mails_to_activity[0]["subject"]


def test_draft_event_create_notification_not_sent_if_disabled_by_config(
    leader_client, mail_success_monkeypatch, configuration_override
):
    """Test that no notification is sent when creating a draft event when config.NEW_EVENT_NOTIFICATION_ON_CONFIRM is True"""
    configuration_override("NEW_EVENT_NOTIFICATION_ON_CONFIRM", True)
    response = leader_client.get("/collectives/add")
    assert response.status_code == 200

    now = current_time()
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    data = {
        "update_activity": "0",
        "event_type_id": "1",
        "single_activity_type": alpinisme.id,
        "leader_actions-0-leader_id": leader_client.user.id,
        "main_leader_id": leader_client.user.id,
        "add_leader": "0",
        "update_leaders": "0",
        "title": "Test draft event with config",
        "status": int(EventStatus.Pending),
        "num_slots": "5",
        "start": (now + timedelta(days=10)).strftime("%Y-%m-%d %X"),
        "end": (now + timedelta(days=10, hours=3)).strftime("%Y-%m-%d %X"),
        "num_online_slots": "4",
        "num_waiting_list": "5",
        "registration_open_time": (now - timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "registration_close_time": (now + timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "description": "Test draft event description",
        "tag_list": "6",
        "search_terms": "",
        "duplicate_event": "",
        "parent_event_id": "",
        "edit_session_id": "test-draft-config-disabled",
    }
    initial_mail_count = mail_success_monkeypatch.sent_mail_count()
    response = leader_client.post("/collectives/add", data=data, follow_redirects=True)
    assert response.status_code == 200
    assert mail_success_monkeypatch.sent_mail_count() == initial_mail_count


def test_confirmed_event_notification(leader_client, mail_success_monkeypatch):
    """Test that notification is sent when creating a confirmed event"""
    response = leader_client.get("/collectives/add")
    assert response.status_code == 200

    now = current_time()
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    data = {
        "update_activity": "0",
        "event_type_id": "1",
        "single_activity_type": alpinisme.id,
        "leader_actions-0-leader_id": leader_client.user.id,
        "main_leader_id": leader_client.user.id,
        "add_leader": "0",
        "update_leaders": "0",
        "title": "Test confirmed event",
        "status": int(EventStatus.Confirmed),
        "num_slots": "5",
        "start": (now + timedelta(days=10)).strftime("%Y-%m-%d %X"),
        "end": (now + timedelta(days=10, hours=3)).strftime("%Y-%m-%d %X"),
        "num_online_slots": "4",
        "num_waiting_list": "5",
        "registration_open_time": (now - timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "registration_close_time": (now + timedelta(days=5)).strftime("%Y-%m-%d %X"),
        "description": "Test confirmed event description",
        "tag_list": "6",
        "search_terms": "",
        "duplicate_event": "",
        "parent_event_id": "",
        "edit_session_id": "test-confirmed-event",
    }
    response = leader_client.post("/collectives/add", data=data, follow_redirects=True)
    assert response.status_code == 200
    mails_to_activity = mail_success_monkeypatch.sent_to("dev-collectives@cafannecy.fr")
    assert len(mails_to_activity) == 1
    assert "Test confirmed event" in mails_to_activity[0]["message"]
    assert "En attente" not in mails_to_activity[0]["subject"]


def test_event_modification(event, leader_client):
    """Test various event modifications."""
    response = leader_client.get(f"/collectives/{event.id}/edit")
    assert response.status_code == 200

    data = utils.load_data_from_form(response.text, "form_edit_event")
    data["status"] = int(EventStatus.Cancelled)
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    assert f"collectives/{event.id}-" in response.request.path, (
        "There is an error in request"
    )
    props = utils.load_event_page_props(response.text)
    assert props["statusBadge"]["label"] == "Annulée"

    data["status"] = int(EventStatus.Pending)
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    assert f"collectives/{event.id}-" in response.request.path, (
        "There is an error in request"
    )
    props = utils.load_event_page_props(response.text)
    assert props["statusBadge"]["label"] == "En attente"

    data["description"] = "New **description** for you"
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    assert f"collectives/{event.id}-" in response.request.path, (
        "There is an error in request"
    )
    props = utils.load_event_page_props(response.text)
    assert "New <strong>description</strong> for you" in props["renderedDescription"]


def test_draft_to_confirmed_sends_notification_with_config(
    event, leader_client, mail_success_monkeypatch, configuration_override
):
    """Test that modifying a draft event to confirmed sends a notification when config is enabled"""
    configuration_override("NEW_EVENT_NOTIFICATION_ON_CONFIRM", True)
    response = leader_client.get(f"/collectives/{event.id}/edit")
    assert response.status_code == 200

    data = utils.load_data_from_form(response.text, "form_edit_event")
    data["status"] = int(EventStatus.Pending)
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200

    initial_mail_count = mail_success_monkeypatch.sent_mail_count()

    response = leader_client.get(f"/collectives/{event.id}/edit")
    assert response.status_code == 200
    data = utils.load_data_from_form(response.text, "form_edit_event")
    data["status"] = int(EventStatus.Confirmed)
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    assert mail_success_monkeypatch.sent_mail_count() == initial_mail_count + 1
    mails_to_activity = mail_success_monkeypatch.sent_to("dev-collectives@cafannecy.fr")
    assert len(mails_to_activity) == 1
    assert "En attente" not in mails_to_activity[0]["subject"]


def test_event_duplication(leader_client, paying_event):
    """Test the event duplication functionnality"""

    # Add a question to check that it will be correctly duplicated
    paying_event.questions.append(
        Question(
            title="Question",
            description="",
            choices="A\nB\nC\n",
            question_type=QuestionType.MultipleChoices,
            enabled=True,
            required=True,
        )
    )
    db.session.commit()

    response = leader_client.get(f"/collectives/{paying_event.id}/duplicate")
    assert response.status_code == 200

    data = utils.load_data_from_form(response.text, "form_edit_event")
    now = current_time()
    data["start"] = (now + timedelta(days=33)).strftime("%Y-%m-%d %X")
    data["end"] = (now + timedelta(days=33, hours=3)).strftime("%Y-%m-%d %X")
    response = leader_client.post("/collectives/add", data=data)
    assert response.status_code == 302
    new_id = re.search(r"/collectives/([0-9]+)", response.location)[1]
    new_event = db.session.get(Event, new_id)

    attributes = [
        "title",
        "rendered_description",
        "photo",
        "num_slots",
        "num_online_slots",
        "registration_open_time",
        "registration_close_time",
        "status",
        "leaders",
        "main_leader",
        "event_type",
        "activity_types",
        "tags",
        "user_group",
    ]
    for attribute in attributes:
        assert getattr(new_event, attribute) == getattr(paying_event, attribute)

    assert paying_event.description in new_event.description

    assert len(new_event.payment_items) == len(paying_event.payment_items)
    assert (
        new_event.payment_items[0].prices[0].amount
        == paying_event.payment_items[0].prices[0].amount
    )
    assert len(new_event.questions) == len(paying_event.questions)
    assert (
        new_event.questions[0].choices_array()
        == paying_event.questions[0].choices_array()
    )


def test_event_export_list(leader_client, event1_with_reg, user2):
    """Test result of user export function"""

    url = f"/collectives/{event1_with_reg.id}/export_registered_users"
    response = leader_client.get(url)
    assert response.status_code == 200
    assert response.content_length > 4000
    assert (
        response.content_type
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    workbook = load_workbook(filename=BytesIO(response.data))
    worksheet = workbook.active
    assert worksheet.max_row == 5
    assert worksheet.max_column == 6
    assert worksheet["A3"].value == user2.license
    assert worksheet["B3"].value == user2.first_name
    assert worksheet["C3"].value == user2.last_name.upper()
    assert worksheet["D3"].value == user2.phone
    assert worksheet["E3"].value == user2.mail


def test_event_print(leader_client, event1_with_reg, user2):
    """Test result of user list print function"""
    url = f"/collectives/{event1_with_reg.id}/print"
    response = leader_client.get(url)
    assert response.status_code == 200
    assert event1_with_reg.title in response.text
    assert user2.full_name() in response.text
    assert user2.license in response.text
    assert event1_with_reg.leaders[0].full_name() in response.text
    assert event1_with_reg.rendered_description in response.text


def test_update_attendance(
    leader_client, event1_with_reg_waiting_list, mail_success_monkeypatch
):
    """Test leader changing status of registrations"""

    event = event1_with_reg_waiting_list
    db.session.commit()

    active_reg = event.active_registrations()[0]
    waiting_reg = event.waiting_registrations()[0]

    # Reject one previously active, confirms a previously waiting
    data = {
        f"reg_{active_reg.id}": RegistrationStatus.Rejected.value,
        f"reg_{waiting_reg.id}": RegistrationStatus.Active.value,
        "rejection-reason": "<test>",
    }

    response = leader_client.post(f"/collectives/{event.id}/attendance", data=data)

    assert response.status_code == 302

    db.session.expire(active_reg)
    db.session.expire(waiting_reg)
    assert active_reg.status == RegistrationStatus.Rejected
    assert waiting_reg.status == RegistrationStatus.Active

    assert len(event.registrations) == 4
    assert len(event.active_registrations()) == 2
    assert len(event.waiting_registrations()) == 1

    assert mail_success_monkeypatch.sent_mail_count() == 2
    reject_mail = mail_success_monkeypatch.sent_to(active_reg.user.mail)[0]
    confirm_mail = mail_success_monkeypatch.sent_to(waiting_reg.user.mail)[0]

    assert "<test>" in reject_mail["message"]
    assert "participation" in confirm_mail["subject"].lower()
    assert "Si vous ne pouvez plus" in confirm_mail["message"]
    assert "bientôt" not in confirm_mail["message"]

    # Test deleting the registration
    # First transition is valid, the second is not
    data = {
        f"reg_{active_reg.id}": RegistrationStatus.ToBeDeleted.value,
        f"reg_{waiting_reg.id}": RegistrationStatus.ToBeDeleted.value,
    }

    response = leader_client.post(f"/collectives/{event.id}/attendance", data=data)
    assert response.status_code == 302

    db.session.expire(waiting_reg)
    assert waiting_reg.status == RegistrationStatus.Active

    assert len(event.registrations) == 3
    assert len(event.active_registrations()) == 2
    assert len(event.waiting_registrations()) == 1


def test_update_attendance_upcoming_event(
    leader_client, event1_with_reg_waiting_list, mail_success_monkeypatch
):
    """Test leader changing status of registrations for an event that starts soon"""

    event = event1_with_reg_waiting_list
    event.start = current_time() + timedelta(hours=1)
    db.session.commit()

    waiting_reg = event.waiting_registrations()[0]

    # Reject one previously active, confirms a previously waiting
    data = {
        f"reg_{waiting_reg.id}": RegistrationStatus.Active.value,
    }

    response = leader_client.post(f"/collectives/{event.id}/attendance", data=data)
    assert response.status_code == 302

    db.session.expire(waiting_reg)
    assert waiting_reg.status == RegistrationStatus.Active

    assert len(event.registrations) == 4
    assert len(event.active_registrations()) == 3
    assert len(event.waiting_registrations()) == 1

    assert mail_success_monkeypatch.sent_mail_count() == 1
    confirm_mail = mail_success_monkeypatch.sent_to(waiting_reg.user.mail)[0]

    assert "participation" in confirm_mail["subject"].lower()
    assert "bientôt" in confirm_mail["message"]


def test_preview_redirects_non_crawlers(client, event):
    """A regular browser is redirected from the preview to the event page."""
    event.visibility = EventVisibility.External
    db.session.commit()

    response = client.get(f"/collectives/{event.id}/preview")
    assert response.status_code == 302
    assert "preview" not in response.headers["Location"]


def test_preview_hides_non_public_events(client, draft_event, activity_event):
    """Crawlers cannot preview pending or activity-only events.

    The 404 handler redirects unknown pages to the event list."""
    headers = {
        "User-Agent": "facebookexternalhit/1.0 (+http://www.facebook.com/externalhit_uatext.php)"
    }
    for hidden_event in (draft_event, activity_event):
        response = client.get(
            f"/collectives/{hidden_event.id}/preview", headers=headers
        )
        assert response.status_code == 302
        assert response.headers["Location"] == "/collectives/"


def test_event_condition_title_is_escaped_in_script(leader_client, event, event2):
    """An event title cannot break out of the script block of the edit page."""
    payload = "</script><script>alert(1)</script>"
    event2.title = payload
    group = UserGroup()
    condition = GroupEventCondition(event_id=event2.id)
    group.event_conditions.append(condition)
    db.session.add(group)
    db.session.commit()
    event.user_group = group
    db.session.commit()

    response = leader_client.get(f"/collectives/{event.id}/edit")
    assert response.status_code == 200
    assert payload not in response.text
    assert "\\u003c/script\\u003e\\u003cscript\\u003ealert(1)" in response.text


def test_event_license_seniority_restriction(event, leader_client):
    """Test setting, displaying and removing a license seniority restriction."""
    response = leader_client.get(f"/collectives/{event.id}/edit")
    assert response.status_code == 200
    assert "ancienneté maximale" in response.text.lower()
    assert "indiquez 1" in response.text

    data = utils.load_data_from_form(response.text, "form_edit_event")
    data["user_group-license_max_seniority"] = "0"
    data["user_group-license_seniority_mode"] = "0"
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    props = utils.load_event_page_props(response.text)
    assert "nouveaux adhérents de la saison" in props["conditions"]["userGroupTextHtml"]

    db.session.refresh(event)
    conditions = event.user_group.license_seniority_conditions
    assert len(conditions) == 1
    assert conditions[0].max_seniority == 0
    assert not conditions[0].invert

    # Editing updates the existing condition
    data["user_group-license_max_seniority"] = "2"
    data["user_group-license_seniority_mode"] = "1"
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    db.session.refresh(event)
    conditions = event.user_group.license_seniority_conditions
    assert len(conditions) == 1
    assert conditions[0].max_seniority == 2
    assert conditions[0].invert

    # A negative seniority is refused
    data["user_group-license_max_seniority"] = "-1"
    response = leader_client.post(f"/collectives/{event.id}/edit", data=data)
    db.session.refresh(event)
    assert event.user_group.license_seniority_conditions[0].max_seniority == 2

    # A restriction without seniority is refused
    data["user_group-license_max_seniority"] = ""
    response = leader_client.post(f"/collectives/{event.id}/edit", data=data)
    assert "Indiquez l&#39;ancienneté maximale" in response.text
    db.session.refresh(event)
    assert event.user_group.license_seniority_conditions[0].max_seniority == 2

    # Selecting "no restriction" removes it, whatever the seniority field holds
    data["user_group-license_max_seniority"] = "2"
    data["user_group-license_seniority_mode"] = ""
    response = leader_client.post(
        f"/collectives/{event.id}/edit", data=data, follow_redirects=True
    )
    assert response.status_code == 200
    db.session.refresh(event)
    assert event.user_group is None or not event.user_group.has_conditions()


def test_event_index_react_island(user1_client):
    """Test that the events homepage mounts the EventList React island with props."""
    response = user1_client.get("/collectives/")
    assert response.status_code == 200
    soup = BeautifulSoup(response.text, "html.parser")
    island = soup.find(attrs={"data-react-island": "EventList"})
    assert island is not None
    props_script = island.find("script", attrs={"data-island-props": True})
    assert props_script is not None
    assert "activityGroups" in props_script.text
    assert "eventTypes" in props_script.text
    assert "eventTags" in props_script.text


def test_registration_countdown(client, user1, user2, leader_user, event):
    """Test countdownSeconds prop before registrations open."""
    event.visibility = EventVisibility.External
    event.registration_open_time = current_time() + timedelta(minutes=10)
    db.session.commit()

    # Unauthenticated visitor never gets a countdown or reload
    response = client.get(f"/collectives/{event.id}-x")
    assert response.status_code == 200
    assert utils.load_event_page_props(response.text)["countdownSeconds"] is None

    # Leader never gets a countdown or reload
    login(client, leader_user)
    response = client.get(f"/collectives/{event.id}-x")
    assert response.status_code == 200
    assert utils.load_event_page_props(response.text)["countdownSeconds"] is None

    # Eligible authenticated member within 24h sees the countdown
    login(client, user1)
    response = client.get(f"/collectives/{event.id}-x")
    assert response.status_code == 200
    props = utils.load_event_page_props(response.text)
    assert props["cardState"] == "not_yet_open"
    assert props["countdownSeconds"] is not None
    assert 0 < props["countdownSeconds"] <= 600
    # The page is not reloaded at opening: the island needs the state to switch to
    assert props["cardStateAtOpening"] == "open"

    # Same, but the event is full at opening: the member can join the waiting list
    event.num_slots = 1
    event.num_online_slots = 1
    event.num_waiting_list = 5
    event.registrations.append(
        Registration(
            user_id=user2.id,
            status=RegistrationStatus.Active,
            level=RegistrationLevels.Normal,
            is_self=True,
        )
    )
    db.session.commit()
    response = client.get(f"/collectives/{event.id}-x")
    props = utils.load_event_page_props(response.text)
    assert props["cardState"] == "not_yet_open"
    assert props["cardStateAtOpening"] == "full_waiting_list_open"

    # No countdown when registrations open in more than 24 hours
    event.registration_open_time = current_time() + timedelta(days=2)
    db.session.commit()
    response = client.get(f"/collectives/{event.id}-x")
    assert response.status_code == 200
    assert utils.load_event_page_props(response.text)["countdownSeconds"] is None
    assert utils.load_event_page_props(response.text)["cardStateAtOpening"] is None

    # Ineligible member (missing phone) never gets a countdown or reload
    event.registration_open_time = current_time() + timedelta(minutes=10)
    user1.phone = None
    db.session.commit()
    response = client.get(f"/collectives/{event.id}-x")
    assert response.status_code == 200
    assert utils.load_event_page_props(response.text)["countdownSeconds"] is None
    logout(client)


def test_paid_event_page_leaves_prices_to_the_modal(
    client, user1, paying_event, enable_payment
):
    """The page of an open paid event does not embed the prices of the modal."""
    login(client, user1)
    response = client.get(f"/collectives/{paying_event.id}-x")
    assert response.status_code == 200
    props = utils.load_event_page_props(response.text)
    assert props["cardState"] == "open"
    assert props["paymentChoiceForm"] is None
    assert (
        props["paymentChoicesUrl"] == f"/api/event/{paying_event.id}/payment-choices/"
    )
    logout(client)
