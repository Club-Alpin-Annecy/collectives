"""Auth module that contains all global values."""

from flask import Blueprint, flash, redirect, request, url_for
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFError
from sqlalchemy.orm import joinedload

from collectives.models import User, db
from collectives.routes.auth.utils import UnauthenticatedUserMixin

blueprint = Blueprint("auth", __name__, url_prefix="/auth")
""" Authentification blueprint

This blueprint contains all routes for authentification actions.
"""


login_manager = LoginManager()
login_manager.anonymous_user = UnauthenticatedUserMixin
login_manager.login_view = "auth.login"
login_manager.login_message = "Merci de vous connecter pour accéder à cette page"


@blueprint.errorhandler(CSRFError)
def logout_csrf_error(error):
    """Invite the user to log out again when the logout form has expired.

    The CSRF token of a page left open expires. Other routes of the blueprint
    keep the default error page.

    :param error: The CSRF validation error.
    :type error: :py:class:`flask_wtf.csrf.CSRFError`
    :return: A redirection to the home page, or the error itself.
    """
    if request.endpoint != "auth.logout":
        return error

    if current_user.is_authenticated:
        flash(
            "La page avait expiré, veuillez vous déconnecter à nouveau.",
            "error",
        )
    return redirect(url_for("root.index"))


# Flask-login user loader
@login_manager.user_loader
def load_user(user_id):
    """Flask-login user loader.

    See also: `flask_login.LoginManager.user_loader
    <https://flask-login.readthedocs.io/en/latest/#flask_login.LoginManager.user_loader>`_

    :param string user_id: primary of the user in sql
    :return: current user or None
    :rtype: :py:class:`collectives.models.user.User`
    """
    user = (
        db.session.query(User)
        .options(joinedload(User.roles))
        .filter_by(id=int(user_id))
        .first()
    )
    if user is None or not user.is_active:
        # License has expired, log-out user
        return None
    return user
