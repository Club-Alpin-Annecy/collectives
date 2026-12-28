"""Utility for generating HMAC-based profile access tokens.

These tokens authorise a specific leader (viewer) to view a specific user's
profile and are valid for any Flask application instance configured with the
same ``SECRET_KEY`` (and will become invalid if the ``SECRET_KEY`` is rotated).
"""

import hashlib
import hmac

from flask import current_app


def profile_token(viewer_id: int, viewed_id: int) -> str:
    """Return a 16-character HMAC-SHA256 hex digest tying viewer to viewed.

    The token binds both user IDs to the application's ``SECRET_KEY`` so it
    cannot be forged or reused for a different (viewer, viewed) pair.

    :param int viewer_id: Primary key of the user *requesting* the profile.
    :param int viewed_id: Primary key of the user *whose* profile is requested.
    :returns: 16-character lowercase hex string.
    """
    key = current_app.config["SECRET_KEY"].encode()
    msg = f"{viewer_id}:{viewed_id}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()[:16]


def can_view_user_profile(viewer, viewed, token: str = "", event_id: int = 0) -> bool:
    """Check whether ``viewer`` is allowed to view ``viewed``'s profile data.

    Matches the access policy of :py:func:`collectives.routes.profile.show_user`:
    - Any user can view their own profile.
    - Viewing another user requires at least one role and a signed RGPD
      confidentiality agreement.
    - Hotline and supervisors can access any profile.
    - Event creators need either a valid HMAC ``token`` or edit rights on an
      event (``event_id``) to which ``viewed`` is registered.
    - Other roles need edit rights on ``event_id`` with ``viewed`` registered.

    :param viewer: The authenticated user requesting access.
    :param viewed: The target user whose profile data is requested.
    :param str token: Optional HMAC profile token from query parameters.
    :param int event_id: Optional event primary key linking viewer and viewed.
    :returns: True if access is permitted.
    """
    if viewed is None:
        return False
    if viewed.id == viewer.id:
        return True
    if not viewer.has_any_role() or not viewer.has_signed_ca():
        return False
    if viewer.is_hotline() or viewer.is_supervisor():
        return True

    if viewer.can_create_events() and token:
        if hmac.compare_digest(token, profile_token(viewer.id, viewed.id)):
            return True

    if not event_id:
        return False

    from collectives.models import Event, db

    event = db.session.get(Event, event_id)
    return (
        event is not None
        and event.has_edit_rights(viewer)
        and event.is_registered(viewed)
    )
