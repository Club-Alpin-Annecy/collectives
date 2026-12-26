""" " Testing authentication"""

from datetime import datetime

from collectives.models import UserType, db
from tests import utils
from tests.fixtures import user


def _field(props: dict, name: str) -> dict:
    return next(f for f in props["form"]["fields"] if f["name"] == name)


def test_login_page_island_props(client):
    """Login page mounts AuthLogin island preserving next param and links."""
    response = client.get("/auth/login?next=/collectives/42")
    assert response.status_code == 200
    assert "S'inscrire" in response.text
    props = utils.load_island_props(response.text, "AuthLogin")

    assert props["form"]["action"] == "/auth/login?next=/collectives/42"
    assert _field(props, "login")["label"] == "E-mail ou numéro de licence"
    assert _field(props, "login")["autocomplete"] == "username"
    assert _field(props, "password")["autocomplete"] == "current-password"
    assert _field(props, "password")["passwordReveal"] is True
    assert _field(props, "password")["value"] == ""
    assert _field(props, "remember_me")["type"] == "checkbox"
    assert props["urls"]["recover"] == "/auth/recover"
    assert props["urls"]["signup"] == "/auth/signup"
    assert props["layout"]["supportEmail"]


def test_wrong_login(client, app):
    """Invalid login redirects back and flashes error in island props."""
    response = client.post(
        "/auth/login",
        data={"login": "unknown", "password": app.config["ADMINPWD"]},
        follow_redirects=True,
    )
    props = utils.load_island_props(response.text, "AuthLogin")
    assert any(
        m["category"] == "error"
        and "Nom d'utilisateur ou mot de passe invalide." in m["text"]
        for m in props["messages"]
    )
    assert _field(props, "password")["value"] == ""
    # Flashes must not be rendered a second time by base.html
    assert 'class="messages"' not in response.text


def test_login_missing_fields_errors(client):
    """Submitting empty login form populates WTForms required errors in props."""
    response = client.post("/auth/login", data={"login": "", "password": ""})
    assert response.status_code == 200
    props = utils.load_island_props(response.text, "AuthLogin")
    assert _field(props, "login")["errors"]
    assert _field(props, "password")["errors"]


def test_login(client, app):
    """ "Valid login redirected to home page"""
    response = client.post(
        "/auth/login", data={"login": "admin", "password": app.config["ADMINPWD"]}
    )
    assert response.headers["Location"] in ["http://localhost/", "/"]


def test_spam_protection(client, user1):
    """ "Invalide login redirected to login page"""
    response = client.post(
        "/auth/login", data={"login": user1.mail, "password": "wRONG"}
    )
    assert response.location in [
        "http://localhost/auth/login",
        "/auth/login",
    ]

    response = client.post(
        "/auth/login", data={"login": user1.mail, "password": user.PASSWORD}
    )
    assert response.location == "/auth/login"

    user1.last_failed_login = datetime(2000, 1, 1)
    response = client.post(
        "/auth/login", data={"login": user1.mail, "password": user.PASSWORD}
    )
    assert response.location == "/"


def test_login_same_email_different_pwd(client, app, user1, user101_same_email):
    """Tests login with non-unique email addresses"""

    user1.password = "test123+!"
    db.session.add(user1)
    db.session.commit()

    # Connection with user101_same_email
    response = client.post(
        "/auth/login",
        data={"login": user101_same_email.mail, "password": user.PASSWORD},
    )
    assert response.location == "/"


def test_login_same_email_same_pwd(client, app, user1, user101_same_email):
    """Tests login with non-unique email addresses"""
    # Connection with user1
    response = client.post(
        "/auth/login",
        data={"login": user1.mail, "password": user.PASSWORD},
        follow_redirects=True,
    )
    props = utils.load_island_props(response.text, "AuthLogin")
    assert len(props["accounts"]) == 2
    assert {a["license"] for a in props["accounts"]} == {
        user1.license,
        user101_same_email.license,
    }
    assert _field(props, "password")["value"] == user.PASSWORD

    response = client.post(
        "/auth/login",
        data={"login": user1.license, "password": user.PASSWORD},
        follow_redirects=True,
    )
    assert user1.full_name() in response.text

    response = client.post("/auth/logout")

    # Connection with user101
    response = client.post(
        "/auth/login",
        data={"login": user101_same_email.license, "password": user.PASSWORD},
        follow_redirects=True,
    )
    assert user101_same_email.full_name() in response.text


def test_login_unverified_and_inactive_errors(client, user1):
    """Unverified and inactive accounts flash recovery links in island props."""
    user1.type = UserType.UnverifiedLocal
    db.session.add(user1)
    db.session.commit()

    response = client.post(
        "/auth/login",
        data={"login": user1.mail, "password": user.PASSWORD},
        follow_redirects=True,
    )
    props = utils.load_island_props(response.text, "AuthLogin")
    assert any(
        m["category"] == "error"
        and m["isHtml"] is True
        and "Compte non validé par mail" in m["text"]
        and "/auth/recover" in m["text"]
        for m in props["messages"]
    )

    user1.type = UserType.Local
    user1.enabled = False
    db.session.add(user1)
    db.session.commit()

    response = client.post(
        "/auth/login",
        data={"login": user1.mail, "password": user.PASSWORD},
        follow_redirects=True,
    )
    props = utils.load_island_props(response.text, "AuthLogin")
    assert any(
        m["category"] == "error"
        and m["isHtml"] is True
        and "Compte ou numéro de licence inactif" in m["text"]
        and "/auth/recover" in m["text"]
        for m in props["messages"]
    )
