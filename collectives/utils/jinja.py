"""Helpers functions that are make available to Jinja.

This module should not contains other functions than :py:func:`helpers_processors`
"""

import html
import inspect

from collectives import models
from collectives.models.payment import payments_enabled
from collectives.routes.auth import get_bad_phone_message
from collectives.utils import numbers
from collectives.utils import time as custom_time
from collectives.utils.misc import is_mobile_user
from collectives.utils.render_markdown import markdown_to_html
from collectives.utils.static import static_importmap
from collectives.utils.vite import react_island, vite_assets


def helpers_processor():
    """Function used by Jinja to access utils fonctions.

    :return: Dictionnary of :py:mod:`collectives.utils.time` functions.
    :rtype: dict(Function)
    """
    helper_functions = dict(inspect.getmembers(custom_time, inspect.isfunction))
    helper_functions.update(dict(inspect.getmembers(numbers, inspect.isfunction)))
    helper_functions["isMobileUser"] = is_mobile_user
    helper_functions["version_link"] = version_link
    helper_functions["models"] = models
    helper_functions["get_bad_phone_message"] = get_bad_phone_message
    helper_functions["Configuration"] = models.Configuration
    helper_functions["payments_enabled"] = payments_enabled
    helper_functions["markdown_to_html"] = markdown_to_html
    helper_functions["map_method"] = map_method
    helper_functions["react_island"] = react_island
    helper_functions["vite_assets"] = vite_assets
    helper_functions["str"] = str
    helper_functions["static_importmap"] = static_importmap

    return helper_functions


def version_link(version):
    """Convert a git version to an http link.

    Meanwhile, it also sanitize the version since it will be included as html in the
    page.

    :param string version: The version as a ``git describe`` format.
    :return: HTML string a the version wih its links.
    :rtype: string
    """
    parts = html.escape(version, quote=True).split("-")

    if len(parts) >= 3:
        parts[2] = (
            f'<a href="https://github.com/Club-Alpin-Annecy/collectives/commit/{parts[2][1:]}">'
            f"{parts[2]}</a>"
        )
    parts[0] = (
        f'<a href="https://github.com/Club-Alpin-Annecy/collectives/releases/tag/{parts[0]}">'
        f"{parts[0]}</a>"
    )

    return "-".join(parts)


def map_method(function, iterable) -> list:
    """Map an iterable to one of its method

    :param string function: The function name
    :param string function: The interable

    :return: the result of the iterable method
    """

    return [getattr(i, function)() for i in iterable]
