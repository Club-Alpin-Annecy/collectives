"""Unit tests for email template helpers"""

import pytest

from collectives.email_templates import _warning_title
from tests.mock.config import configuration_override


@pytest.mark.parametrize(
    "num_badges,threshold,expected",
    [
        (1, 2, "premier avertissement"),
        (2, 2, "dernier avertissement"),
        (1, 10, "premier avertissement"),
        (2, 10, "avertissement 2"),
        (9, 10, "avertissement 9"),
        (10, 10, "dernier avertissement"),
    ],
)
def test_warning_title(app, configuration_override, num_badges, threshold, expected):
    """The warning title depends on the number of valid warning badges and
    on the configured threshold: only the last warning before suspension is
    announced as such."""
    configuration_override("NUM_WARNINGS_BEFORE_SUSPENSION", threshold)
    assert _warning_title(num_badges) == expected
