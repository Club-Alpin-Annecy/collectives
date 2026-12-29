"""Unit test on :py:mod:`collectives.utils.time` functions."""

from datetime import datetime, timedelta

import pytest

from collectives.utils.time import format_duration


@pytest.mark.parametrize(
    "duration,expected",
    [
        (timedelta(minutes=30), "30 min"),
        (timedelta(minutes=59), "59 min"),
        (timedelta(hours=1), "1 h"),
        (timedelta(hours=1, minutes=5), "1 h 05"),
        (timedelta(hours=5), "1 journée"),
        (timedelta(days=1), "2 jours"),
    ],
)
def test_format_duration(duration, expected):
    """Test :py:func:`collectives.utils.time.format_duration`"""
    start = datetime(2026, 1, 10, 8, 0)
    assert format_duration(start, start + duration) == expected
