""" " Testing authentication"""

import re
from datetime import datetime

from collectives.models import db
from tests.fixtures import user


def test_wrong_login(client, app):
    """ "Invalide login redirected to login page"""
    response = client.post(
        "/auth/login", data={"login": "unknown", "password": app.config["ADMINPWD"]}
    )
    assert response.headers["Location"] in [
        "http://localhost/auth/login",
        "/auth/login",
    ]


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


def test_logout(user1_client):
    """Logout is only done by a POST request."""
    response = user1_client.get("/auth/logout")
    assert response.status_code == 405
    assert 'action="/auth/logout"' in user1_client.get("/collectives/").text

    response = user1_client.post("/auth/logout")
    assert response.location == "/auth/login"
    assert 'action="/auth/logout"' not in user1_client.get("/collectives/").text


def test_logout_expired_page(app, user1_client):
    """A logout refused for lack of a valid CSRF token is explained to the user."""
    app.config["WTF_CSRF_ENABLED"] = True

    response = user1_client.post("/auth/logout", follow_redirects=True)
    assert response.history[0].location == "/"
    assert "veuillez vous déconnecter à nouveau" in response.text

    token = re.search(r'name="csrf_token" value="([^"]+)"', response.text).group(1)
    response = user1_client.post("/auth/logout", data={"csrf_token": token})
    assert response.location == "/auth/login"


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
    assert "Merci de sélectionner votre compte" in response.text

    response = client.post(
        "/auth/login",
        data={"login": user1.mail, "password": user.PASSWORD},
        follow_redirects=True,
    )
    assert user1.full_name() in response.text

    response = client.post("/auth/logout")

    # Connection with user101
    response = client.post(
        "/auth/login",
        data={"login": user101_same_email.mail, "password": user.PASSWORD},
        follow_redirects=True,
    )
    assert user101_same_email.full_name() in response.text
