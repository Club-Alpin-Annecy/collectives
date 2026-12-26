"""Module for time management and display."""

from datetime import date, datetime, time
from functools import wraps
from time import time as current_timestamp
from typing import Callable

from dateutil import parser, tz

from collectives.models.configuration import Configuration

fr_week_days = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
""" Day of week in French.

Server may not have fr_FR locale installed, for convenience, we
simply define days of weeks names here"""
fr_months = [
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
]
""" Months in French.

Server may not have fr_FR locale installed, for convenience, we
simply define months names here"""
fr_short_months = [
    "jan.",
    "fév.",
    "mars",
    "avr.",
    "mai",
    "juin",
    "juil.",
    "août",
    "sep.",
    "oct.",
    "nov.",
    "déc.",
]
""" Months abbreviations in French.

Server may not have fr_FR locale installed, for convenience, we
simply define months abbreviations here"""


def current_time() -> datetime:
    """Return current time in the defined time zone.

    See :py:data:`config.TZ_NAME`

    Datetimes are stored in naive format, assumed to
    always be in the correct timezone.
    For Python to be able to compare, dates must be stripped from the
    tz information from our local time

    :return: Current time
    :rtype: :py:class:`datetime.datetime`
    """
    tz_name = Configuration.TZ_NAME
    tz_info = tz.gettz(tz_name)
    now = datetime.now(tz_info)

    return now.replace(tzinfo=None)


def add_months(months: int, from_date: date | None = None) -> date:
    """
    Add months to a date.

    :param from_date: date from which to add months (default: today)
    :param months: number of months to add (may be negative)
    :return: new date with months added
    """
    if from_date is None:
        from_date = current_time().date()

    month = from_date.month - 1 + months
    year = from_date.year + month // 12
    month = month % 12 + 1
    day = min(
        from_date.day,
        [
            31,
            29 if year % 4 == 0 and not year % 100 == 0 else 28,
            31,
            30,
            31,
            30,
            31,
            31,
            30,
            31,
            30,
            31,
        ][month - 1],
    )
    return date(year, month, day)


def parse_api_date(date_str: str, day_only: bool = True) -> datetime:
    """
    Parse a date from client API calls

    Expected format is YYYY-MM-DD + optional time/tz
    Returns a naive datetime object in the server timezone

    :param day_only: If true, sets time portion of datetime to midnight

    Returns ``None`` if `date_str` is invalid
    """
    try:
        date = parser.parse(date_str)
        if date.tzinfo is not None:
            tz_name = Configuration.TZ_NAME
            tz_info = tz.gettz(tz_name)
            date = date.astimezone(tz=tz_info).replace(tzinfo=None)

        if day_only:
            date = datetime.combine(date.date(), datetime.min.time())

        return date
    except parser.ParserError:
        return None


def format_date_short(value):
    """Format a date. (eg "Sam 16 février").

    :param value: Date to format
    :type value: :py:class:`datetime.datetime` or :py:class:`datetime.date`
    :return: Formatted date
    :rtype: string"""
    if value is None:
        return "N/A"
    return f"{fr_week_days[value.weekday()][0:3]}. {value.day} {fr_short_months[value.month - 1]}"


def format_date(value, short=False):
    """Format a date. (eg "Samedi 16 février 2020").

    :param value: Date to format
    :type value: :py:class:`datetime.datetime` or :py:class:`datetime.date`
    :param short: If True, display a short version of the date as :py:meth:`format_date_short()`
    :type short: bool
    :return: Formatted date
    :rtype: string"""
    if short:
        return format_date_short(value)
    if value is None:
        return "N/A"
    return f"{fr_week_days[value.weekday()]} {value.day} {fr_months[value.month - 1]} {value.year}"


def format_time(value):
    """Format a time. (eg "8h12").

    :param value: Date to format
    :type value: :py:class:`datetime.datetime`
    :return: Formatted date
    :rtype: string"""
    if value is None:
        return "N/A"
    if value.minute == 0:
        return f"{value.hour}h"
    return f"{value.hour}h{value.minute:02d}"


def format_datetime(value):
    """Format a date + time. (eg "Samedi 16 février 2020 à 8h00").

    :param value: Date to format
    :type value: :py:class:`datetime.datetime`
    :return: Formatted date or 'N/A' if value is None
    :rtype: string"""
    if value is None:
        return "N/A"
    return f"{format_date(value)} à {format_time(value)}"


def format_datetime_range(start, end):
    """Format a range of dates. (eg "Samedi 12 février 2018 à 08:00 au Dimanche
    13 février 2018 à 15:00").

    - If ``start`` and ``end`` are the same day, day is not repeated.
    - If ``start`` and ``end`` are the same, it is not treated as a range.
    - If ``start`` and ``end`` are at 0h00, time is not formatted.

    :param start: Range start date.
    :type start: :py:class:`datetime.datetime`
    :param end: Range end date.
    :type end: :py:class:`datetime.datetime`
    :return: Formatted date range.
    :rtype: string"""
    if start == end:
        if start.time() == time(0):
            return f"{format_date(start)}"
        return f"{format_date(start)} | {format_time(start)}"
    if start.date() == end.date():
        return f"{format_date(start)} | {format_time(start)}-{format_time(end)}"
    if start.time() == time(0) and end.time() == time(0):
        return f"{format_date(start)} au {format_date(end)}"
    return (
        f"{format_date(start)} à {format_time(start)} au {format_date(end)} à "
        f"{format_time(end)}"
    )


def format_date_range(start, end, short=True):
    """Format a range of dates without their time. (eg "Samedi 12 février 2018 au
    Dimanche 13 février 2018").

    :param start: Range start date.
    :type start: :py:class:`datetime.datetime` or :py:class:`datetime.date`
    :param end: Range end date.
    :type end: :py:class:`datetime.datetime` or :py:class:`datetime.date`
    :param short: If True, display short version of the dates as :py:meth:`format_date_short()`
    :type short: bool
    :return: Formatted date range.
    :rtype: string"""
    if end.year == start.year and end.month == start.month and end.day == start.day:
        return f"{format_date(start, short)}"
    return f"du {format_date(start, short)} au {format_date(end, short)}"


def format_duration(start: datetime, end: datetime) -> str:
    """Format an event duration in French for display (e.g. "30 min", "3 h", "1 journée", "2 jours").

    :param start: Start datetime.
    :param end: End datetime.
    :return: Human-readable French duration.
    """
    if start >= end:
        return "1 journée"
    if start.date() == end.date():
        minutes = int((end - start).total_seconds() // 60)
        if minutes >= 300:
            return "1 journée"
        if minutes < 60:
            return f"{minutes} min"
        hours, rem = divmod(minutes, 60)
        if rem == 0:
            return f"{hours} h"
        return f"{hours} h {rem:02d}"
    days = (end.date() - start.date()).days + 1
    return f"{days} jours"


def server_local_time():
    """Alias of :py:func:`current_time`"""
    return current_time()


def get_ffcam_year(year: date) -> int:
    """:return: the FFCAM year (four digits) for a given date.

    EG: 5th of May 2023 -> 2022
    15th of September 2023 -> 2023"""
    ffcam_year = year.year
    if year.month < 9:
        ffcam_year -= 1
    return ffcam_year


def ttl_cache(ttl: int = 10):
    """Decorator to cache function results for a given time-to-live (TTL) in seconds.

    :param ttl: Time-to-live in seconds
    :return: Decorated function with caching
    """

    def decorator(func: Callable):
        """TTL cache decorator"""

        cache = {}

        @wraps(func)
        def wrapper(*args, **kwargs):
            """Wrapper that checks existence of recent enough result in cache"""

            key = (args, frozenset(kwargs.items()))
            now = current_timestamp()

            if key in cache:
                result, timestamp = cache[key]
                if now - timestamp < ttl:
                    return result

            result = func(*args, **kwargs)
            cache[key] = (result, now)
            return result

        wrapper.expire_all = cache.clear

        return wrapper

    return decorator
