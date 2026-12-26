"""Module to test extranet calls"""

# pylint: disable=unused-argument

from collectives.models import (
    ConfirmationToken,
    ConfirmationTokenType,
    User,
    UserType,
    db,
)
from tests import fixtures, mock, utils
from tests.mock.extranet import (
    EXPIRED_LICENSE,
    VALID_LICENSE,
    VALID_LICENSE_WITH_NO_EMAIL,
    VALID_LICENSES,
    VALID_USER_EMAIL,
    VALID_USER_EMERGENCY,
)
from tests.mock.mail import mail_success_monkeypatch


def test_create_account(client, extranet_monkeypatch):
    """Test valid account creation."""

    # Setup conf as extranet account creation

    # First signup stage
    response = client.get("/auth/signup")
    assert response.status_code == 200
    data = {
        "mail": mock.extranet.VALID_USER_EMAIL,
        "license": mock.extranet.VALID_LICENSE,
        "date_of_birth": mock.extranet.VALID_USER_DOB,
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 302
    assert "flash-error" not in response.text
    assert mock.extranet.STORED_TOKEN is not None

    try:
        # Use token to confirm signup
        response = client.get(
            f"/auth/process_confirmation/{mock.extranet.STORED_TOKEN.uuid}"
        )
        assert response.status_code == 200
        data = {
            "password": fixtures.user.PASSWORD,
            "confirm": fixtures.user.PASSWORD,
            "legal_accepted": 1,
        }
        response = client.post(
            f"/auth/process_confirmation/{mock.extranet.STORED_TOKEN.uuid}", data=data
        )
        assert response.status_code == 302
        assert "flash-error" not in response.text
        user = User.query.filter_by(mail="test@example.com").first()
        assert user is not None

        try:
            # test user login capability
            data = {"login": user.mail, "password": fixtures.user.PASSWORD}
            response = client.post("/auth/login", data=data, follow_redirects=True)
            assert response.status_code == 200

            response = client.get(f"/profile/user/{user.id}")
            assert response.status_code == 200

        # User cleanup
        finally:
            db.session.delete(user)
            db.session.commit()
    # Token cleanup
    finally:
        db.session.delete(mock.extranet.STORED_TOKEN)
        db.session.commit()


def _all_signup_errors(response_text: str) -> list[str]:
    """Collect field errors and genericError from the AuthSignup island props."""
    props = utils.load_island_props(response_text, "AuthSignup")
    errors = [err for field in props["form"]["fields"] for err in field["errors"]]
    if props["form"]["genericError"]:
        errors.append(props["form"]["genericError"])
    return errors


def test_wrong_create_account(client, extranet_monkeypatch):
    """Test valid account creation."""

    # wrong date of birth
    data = {
        "mail": "test@example.com",
        "license": mock.extranet.VALID_LICENSE,
        "date_of_birth": "2000-01-01",
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 200
    assert _all_signup_errors(response.text)

    # wrong email
    data = {
        "mail": "wrong@example.com",
        "license": mock.extranet.VALID_LICENSE,
        "date_of_birth": "2022-10-04",
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 200
    assert _all_signup_errors(response.text)

    # license from other club
    data = {
        "mail": "test@example.com",
        "license": mock.extranet.OTHER_CLUB_LICENSE,
        "date_of_birth": "2022-10-04",
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 200
    errors = _all_signup_errors(response.text)
    assert any("licence doit contenir" in err for err in errors)


def test_signup_licence_nocheck(client, extranet_monkeypatch):
    """Test the licence check during signup without club licence check"""

    # First signup stage
    response = client.get("/auth/signup")
    assert response.status_code == 200
    data = {
        "mail": mock.extranet.VALID_USER_EMAIL,
        "license": mock.extranet.VALID_LICENSE,
        "date_of_birth": mock.extranet.VALID_USER_DOB,
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 302
    assert "flash-error" not in response.text
    assert mock.extranet.STORED_TOKEN is not None


def test_signup_licence_check_wrong_club(client, extranet_monkeypatch):
    """Test the not valdi licence during signup with club licence check"""

    # First signup stage
    response = client.get("/auth/signup")
    assert response.status_code == 200
    data = {
        "mail": mock.extranet.VALID_USER_EMAIL,
        "license": mock.extranet.OTHER_CLUB_LICENSE,
        "date_of_birth": mock.extranet.VALID_USER_DOB,
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 200
    assert _all_signup_errors(response.text)


def test_extranet_password_rescue(
    extranet_user, client, extranet_monkeypatch, mail_success_monkeypatch
):
    """Test to get a new password and new license."""

    extranet_user.type = UserType.Extranet
    extranet_user.license = EXPIRED_LICENSE
    db.session.add(extranet_user)
    db.session.commit()

    response = client.get("/auth/recover")
    assert response.status_code == 200

    data = {
        "mail": extranet_user.mail,
        "license": VALID_LICENSE,
        "date_of_birth": extranet_user.date_of_birth,
    }

    response = client.post("/auth/recover", data=data)

    assert mail_success_monkeypatch.sent_mail_count() == 1

    sent_mail = mail_success_monkeypatch.sent_to(extranet_user.mail)[0]
    assert "Bonjour JEAN NOE," in sent_mail["message"]

    assert response.status_code == 302

    token = (
        db.session.query(ConfirmationToken)
        .filter(ConfirmationToken.existing_user_id == extranet_user.id)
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
        "/auth/login", data={"login": extranet_user.mail, "password": "TTaa123++"}
    )
    assert response.headers["Location"] in ["http://localhost/", "/"]

    assert extranet_user.license == VALID_LICENSE


def test_extranet_password_rescue_duplicate_mail(
    extranet_user, user1, client, extranet_monkeypatch, mail_success_monkeypatch
):
    """Test to get a new password in case of double email.

    user1 is an user to check what happens in case of double email"""

    user1.mail = extranet_user.mail
    db.session.add(user1)
    db.session.commit()

    response = client.get("/auth/recover")
    assert response.status_code == 200

    data = {
        "mail": extranet_user.mail,
        "license": VALID_LICENSE,
        "date_of_birth": extranet_user.date_of_birth,
    }

    response = client.post("/auth/recover", data=data)

    assert mail_success_monkeypatch.sent_mail_count() == 1

    assert response.status_code == 302


def test_extranet_password_rescue_expiration_duplicate_mail(
    extranet_user, user1, client, extranet_monkeypatch, mail_success_monkeypatch
):
    """Test to get a new password and new license.

    user1 is an user to check what happens in case of double email"""

    extranet_user.type = UserType.Extranet
    extranet_user.license = EXPIRED_LICENSE
    db.session.add(extranet_user)
    user1.mail = extranet_user.mail
    db.session.add(user1)
    db.session.commit()

    response = client.get("/auth/recover")
    assert response.status_code == 200

    data = {
        "mail": extranet_user.mail,
        "license": VALID_LICENSE,
        "date_of_birth": extranet_user.date_of_birth,
    }

    response = client.post("/auth/recover", data=data)

    assert mail_success_monkeypatch.sent_mail_count() == 1

    assert response.status_code == 302


def test_extranet_duplicate_signup(
    extranet_user, client, mail_success_monkeypatch, extranet_monkeypatch
):
    """Invalid signup of a user with an existing account"""

    # Same license
    data = {
        "mail": extranet_user.mail,
        "license": extranet_user.license,
        "date_of_birth": extranet_user.date_of_birth,
    }
    response = client.post("/auth/signup", data=data)
    assert len(_all_signup_errors(response.text)) >= 1


def test_extranet_same_email_signup(
    extranet_user, client, mail_success_monkeypatch, extranet_monkeypatch
):
    """Signup of a user with a mail already used by an account"""

    data = {
        "mail": extranet_user.mail,
        "license": VALID_LICENSES[1],
        "date_of_birth": extranet_user.date_of_birth,
    }
    response = client.post("/auth/signup", data=data)
    assert response.status_code == 302


def test_signup_and_recover_island_props(client, extranet_monkeypatch):
    """Signup and recover pages expose expected AuthSignup island props."""
    signup_resp = client.get("/auth/signup")
    assert signup_resp.status_code == 200
    assert "Se connecter" in signup_resp.text
    props = utils.load_island_props(signup_resp.text, "AuthSignup")
    assert props["mode"] == "extranet-signup"
    assert props["form"]["submitLabel"] == "Créer le compte"
    assert props["urls"]["legal"] == "/legal"
    license_field = next(f for f in props["form"]["fields"] if f["name"] == "license")
    assert license_field["inputMode"] == "numeric"

    recover_resp = client.get("/auth/recover")
    assert recover_resp.status_code == 200
    recover_props = utils.load_island_props(recover_resp.text, "AuthSignup")
    assert recover_props["mode"] == "recover"
    assert recover_props["title"] == "Récupérer mon compte"
    assert recover_props["form"]["submitLabel"] == "Récupérer le compte"

    # Unknown account in recover mode sets errorMustActivate
    missing_resp = client.post(
        "/auth/recover",
        data={
            "mail": VALID_USER_EMAIL,
            "license": VALID_LICENSE,
            "date_of_birth": mock.extranet.VALID_USER_DOB,
        },
    )
    missing_props = utils.load_island_props(missing_resp.text, "AuthSignup")
    assert missing_props["errorMustActivate"] is True


def test_check_token_and_process_confirmation_island_props(
    client, extranet_monkeypatch
):
    """Pending check_token and confirmation pages render their React islands."""
    token = ConfirmationToken(VALID_LICENSE, None)
    db.session.add(token)
    db.session.commit()
    try:
        pending_resp = client.get(f"/auth/check_token/{VALID_LICENSE}")
        assert pending_resp.status_code == 200
        assert '<meta http-equiv="refresh" content="2">' in pending_resp.text
        assert "Se connecter" in pending_resp.text
        pending_props = utils.load_island_props(pending_resp.text, "AuthCheckToken")
        assert pending_props["reloadUrl"] == f"/auth/check_token/{VALID_LICENSE}"

        confirm_resp = client.get(f"/auth/process_confirmation/{token.uuid}")
        assert confirm_resp.status_code == 200
        confirm_props = utils.load_island_props(
            confirm_resp.text, "AuthProcessConfirmation"
        )
        assert confirm_props["title"] == "Création de compte"
        assert confirm_props["isRecover"] is False
        pw_field = next(
            f for f in confirm_props["form"]["fields"] if f["name"] == "password"
        )
        assert pw_field["autocomplete"] == "new-password"
        assert pw_field["passwordReveal"] is True
        assert any(
            f["name"] == "legal_accepted" for f in confirm_props["form"]["fields"]
        )
    finally:
        db.session.delete(token)
        db.session.commit()

    # Invalid token redirects to signup with error flashed inside AuthSignup card
    invalid_resp = client.get(
        "/auth/process_confirmation/does-not-exist", follow_redirects=True
    )
    invalid_props = utils.load_island_props(invalid_resp.text, "AuthSignup")
    assert any(
        m["category"] == "error" and "invalide" in m["text"]
        for m in invalid_props["messages"]
    )
