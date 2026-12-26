"""Unit tests for WTForms-to-island-props and flash message serialization."""

import datetime

from flask import flash, session
from markupsafe import Markup
from werkzeug.datastructures import MultiDict
from wtforms import (
    BooleanField,
    DateField,
    HiddenField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, Email

from collectives.forms.auth import (
    AccountActivationForm,
    ExtranetAccountCreationForm,
    LocalAccountCreationForm,
    LoginForm,
)
from collectives.utils.forms_props import get_flashed_messages_props, serialize_form


def _field_by_name(props: dict, name: str) -> dict:
    return next(field for field in props["fields"] if field["name"] == name)


def test_serialize_login_form_hides_password_and_keeps_action(app):
    """Login form serialization preserves action/query and strips password by default."""
    with app.test_request_context("/auth/login?next=/collectives/42"):
        form = LoginForm(
            formdata=MultiDict(
                {
                    "login": "user@example.org",
                    "password": "secret-password",
                    "remember_me": "y",
                }
            )
        )
        props = serialize_form(
            form,
            action="/auth/login?next=/collectives/42",
            field_overrides={"login": {"label": "E-mail ou numéro de licence"}},
        )

    assert props["id"] == "basic_form"
    assert props["action"] == "/auth/login?next=/collectives/42"
    assert props["method"] == "post"
    assert props["submitName"] == "submit_button"
    assert props["submitLabel"] == "Se connecter"
    assert props["genericError"] is None

    login_field = _field_by_name(props, "login")
    assert login_field["label"] == "E-mail ou numéro de licence"
    assert login_field["value"] == "user@example.org"
    assert login_field["type"] == "text"
    assert login_field["required"] is True
    assert login_field["autocomplete"] == "username"

    password_field = _field_by_name(props, "password")
    assert password_field["type"] == "password"
    assert password_field["value"] == ""
    assert password_field["autocomplete"] == "current-password"
    assert password_field["passwordReveal"] is True

    remember_field = _field_by_name(props, "remember_me")
    assert remember_field["type"] == "checkbox"
    assert remember_field["value"] is True

    names = [field["name"] for field in props["fields"]]
    assert "csrf_token" not in names
    assert "submit_button" not in names


def test_serialize_login_form_keep_password(app):
    """Explicit keep_password=True echoes the password for multi-account selection."""
    with app.test_request_context():
        form = LoginForm(
            formdata=MultiDict({"login": "shared@example.org", "password": "secret"})
        )
        props = serialize_form(form, keep_password=True)

    assert _field_by_name(props, "password")["value"] == "secret"


def test_serialize_form_csrf_token(app):
    """CSRF token is extracted from Flask-WTF form when CSRF is enabled."""
    prev_csrf = app.config.get("WTF_CSRF_ENABLED")
    app.config["WTF_CSRF_ENABLED"] = True
    try:
        with app.test_request_context():
            form = LoginForm()
            props = serialize_form(form)
            assert props["csrfToken"] == form.csrf_token.current_token
            assert props["csrfToken"] != ""
    finally:
        app.config["WTF_CSRF_ENABLED"] = prev_csrf


def test_serialize_extranet_signup_and_errors(app):
    """Extranet signup form includes field errors, generic error, and descriptions."""
    with app.test_request_context():
        form = ExtranetAccountCreationForm(
            is_recover=False,
            formdata=MultiDict(
                {
                    "mail": "not-an-email",
                    "license": "123",
                    "date_of_birth": "bad-date",
                }
            ),
        )
        assert not form.validate()
        form.generic_error = "Numéro de licence inactif."
        props = serialize_form(form, action="/auth/signup")

    assert props["genericError"] == "Numéro de licence inactif."
    assert props["submitName"] == "submit"

    mail_field = _field_by_name(props, "mail")
    assert mail_field["type"] == "email"
    assert mail_field["description"] == "Utilisée lors de votre (ré-)inscription FFCAM"
    assert mail_field["errors"]

    license_field = _field_by_name(props, "license")
    assert license_field["pattern"]
    assert license_field["placeholder"]
    assert license_field["errors"]

    dob_field = _field_by_name(props, "date_of_birth")
    assert dob_field["type"] == "date"
    assert dob_field["value"] == "bad-date"
    assert dob_field["errors"]


def test_serialize_local_signup_form_select_and_honeypot(app):
    """Local signup form serializes select choices, honeypot attrs, and HTML label."""
    with app.test_request_context():
        form = LocalAccountCreationForm()
        props = serialize_form(form, action="/auth/signup")

    gender_field = _field_by_name(props, "gender")
    assert gender_field["type"] == "select"
    assert len(gender_field["choices"]) >= 1
    assert all("value" in c and "label" in c for c in gender_field["choices"])

    honeypot_field = _field_by_name(props, "username")
    assert honeypot_field["className"] == "hp-input"
    assert honeypot_field["ariaHidden"] == "true"
    assert honeypot_field["tabIndex"] == -1
    assert honeypot_field["autocomplete"] == "off"

    legal_field = _field_by_name(props, "legal_accepted")
    assert legal_field["type"] == "checkbox"
    assert legal_field["labelIsHtml"] is True
    assert 'href="/legal"' in legal_field["label"]

    password_field = _field_by_name(props, "password")
    assert password_field["value"] == ""
    assert password_field["passwordReveal"] is True


def test_serialize_account_activation_form(app):
    """Account activation form exposes password reveal and legal checkbox."""
    with app.test_request_context():
        form = AccountActivationForm()
        props = serialize_form(form, action="/auth/process_confirmation/abc")

    assert _field_by_name(props, "password")["type"] == "password"
    assert _field_by_name(props, "confirm")["type"] == "password"
    assert _field_by_name(props, "legal_accepted")["labelIsHtml"] is True


def test_serialize_generic_wtform_types(app):
    """Hidden, date, email, boolean, select, and password fields serialize cleanly."""
    from wtforms import Form

    class SampleForm(Form):
        token = HiddenField("Token", default="xyz")
        email = StringField("Email", validators=[DataRequired(), Email()])
        birthday = DateField("Birthday", default=datetime.date(1990, 5, 17))
        active = BooleanField("Active", default=False)
        color = SelectField("Color", choices=[("r", "Red"), ("b", "Blue")], default="b")
        secret = PasswordField("Secret", default="should-not-leak")
        submit = SubmitField("Save")

    with app.test_request_context():
        props = serialize_form(SampleForm())

    assert _field_by_name(props, "token")["type"] == "hidden"
    assert _field_by_name(props, "token")["value"] == "xyz"
    assert _field_by_name(props, "email")["type"] == "email"
    assert _field_by_name(props, "birthday")["value"] == "1990-05-17"
    assert _field_by_name(props, "active")["value"] is False
    assert _field_by_name(props, "color")["value"] == "b"
    assert _field_by_name(props, "color")["choices"] == [
        {"value": "r", "label": "Red"},
        {"value": "b", "label": "Blue"},
    ]
    assert _field_by_name(props, "secret")["value"] == ""
    assert props["submitLabel"] == "Save"


def test_get_flashed_messages_props_preserves_markup_flag(app):
    """Plain strings have isHtml=False; trusted Markup keeps isHtml=True."""
    with app.test_request_context():
        flash("Simple <b>text</b>", "error")
        flash(Markup('Lien <a href="/auth/recover">ici</a>'), "warning")
        flash("Message without category")

        messages = get_flashed_messages_props()
        # Flashes are popped from the session so they do not carry over to the next request.
        assert "_flashes" not in session

    assert messages == [
        {"category": "error", "text": "Simple <b>text</b>", "isHtml": False},
        {
            "category": "warning",
            "text": 'Lien <a href="/auth/recover">ici</a>',
            "isHtml": True,
        },
        {"category": "info", "text": "Message without category", "isHtml": False},
    ]
