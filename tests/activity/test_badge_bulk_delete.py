"""Tests for the deletion of all the competency badges of a level."""

from collectives.models import ActivityType, Badge, BadgeCustomLevel, BadgeIds, db
from collectives.utils.badges import BULK_DELETE_DISPLAYED_BADGES
from tests import utils
from tests.fixtures.misc import custom_skill  # pylint: disable=unused-import

LIST_URL = "/activity_supervision/competency_badge_holders/"
DELETE_URL = "/activity_supervision/competency_badge_holders/bulk_delete"


def _add_badge(user, badge_id, level, activity=None) -> Badge:
    """Adds a badge to a user"""
    badge = Badge(
        user=user,
        badge_id=badge_id,
        level=level,
        activity_id=activity.id if activity else None,
    )
    db.session.add(badge)
    db.session.commit()
    return badge


def _form_data(client, badge_id, level, activity_id) -> dict:
    """Returns the data of the bulk delete form of the badge list page"""
    response = client.get(LIST_URL)
    assert response.status_code == 200
    data = utils.load_data_from_form(response.text, "bulk-delete-badge-form")
    data["bulk_delete-badge_id"] = str(int(badge_id))
    data["bulk_delete-activity_id"] = str(activity_id)
    data["bulk_delete-level"] = str(level)
    return data


def _confirm_data(response, confirmation) -> dict:
    """Returns the data of the confirmation form, with the typed number"""
    data = utils.load_data_from_form(response.text, "bulk-delete-confirm-form")
    data["bulk_delete-confirmation"] = str(confirmation)
    return data


def _badge_ids() -> set[int]:
    """Returns the ids of all the badges"""
    return {badge.id for badge in Badge.query.all()}


def test_bulk_delete_practitioner(supervisor_client, user1, user2, user3):
    """Only the badges of the selected level and activity are deleted, once
    the number of badges is typed."""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    canyon = ActivityType.query.filter_by(name="Canyon").first()

    deleted = {
        _add_badge(user1, BadgeIds.Practitioner, 2, alpinisme).id,
        _add_badge(user2, BadgeIds.Practitioner, 2, alpinisme).id,
    }
    kept = {
        _add_badge(user3, BadgeIds.Practitioner, 3, alpinisme).id,
        # Not supervised by the supervisor
        _add_badge(user3, BadgeIds.Practitioner, 2, canyon).id,
    }

    data = _form_data(supervisor_client, BadgeIds.Practitioner, 2, alpinisme.id)
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 200
    assert "2 badge(s) vont être supprimés" in response.text
    assert _badge_ids() == deleted | kept

    # Wrong number: nothing deleted
    response = supervisor_client.post(DELETE_URL, data=_confirm_data(response, 3))
    assert response.status_code == 200
    assert "Suppression non confirmée" in response.text
    assert _badge_ids() == deleted | kept

    # Right number, but without the confirmation button: nothing deleted
    no_button = _confirm_data(response, 2)
    no_button.pop("bulk_delete-confirm")
    response = supervisor_client.post(DELETE_URL, data=no_button)
    assert response.status_code == 200
    assert _badge_ids() == deleted | kept

    response = supervisor_client.post(DELETE_URL, data=_confirm_data(response, 2))
    assert response.status_code == 302
    assert _badge_ids() == kept


def test_bulk_delete_skill(supervisor_client, user1, user2, custom_skill):
    """Skill badges are deleted whatever their activity, among those the
    supervisor manages: no activity is selected"""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    canyon = ActivityType.query.filter_by(name="Canyon").first()

    deleted = {
        _add_badge(user1, BadgeIds.Skill, custom_skill.level).id,
        _add_badge(user2, BadgeIds.Skill, custom_skill.level, alpinisme).id,
    }
    kept = {_add_badge(user2, BadgeIds.Skill, custom_skill.level, canyon).id}

    data = _form_data(supervisor_client, BadgeIds.Skill, custom_skill.level, "")
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 200
    assert "2 badge(s) vont être supprimés" in response.text
    assert "Sans activité" in response.text
    assert _badge_ids() == deleted | kept

    response = supervisor_client.post(DELETE_URL, data=_confirm_data(response, 2))
    assert response.status_code == 302
    assert _badge_ids() == kept


def test_bulk_delete_skill_of_unsupervised_activity(supervisor_client, user1):
    """Supervisors cannot delete the badges of a skill of another activity"""
    canyon = ActivityType.query.filter_by(name="Canyon").first()
    skill = BadgeCustomLevel(
        level=5, badge_id=BadgeIds.Skill, name="Canyon skill", abbrev="CS"
    )
    skill.activity_type = canyon
    db.session.add(skill)
    db.session.commit()
    BadgeIds.levels.expire_all()
    _add_badge(user1, BadgeIds.Skill, skill.level, canyon)

    data = _form_data(supervisor_client, BadgeIds.Skill, skill.level, "")
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 302
    assert len(Badge.query.all()) == 1


def test_bulk_delete_changed_badges(supervisor_client, user1, user2):
    """The typed number must match the badges at confirmation time"""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    _add_badge(user1, BadgeIds.Practitioner, 1, alpinisme)

    data = _form_data(supervisor_client, BadgeIds.Practitioner, 1, alpinisme.id)
    response = supervisor_client.post(DELETE_URL, data=data)
    confirm = _confirm_data(response, 1)

    _add_badge(user2, BadgeIds.Practitioner, 1, alpinisme)
    response = supervisor_client.post(DELETE_URL, data=confirm)
    assert response.status_code == 200
    assert len(Badge.query.all()) == 2


def test_bulk_delete_unsupervised_activity(supervisor_client, user1):
    """Supervisors cannot select an activity they do not supervise"""
    canyon = ActivityType.query.filter_by(name="Canyon").first()
    _add_badge(user1, BadgeIds.Practitioner, 1, canyon)

    data = _form_data(supervisor_client, BadgeIds.Practitioner, 1, canyon.id)
    data["bulk_delete-confirmation"] = "1"
    data["bulk_delete-confirm"] = "Supprimer"
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 302
    assert len(Badge.query.all()) == 1


def test_bulk_delete_practitioner_requires_activity(supervisor_client, user1):
    """Practice levels are deleted for a single, selected activity"""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    _add_badge(user1, BadgeIds.Practitioner, 1, alpinisme)

    data = _form_data(supervisor_client, BadgeIds.Practitioner, 1, "")
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 302
    assert len(Badge.query.all()) == 1


def test_bulk_delete_many_badges(supervisor_client, user1):
    """The confirmation page only lists the first badges, but all are deleted"""
    alpinisme = ActivityType.query.filter_by(name="Alpinisme").first()
    count = BULK_DELETE_DISPLAYED_BADGES + 10
    for _ in range(count):
        _add_badge(user1, BadgeIds.Practitioner, 1, alpinisme)

    data = _form_data(supervisor_client, BadgeIds.Practitioner, 1, alpinisme.id)
    response = supervisor_client.post(DELETE_URL, data=data)
    assert response.status_code == 200
    assert f"{count} badge(s) vont être supprimés" in response.text
    assert "… et 10 autres badges." in response.text
    assert response.text.count(user1.full_name()) == BULK_DELETE_DISPLAYED_BADGES

    response = supervisor_client.post(DELETE_URL, data=_confirm_data(response, count))
    assert response.status_code == 302
    assert len(Badge.query.all()) == 0
