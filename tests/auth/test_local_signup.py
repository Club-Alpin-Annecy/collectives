"""Test account creation of local user (ie not attached to
FFCAM extranet)"""

# pylint: disable=redefined-outer-name, unused-argument, unused-import

import pytest

from collectives.models import (
    Configuration,
    ConfigurationItem,
    ConfirmationToken,
    ConfirmationTokenType,
    User,
    UserType,
    db,
)
from tests import utils
from tests.mock.extranet import extranet_monkeypatch, local_accounts
from tests.mock.mail import mail_success_monkeypatch


@pytest.fixture
def example_data():
    """Random data to create a local account"""
    return {
        "mail": "test@example.org",
        "first_name": "Jane",
        "last_name": "Doe",
        "phone": "06 32 32 32 32",
        "emergency_contact_name": "Mark Doe",
        "emergency_contact_phone": "01 25 25 25 25",
        "license": "740000000000",
        "date_of_birth": "1950-12-12",
        "password": "Test1234!",
        "confirm": "Test1234!",
        "submit": "Créer le compte",
        "gender": "1",
        "legal_accepted": "y",
    }


def _all_signup_errors(response_text: str) -> list[str]:
    """Collect field errors and genericError from the AuthSignup island props."""
    props = utils.load_island_props(response_text, "AuthSignup")
    errors = [err for field in props["form"]["fields"] for err in field["errors"]]
    if props["form"]["genericError"]:
        errors.append(props["form"]["genericError"])
    return errors


def test_signup_names_the_club(client):
    """The subtitle of the signup page names the configured club."""

    def subtitle():
        response = client.get("/auth/signup")
        return utils.load_island_props(response.text, "AuthSignup")["subtitle"]

    assert subtitle() == (
        "Pour participer aux activités du [Nom du Club] dès à présent"
    )

    ConfigurationItem.query.filter_by(
        name="CLUB_NAME"
    ).one().content = "CAF de Chambéry"
    db.session.commit()
    Configuration.uncache("CLUB_NAME")
    try:
        assert subtitle() == (
            "Pour participer aux activités du CAF de Chambéry dès à présent"
        )
    finally:
        Configuration.uncache("CLUB_NAME")


def test_local_valid_signup(
    client, example_data, mail_success_monkeypatch, local_accounts
):
    """Valid signup of a user"""

    response = client.get("/auth/signup")
    assert response.status_code == 200

    props = utils.load_island_props(response.text, "AuthSignup")
    assert props["mode"] == "local-signup"
    assert props["form"]["id"] == "basic_form"
    assert props["form"]["fields"]

    response = client.post("/auth/signup", data=example_data)
    assert response.status_code == 302

    user = db.session.query(User).filter(User.mail == example_data["mail"]).first()
    assert user is not None
    assert user.type == UserType.UnverifiedLocal

    token = (
        db.session.query(ConfirmationToken)
        .filter(ConfirmationToken.existing_user_id == user.id)
        .first()
    )
    assert token is not None
    assert token.token_type == ConfirmationTokenType.ActivateAccount

    assert mail_success_monkeypatch.sent_mail_count() == 1

    response = client.post(
        "/auth/login",
        data={"login": example_data["mail"], "password": example_data["password"]},
    )
    assert response.headers["Location"] in [
        "http://localhost/auth/login",
        "/auth/login",
    ]

    response = client.get("auth/process_confirmation/" + token.uuid)
    assert response.status_code == 302

    response = client.post(
        "/auth/login",
        data={"login": example_data["mail"], "password": example_data["password"]},
    )
    assert response.headers["Location"] in ["http://localhost/", "/"]


def test_local_signup_no_phone(
    client, example_data, mail_success_monkeypatch, local_accounts
):
    """Invalid signup of a user"""

    response = client.get("/auth/signup")
    assert response.status_code == 200

    example_data["phone"] = ""

    response = client.post("/auth/signup", data=example_data)

    assert len(_all_signup_errors(response.text)) >= 1

    user = db.session.query(User).filter(User.mail == example_data["mail"]).first()
    assert user is None

    token = (
        db.session.query(ConfirmationToken)
        .filter(ConfirmationToken.user_license == example_data["license"])
        .first()
    )
    assert token is None

    assert mail_success_monkeypatch.sent_mail_count() == 0


def test_local_duplicate_signup(
    user1, client, mail_success_monkeypatch, local_accounts, example_data
):
    """Invalid signup of a user with an existing account (local accounts)"""

    example_data["license"] = user1.license
    response = client.post("/auth/signup", data=example_data)
    assert len(_all_signup_errors(response.text)) >= 1


def test_local_signup_honeypot_username_rejected(
    client, example_data, mail_success_monkeypatch, local_accounts
):
    """Signup should be rejected when honeypot field is filled."""

    example_data["username"] = "spam-bot"

    response = client.post("/auth/signup", data=example_data)
    assert response.status_code == 200
    assert len(_all_signup_errors(response.text)) >= 1

    user = db.session.query(User).filter(User.mail == example_data["mail"]).first()
    assert user is None
    assert mail_success_monkeypatch.sent_mail_count() == 0


def test_local_password_rescue(user1, client, mail_success_monkeypatch, local_accounts):
    """Test to get a new password"""

    user1.type = UserType.Local
    db.session.add(user1)
    db.session.commit()

    response = client.get("/auth/recover")
    assert response.status_code == 200

    data = {
        "mail": "uSer1@example.org",
        "license": user1.license,
        "date_of_birth": user1.date_of_birth,
    }

    response = client.post("/auth/recover", data=data)
    assert response.status_code == 302

    assert mail_success_monkeypatch.sent_mail_count() == 1

    sent_mail = mail_success_monkeypatch.sent_to(data["mail"])[0]
    assert f"Bonjour {user1.first_name}," in sent_mail["message"]

    token = (
        db.session.query(ConfirmationToken)
        .filter(ConfirmationToken.existing_user_id == user1.id)
        .first()
    )
    assert token is not None
    assert token.token_type == ConfirmationTokenType.RecoverAccount

    response = client.get("auth/process_confirmation/" + token.uuid)
    assert response.status_code == 200

    data = {"password": "TTaa123++", "confirm": "TTaa123++"}
    response = client.post("auth/process_confirmation/" + token.uuid, data=data)
    assert response.status_code == 302

    response = client.post(
        "/auth/login", data={"login": user1.mail, "password": "TTaa123++"}
    )
    assert response.headers["Location"] in ["http://localhost/", "/"]
