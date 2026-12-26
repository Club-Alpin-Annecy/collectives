"""API submodule for the blueprint

Typical usage example:
::

    from . import api

    app = Flask(__name__)
    app.register_blueprint(api.blueprint)
"""

from flask import Blueprint, url_for
from flask_marshmallow import Marshmallow

marshmallow = Marshmallow()
""" Marshmallow object.

:type: :py:class:`flask_marshmallow.Marshmallow`"""

blueprint = Blueprint("api", __name__, url_prefix="/api")
""" The blueprint for the API.

:type: :py:class:`flask.Blueprint`"""


MAX_PAGE_SIZE = 500
"""Maximum number of items of one page: the largest size offered by the tables.

:type: int
"""

MAX_PAGE = 1_000_000
"""Maximum page number, far beyond any real table. A huge one would overflow the
SQL offset.

:type: int
"""


def pagination_args(args, default_size):
    """Read the ``page`` and ``size`` parameters of a paginated request.

    Missing or non-integer values, and sizes below 1, are replaced by the
    defaults.

    Args:
        args: The query parameters of the request (a werkzeug ``MultiDict``).
        default_size: Page size to use when the request gives none.

    Returns:
        ``(page, size)``, with ``1 <= page <= MAX_PAGE`` and
        ``1 <= size <= MAX_PAGE_SIZE``.
    """
    page = args.get("page", 1, type=int)
    size = args.get("size", default_size, type=int)
    if size < 1:
        size = default_size
    return min(max(page, 1), MAX_PAGE), min(size, MAX_PAGE_SIZE)


def avatar_url(user):
    """Get avatar URL for a user.

    :param user: the user from which avatar is wanted.
    :type user: :py:class:`collectives.models.user.User`

    :return: A URL to a resized picture of the avatar 30x30. If user has no avatar
        it returns the default avatar SVG.
    """
    if user.avatar is not None:
        return url_for("images.crop", filename=user.avatar, width=30, height=30)
    return url_for(
        "static", filename="img/default/users/avatar-0" + str(user.id % 6 + 1) + ".png"
    )
