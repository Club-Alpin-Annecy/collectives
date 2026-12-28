"""API for autocomplete users name.

Especially used for user registration by leader in events.

"""

import json

from flask import request
from flask_login import current_user
from sqlalchemy import and_, func
from sqlalchemy.orm import Query

from collectives.api.common import blueprint
from collectives.api.schemas import UserIdentitySchema
from collectives.models import EventType, Role, RoleIds, User, db
from collectives.utils.access import confidentiality_agreement, user_is, valid_user
from collectives.utils.profile_token import profile_token


class AutocompleteUserSchema(UserIdentitySchema):
    """Schema under which autocomplete suggestions are returned"""

    class Meta(UserIdentitySchema.Meta):
        """Fields to expose"""

        fields = (
            "id",
            "full_name",
            "license",
            "is_active",
        )


class PublicAutocompleteUserSchema(UserIdentitySchema):
    """Schema for autocomplete results exposed to unauthenticated users.

    Does not include the license number, which is the login identifier and
    one of the account recovery factors.
    """

    class Meta(UserIdentitySchema.Meta):
        """Fields to expose"""

        fields = (
            "id",
            "full_name",
        )


MAX_AUTOCOMPLETE_LIMIT = 20
"""Maximum number of items returned by user/leader autocomplete endpoints.

:type: int
"""


def _escape_like(pattern: str) -> str:
    """Escape SQL LIKE wildcard characters so user input is matched literally.

    :param str pattern: Raw user search string.
    :returns: Escaped pattern safe for ``.like(..., escape="\\\\")``.
    """
    return pattern.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _parse_limit(default: int = 8) -> int:
    """Parse and clamp the ``l`` query parameter to ``[1, MAX_AUTOCOMPLETE_LIMIT]``.

    :param int default: Default limit when ``l`` is missing or invalid.
    :returns: Clamped positive integer limit.
    """
    limit = request.args.get("l", default=default, type=int)
    return min(max(limit, 1), MAX_AUTOCOMPLETE_LIMIT)


def _make_autocomplete_query(pattern: str) -> Query:
    """Builds the autocomplete query for the provided pattern"""

    escaped = _escape_like(pattern.lower())
    query = db.session.query(User)
    query = query.filter(func.lower(User.full_name()).like(f"%{escaped}%", escape="\\"))
    query = query.order_by(User.is_active.desc(), User.full_name(), User.id)

    return query


@blueprint.route("/users/autocomplete/")
@valid_user(True)
@confidentiality_agreement(True)
@user_is("can_create_events", True)
def autocomplete_users():
    """API endpoint to list users for autocomplete.

    At least 2 characters are required to make a name search.

    :param string q: Search string.
    :param int l: Maximum number of returned items.
    :return: A tuple:

        - JSON containing information describe in AutocompleteUserSchema
        - HTTP return code : 200
        - additional header (content as JSON)
    :rtype: (string, int, dict)
    """
    pattern = request.args.get("q")
    if pattern is None or (len(pattern) < 2):
        found_users = []
    else:
        limit = _parse_limit()
        found_users = _make_autocomplete_query(pattern).limit(limit)

    results = AutocompleteUserSchema(many=True).dump(found_users)
    for result in results:
        result["token"] = profile_token(current_user.id, result["id"])

    content = json.dumps(results)
    return content, 200, {"content-type": "application/json"}


@blueprint.route("/leaders/autocomplete/")
def autocomplete_leaders():
    """API endpoint to list leaders for autocomplete.

    At least 2 characters are required to make a name search.

    :param string q: Search string.
    :param int l: Maximum number of returned items.
    :return: A tuple:

        - JSON containing information describe in AutocompleteUserSchema
        - HTTP return code : 200
        - additional header (content as JSON)
    :rtype: (string, int, dict)
    """

    pattern = request.args.get("q", "").lower()
    if len(pattern) < 2:
        found_users = []
    else:
        limit = _parse_limit()

        query = _make_autocomplete_query(pattern)
        query = query.filter(User.led_events)
        found_users = query.limit(limit)

    content = json.dumps(PublicAutocompleteUserSchema(many=True).dump(found_users))
    return content, 200, {"content-type": "application/json"}


@blueprint.route("/available_leaders/autocomplete/")
@valid_user(True)
@user_is("can_create_events", True)
def autocomplete_available_leaders():
    """API endpoint to list available leaders for autocomplete. In contrast with the
    previous function this also includes leaders that have never led any event.

    At least 2 characters are required to make a name search.

    :param string q: Search string.
    :param int l: Maximum number of returned items.
    :param list[int] aid: List of activity ids to include. Empty means include leaders
                          of any activity
    :param list[int] eid: List of leader ids to exclude
    :param int etype: Id of event type
    :return: A tuple:

        - JSON containing information describe in AutocompleteUserSchema
        - HTTP return code : 200
        - additional header (content as JSON)
    :rtype: (string, int, dict)
    """

    pattern = request.args.get("q")
    if pattern is None or (len(pattern) < 2):
        found_users = []
    else:
        limit = _parse_limit()

        query = _make_autocomplete_query(pattern)
        event_type = db.session.get(
            EventType, request.args.get("etype", type=int, default=0)
        )
        activity_ids = request.args.getlist("aid", type=int)
        existing_ids = request.args.getlist("eid", type=int)

        if event_type and event_type.requires_activity:
            ok_roles = RoleIds.all_activity_leader_roles()
        else:
            ok_roles = RoleIds.all_event_creator_roles()
        role_condition = Role.role_id.in_(ok_roles)
        if len(activity_ids) > 0:
            role_condition = and_(role_condition, Role.activity_id.in_(activity_ids))
        query = query.filter(User.roles.any(role_condition))
        query = query.filter(~User.id.in_(existing_ids))

        found_users = query.limit(limit)

    content = json.dumps(AutocompleteUserSchema(many=True).dump(found_users))
    return content, 200, {"content-type": "application/json"}
