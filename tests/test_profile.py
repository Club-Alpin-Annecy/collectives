"""Module to test user profile pages."""

from datetime import date, timedelta

from flask import url_for

from collectives.models import BadgeCustomLevel, BadgeIds, Event, User, db
from collectives.utils.profile_token import profile_token
from tests import utils
from tests.fixtures import client
from tests.fixtures.misc import (
    custom_skill_with_activity_type,
    custom_skill_with_expiry,
)
from tests.fixtures.user import add_badge_to_user

# pylint: disable=unused-argument


def test_show_user_profile(user1_client):
    """Test user access to its profile."""

    user = user1_client.user
    response = user1_client.get(f"profile/user/{user.id}")
    assert response.status_code == 200
    assert user.full_name() in response.text
    assert user.license in response.text
    assert user.mail in response.text
    assert "Bénévolat régulier" not in response.text


def test_show_user_profile_to_leader_with_event(leader_client, event1_with_reg, user1):
    """Test leader access to a user profile."""

    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200
    assert user1.full_name() in response.text
    assert user1.license in response.text
    assert user1.mail in response.text


def test_do_not_show_user_profile_to_leader_without_token(leader_client, user2):
    """Test that a leader cannot access a user profile without a token or event link."""

    response = leader_client.get(f"/profile/user/{user2.id}")
    assert response.status_code == 302


def test_show_user_profile_to_leader_with_token(leader_client, user2):
    """Test that a leader can access a user profile with a valid HMAC token."""

    token = profile_token(leader_client.user.id, user2.id)
    response = leader_client.get(
        url_for("profile.show_user", user_id=user2.id, token=token)
    )
    assert response.status_code == 200
    assert user2.full_name() in response.text


def test_do_not_show_user_profile_to_other(user1_client, user2):
    """Test user access to another user profile."""

    response = user1_client.get(f"/profile/user/{user2.id}")
    assert response.status_code == 302


def test_generate_valid_benevole_cert(client_with_valid_benevole_badge, president_user):
    """Test the volunteer cert generation.

    Does not check the content, just the absence of error."""

    user = client_with_valid_benevole_badge.user
    response = client_with_valid_benevole_badge.get(f"profile/user/{user.id}")
    assert response.status_code == 200
    assert "Bénévolat régulier" in response.text

    response = client_with_valid_benevole_badge.get("/profile/user/volunteer/cert")
    assert response.status_code == 200
    assert response.content_length > 200000
    assert response.content_type == "application/pdf"


def test_generate_expired_benevole_cert(
    client_with_expired_benevole_badge, president_user
):
    """Test the volunteer cert generation.

    Does not check the content, just the absence of error."""
    response = client_with_expired_benevole_badge.get("/profile/user/volunteer/cert")
    assert response.status_code == 302


def test_change_password(user1_client, user1):
    """Test password change using profile update."""
    response = user1_client.get("/profile/user/edit")
    data = utils.load_data_from_form(response.text, "basic_form")

    # Password modification to tEst1234+
    data["password"] = "tEst1234+"
    data["confirm"] = "tEst1234+"
    response = user1_client.post("/profile/user/edit", data=data)
    assert response.status_code == 302
    assert not client.login(user1_client, user1)
    assert client.login(user1_client, user1, "tEst1234+")


def test_change_password_no_modification(user1_client, user1):
    """Test if password do not change if no new password is sent."""
    response = user1_client.get("/profile/user/edit")
    data = utils.load_data_from_form(response.text, "basic_form")

    # No password modification
    response = user1_client.post("/profile/user/edit", data=data)
    assert response.status_code == 302
    assert response.location == "/profile/user/edit"
    assert client.login(user1_client, user1)


def test_change_password_wrong_confirm(user1_client, user1):
    """Test if password do not change if confirm password is wrong"""
    response = user1_client.get("/profile/user/edit")
    data = utils.load_data_from_form(response.text, "basic_form")

    # Password modification to tEst1234+ with wrong confirm
    data["password"] = "tEst1234+"
    data["confirm"] = "++++"
    response = user1_client.post("/profile/user/edit", data=data)
    assert response.status_code == 200
    assert not client.login(user1_client, user1, "tEst1234+")
    assert client.login(user1_client, user1)


def test_change_password_unacceptable(user1_client, user1):
    """Test password change using profile update."""
    response = user1_client.get("/profile/user/edit")
    data = utils.load_data_from_form(response.text, "basic_form")

    # Password modification to non acceptable password
    data["password"] = "test123"
    data["confirm"] = "test123"
    response = user1_client.post("/profile/user/edit", data=data)
    assert response.status_code == 200
    assert not client.login(user1_client, user1, "test123")
    assert client.login(user1_client, user1)


def test_delete_user(user1_client, user2):
    """Test self-deleting user profile."""

    # Other user, forbidden
    response = user1_client.get(f"/profile/{user2.id}/delete")
    assert response.status_code == 302
    assert response.location == f"/profile/user/{user2.id}"

    # Delete self
    response = user1_client.get("/profile/delete")
    assert response.status_code == 200
    data = utils.load_data_from_form(response.text, "basic_form")

    # Incorrect confirmation
    data["license"] = "incorrect"
    response = user1_client.post("/profile/delete", data=data)
    assert response.status_code == 200

    # Correct confirmation
    data = utils.load_data_from_form(response.text, "basic_form")
    data["license"] = user1_client.user.license

    response = user1_client.post("/profile/delete", data=data)
    assert response.status_code == 302
    assert response.location == "/auth/login"

    # check user has been anonymised
    assert not user1_client.user.enabled
    assert user1_client.user.first_name == "Compte"
    assert user1_client.user.license == str(user1_client.user.id)
    assert "localhost" in user1_client.user.mail


def test_show_user_profile_badges(leader_client, event1_with_reg: Event, user1: User):
    """Test user access to its profile."""

    badge = add_badge_to_user(
        user1,
        BadgeIds.Practitioner,
        level=3,
    )
    db.session.commit()

    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200

    assert badge.level_name() in response.text
    # The default level names already contain their emoji: no extra tag
    assert "competency-tag" not in response.text


def test_update_user_practitioner_badge(
    leader_client, event1_with_reg: Event, user1: User
):
    """Test setting practice level badge for user."""

    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200

    # post badge update
    data = utils.load_data_from_form(response.text, "practitioner_badge_form")

    data["level"] = 4
    data["activity_id"] = event1_with_reg.activity_types[0].id

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Practitioner,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data=data,
    )
    assert response.status_code == 302
    assert response.location in url_for(
        "profile.show_user", user_id=user1.id, event_id=event1_with_reg.id
    )

    activity_id = event1_with_reg.activity_types[0].id
    badge = user1.get_most_relevant_competency_badge(
        badge_id=BadgeIds.Practitioner, activity_id=activity_id
    )
    assert badge is not None
    assert badge.level == 4

    # check badge is showing up
    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200
    assert "Niveau de pratique" in response.text
    assert badge.level_name() in response.text
    assert badge.activity_id == activity_id

    # a renamed level whose name lacks its emoji shows the short tag
    db.session.add(
        BadgeCustomLevel(
            name="Découverte",
            badge_id=BadgeIds.Practitioner,
            activity_id=activity_id,
            level=4,
            abbrev="⚫",
        )
    )
    db.session.commit()
    BadgeIds.levels.expire_all()
    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert 'competency-tag">⚫</span>' in response.text
    assert "Découverte" in response.text
    db.session.query(BadgeCustomLevel).delete()
    db.session.commit()
    BadgeIds.levels.expire_all()

    # post badge deletion

    data = utils.load_data_from_form(response.text, "practitioner_badge_form")
    data["level"] = 0
    data["activity_id"] = activity_id

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Practitioner,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data=data,
    )
    assert response.status_code == 302
    assert response.location in url_for(
        "profile.show_user", user_id=user1.id, event_id=event1_with_reg.id
    )

    badge = user1.get_most_relevant_competency_badge(
        badge_id=BadgeIds.Practitioner, activity_id=activity_id
    )
    assert badge is None


def test_set_user_skill_badge(
    leader_client,
    event1_with_reg: Event,
    user1: User,
    custom_skill_with_activity_type: BadgeCustomLevel,
    custom_skill_with_expiry: BadgeCustomLevel,
):
    """Test setting skill badge for user."""

    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200

    # post badge update
    data = utils.load_data_from_form(response.text, "skill_badge_form")

    data["level"] = custom_skill_with_expiry.level

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Skill,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data=data,
    )
    assert response.status_code == 302
    assert response.location in url_for(
        "profile.show_user", user_id=user1.id, event_id=event1_with_reg.id
    )

    activity_id = event1_with_reg.activity_types[0].id
    badge = user1.get_most_relevant_competency_badge(
        badge_id=BadgeIds.Skill,
        level=custom_skill_with_expiry.level,
    )
    assert badge is not None
    assert badge.level == custom_skill_with_expiry.level
    assert badge.expiration_date is not None
    assert badge.activity_id is None
    assert badge.grantor_id == leader_client.user.id

    # check badge is showing up
    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200
    assert "Spécialisation" in response.text
    assert badge.level_name() in response.text
    # Same short tag as on the event registration icons
    assert f'competency-tag">{badge.level_tag()}</span>' in response.text
    # The level choices show the same tag
    level_desc = BadgeIds.Skill.level(custom_skill_with_expiry.level)
    assert f"{level_desc.tagged_name()} (" in response.text

    # badge with activity

    data = utils.load_data_from_form(response.text, "skill_badge_form")
    data["level"] = custom_skill_with_activity_type.level

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Skill,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data=data,
    )
    assert response.status_code == 302
    assert response.location in url_for(
        "profile.show_user", user_id=user1.id, event_id=event1_with_reg.id
    )

    activity_id = custom_skill_with_activity_type.activity_type.id
    badge = user1.get_most_relevant_competency_badge(
        badge_id=BadgeIds.Skill,
        activity_id=activity_id,
    )
    assert badge is not None
    assert badge.level == custom_skill_with_activity_type.level
    assert badge.expiration_date is None
    assert badge.activity_id is activity_id
    assert badge.grantor_id == leader_client.user.id

    # check badge is showing up
    response = leader_client.get(
        url_for("profile.show_user", user_id=user1.id, event_id=event1_with_reg.id)
    )
    assert response.status_code == 200
    assert "Spécialisation" in response.text
    assert badge.level_name() in response.text
    assert len(user1.get_competency_badges()) == 2

    badge.expiration_date = date.today()
    db.session.commit()
    # Re-add the same badge, should renew the expiration date

    data = utils.load_data_from_form(response.text, "skill_badge_form")
    data["level"] = custom_skill_with_activity_type.level

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Skill,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data=data,
    )
    assert response.status_code == 302
    assert response.location in url_for(
        "profile.show_user", user_id=user1.id, event_id=event1_with_reg.id
    )

    assert len(user1.get_competency_badges()) == 2
    assert badge.expiration_date is None


def test_hotline_cannot_delete_privileged_user(hotline_client, president_user):
    """Hotline cannot delete the account of a user with a privileged role."""
    response = hotline_client.get(f"/profile/{president_user.id}/delete")
    assert response.status_code == 302
    assert response.location == f"/profile/user/{president_user.id}"
    assert president_user.enabled


def test_hotline_can_open_regular_user_deletion(hotline_client, user1):
    """Hotline can still delete the account of a regular user."""
    response = hotline_client.get(f"/profile/{user1.id}/delete")
    assert response.status_code == 200


def test_user_events_api_requires_token_or_event_for_leader(
    leader_client, event1_with_reg, user1, user5
):
    """Leaders cannot enumerate arbitrary user events without a valid token or shared event."""
    # Without token or event_id -> forbidden
    response = leader_client.get(f"/api/user/{user5.id}/events")
    assert response.status_code == 403

    # With valid profile token -> allowed
    token = profile_token(leader_client.user.id, user5.id)
    response = leader_client.get(f"/api/user/{user5.id}/events?token={token}")
    assert response.status_code == 200

    # With shared event_id -> allowed
    response = leader_client.get(
        f"/api/user/{user1.id}/events?event_id={event1_with_reg.id}"
    )
    assert response.status_code == 200

    # With unrelated user on that event_id -> forbidden
    response = leader_client.get(
        f"/api/user/{user5.id}/events?event_id={event1_with_reg.id}"
    )
    assert response.status_code == 403


def test_user_events_api_allows_hotline_and_self(hotline_client, user1):
    """Hotline can query any user's events; users can query their own."""
    response = hotline_client.get(f"/api/user/{user1.id}/events")
    assert response.status_code == 200


def test_payment_list_api_requires_confidentiality_agreement(
    leader_client, enable_payment, event1_with_reg
):
    """/api/payments/<event_id>/list must require a signed RGPD confidentiality agreement."""
    leader_client.user.confidentiality_agreement_signature_date = None
    db.session.commit()

    response = leader_client.get(
        f"/api/payments/{event1_with_reg.id}/list?page=1&size=10"
    )
    assert response.status_code == 403


def test_set_competency_badge_requires_confidentiality_agreement(
    leader_client, event1_with_reg, user1
):
    """Setting a competency badge requires a signed RGPD confidentiality agreement."""
    leader_client.user.confidentiality_agreement_signature_date = None
    db.session.commit()

    response = leader_client.post(
        url_for(
            "profile.set_competency_badge",
            badge_id=BadgeIds.Practitioner,
            user_id=user1.id,
            event_id=event1_with_reg.id,
        ),
        data={"level": 4, "activity_id": event1_with_reg.activity_types[0].id},
    )
    assert response.status_code == 302
    assert response.location == "/profile/user/confidentiality"
