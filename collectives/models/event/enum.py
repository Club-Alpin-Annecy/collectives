"""Module for enum related to events"""

import enum
from typing import Dict

from collectives.models.utils import ChoiceEnum


class RegistrationCardState(enum.Enum):
    """Display state of the event page registration card for a user."""

    # pylint: disable=invalid-name
    # Not registered
    NoOnlineRegistration = "no_online_registration"
    NotYetOpen = "not_yet_open"
    Open = "open"
    OnlineQuotaReached = "online_quota_reached"
    WaitingListOnly = "waiting_list_only"
    FullWaitingListOpen = "full_waiting_list_open"
    Full = "full"
    Closed = "closed"

    # Blocked
    NotAuthenticated = "not_authenticated"
    MissingPhone = "missing_phone"
    ConditionsNotMet = "conditions_not_met"
    Suspended = "suspended"
    NoApplicablePrice = "no_applicable_price"
    IsLeader = "is_leader"

    # Registered
    Registered = "registered"
    PaymentToChoose = "payment_to_choose"
    PaymentPending = "payment_pending"
    Waiting = "waiting"
    LicenseRenewal = "license_renewal"
    CoLeader = "co_leader"
    Rejected = "rejected"
    Unregistered = "unregistered"

    # Event
    Cancelled = "cancelled"
    Past = "past"
    # pylint: enable=invalid-name


class EventStatus(ChoiceEnum):
    """Enum listing status of an event"""

    # pylint: disable=invalid-name
    Confirmed = 0
    """Confirmed event"""
    Pending = 1
    """Pending event

    A pending event is not visible from most users"""
    Cancelled = 2
    """Cancelled event"""
    # pylint: enable=invalid-name

    @classmethod
    def display_names(cls):
        """Display name of the current status

        :return: status of the event
        :rtype: string
        """
        return {
            cls.Confirmed: "Confirmée",
            cls.Pending: "En attente",
            cls.Cancelled: "Annulée",
        }


class EventVisibility(ChoiceEnum):
    """Enum listing visibility types of an event"""

    # pylint: disable=invalid-name
    Licensed = 0
    """Normal event -- visible by all users with active licence"""
    Activity = 1
    """Private event -- visible by people with role for activity"""
    External = 2
    """Fully public event -- visible by everybody, including logged-out users"""
    # pylint: enable=invalid-name

    @classmethod
    def display_names(cls) -> Dict["EventVisibility", str]:
        """Display names of visibility types

        :return: status of the event
        """
        return {
            cls.Licensed: "Tous licenciés",
            cls.Activity: "Interne à l'activité",
            cls.External: "Grand public",
        }
