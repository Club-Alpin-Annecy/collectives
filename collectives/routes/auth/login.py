"""Auth modules to log in an user."""

import datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from markupsafe import Markup

from collectives.forms.auth import LoginForm
from collectives.models import Configuration, User, UserType, db
from collectives.routes.auth.globals import blueprint
from collectives.routes.auth.utils import (
    EmailChangedError,
    InvalidLicenseError,
    TransientInvalidLicenseError,
    build_auth_layout_config,
    get_bad_phone_message,
    get_changed_email_message,
    sync_user,
)
from collectives.utils import extranet, loxya_sync
from collectives.utils.forms_props import get_flashed_messages_props, serialize_form
from collectives.utils.time import current_time
from collectives.utils.url import is_local_url


def _render_login_page(
    form: LoginForm,
    accounts: list[dict[str, str]] | None = None,
    keep_password: bool = False,
):
    """Render the login React island with serialized form and flash props.

    Args:
        form: Login form, bound or not.
        accounts: Accounts to choose from when several match the credentials,
            each with its ``license`` and ``fullName``.
        keep_password: Whether to send the typed password back, so the account
            choice can be submitted without typing it again.

    Returns:
        The rendered login page.
    """
    next_page = request.args.get("next")
    action = (
        url_for("auth.login", next=next_page) if next_page else url_for("auth.login")
    )
    login_props = {
        "form": serialize_form(
            form,
            action=action,
            keep_password=keep_password,
            field_overrides={
                "login": {
                    "label": "E-mail ou numéro de licence",
                    "placeholder": "name@mail.com",
                    "autocomplete": "username",
                },
            },
        ),
        "messages": get_flashed_messages_props(),
        "accounts": accounts or [],
        "layout": build_auth_layout_config(),
        "urls": {
            "recover": url_for("auth.recover"),
            "signup": url_for("auth.signup"),
        },
    }
    return render_template("auth/login.html", login_props=login_props)


@blueprint.route("/login", methods=["GET", "POST"])
def login():
    """Route for user login page.

    If authentification has failed, there is a timeout : :py:data:`config.AUTH_FAILURE_WAIT`
    If confidentiality agreement or legal text has not been signed, a reminder is
    shown to user if login is succesful.
    """
    form = LoginForm()

    # If no login is provided, display regular login interface
    if not form.validate_on_submit():
        return _render_login_page(form)

    # Check if user exists
    if "@" in form.login.data or form.login.data == "admin":
        users = User.query.filter_by(mail=form.login.data).all()
    else:
        users = User.query.filter_by(license=form.login.data).all()

    # If multiple users with same email, filter by password
    if len(users) > 1:
        users = [u for u in users if u.password == form.password.data]

    # If even after password filtering there are multiple users, ask user to select
    if len(users) > 1:
        accounts = [{"license": u.license, "fullName": u.full_name()} for u in users]
        return _render_login_page(form, accounts=accounts, keep_password=True)

    if len(users) == 0:
        flash("Nom d'utilisateur ou mot de passe invalide.", "error")
        return redirect(url_for("auth.login"))

    user = users[0]

    maxdelta = datetime.timedelta(seconds=Configuration.AUTH_FAILURE_WAIT)
    if current_time() - user.last_failed_login < maxdelta:
        flash("Merci d'attendre quelques secondes avant de retenter un login", "error")
        return redirect(url_for("auth.login"))

    if not user.password == form.password.data:
        user.last_failed_login = current_time()
        db.session.add(user)
        db.session.commit()
        flash("Nom d'utilisateur ou mot de passe invalide.", "error")
        return redirect(url_for("auth.login"))

    try:
        sync_user(user, force=False)
    except (InvalidLicenseError, TransientInvalidLicenseError):
        # do nothing, will be handled by checking user.is_active below
        pass
    except EmailChangedError as err:
        flash(Markup(get_changed_email_message(err.new_email)), "warning")
    except extranet.ExtranetError:
        flash(
            """Synchronization avec l'extranet FFCAM impossible,
              vos informations utilisateur pourront ne pas être à jour""",
            "warning",
        )

    # Mirror the state onto Loxya as soon as the licence is renewed, rather than
    # waiting for the nightly run. Best effort: never blocks the login.
    loxya_sync.sync_user_safely(user)

    if user.type == UserType.UnverifiedLocal:
        flash(
            Markup(
                f"""Compte non validé par mail. Si vous n'avez pas reçu le mail de validation,
                     vous pouvez en redemander un en utilisant le
                     <a href='{url_for("auth.recover")}'>formulaire de récupération de compte</a>"""
            ),
            "error",
        )
        return redirect(url_for("auth.login"))

    if not user.is_active:
        flash(
            Markup(
                f"""Compte ou numéro de licence inactif, merci de renouveler votre adhésion.
            Si vous avez changé de numéro de licence, utilisez le
            <a href='{url_for("auth.recover")}'>formulaire de récupération de compte</a>."""
            ),
            "error",
        )
        return redirect(url_for("auth.login"))

    login_user(user, remember=form.remember_me.data)

    if not current_user.has_valid_phone_number():
        flash(Markup(get_bad_phone_message(user)), "warning")
    if not current_user.has_valid_phone_number(emergency=True):
        flash(Markup(get_bad_phone_message(user, emergency=True)), "warning")

    # We ask users with roles to sign the confidentiality agreement.
    # Signature is compulsory to view user profiles.
    if not user.has_signed_ca() and user.has_any_role():
        url = url_for("profile.confidentiality_agreement")
        flash(
            Markup(
                f"""Avec vos fonctions, vous pouvez accèder à
                des informations personnelles d'adhérent.
                Merci donc de signer la
                <a href=\"{url}\">charte RGPD [ICI].</a>"""
            ),
            "warning",
        )

    if not user.has_signed_legal_text():
        flash(Markup("""Merci d'accepter les mentions légales du site."""), "warning")
        return redirect(url_for("root.legal"))

    # Redirection to the page required by user before login
    next_page = request.args.get("next")
    if not is_local_url(next_page):
        next_page = "/"
    return redirect(next_page)


@blueprint.route("/logout")
@login_required
def logout():
    """Route for logout user page."""
    logout_user()
    return redirect(url_for("auth.login"))
