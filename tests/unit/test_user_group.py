"""Unit tests for UserGroup class"""

from datetime import date, datetime

from collectives.models import (
    BadgeIds,
    Configuration,
    RegistrationStatus,
    RoleIds,
    User,
    UserType,
    db,
)
from collectives.models.badge import Badge
from collectives.models.user_group import (
    GroupBadgeCondition,
    GroupEventCondition,
    GroupLicenseCondition,
    GroupLicenseSeniorityCondition,
    GroupRoleCondition,
    UserGroup,
    license_season,
)
from collectives.utils.time import current_time


# pylint: disable=R0915
# pylint: disable=too-many-arguments
# pylint: disable=too-many-positional-arguments
# pylint: disable=too-many-locals
def test_user_group_members(
    event1_with_reg,
    user1,
    user2,
    president_user,
    leader_user,
    supervisor_user,
):
    """Test listing user group members"""

    user2_reg = next(reg for reg in event1_with_reg.registrations if reg.user == user2)
    user2_reg.status = RegistrationStatus.Waiting
    db.session.add(user2_reg)

    group0 = UserGroup()

    # Test event conditions
    gec = GroupEventCondition(event_id=event1_with_reg.id)
    db.session.add(gec)

    group0.event_conditions.append(gec)
    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 4
    assert user1 in group0_members
    assert user2 not in group0_members
    assert leader_user in group0_members
    assert president_user not in group0_members

    gec.is_leader = False
    db.session.add(gec)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 3
    assert user1 in group0_members
    assert leader_user not in group0_members

    gec.is_leader = None
    db.session.add(gec)
    db.session.commit()

    group0.event_conditions.clear()
    db.session.delete(gec)
    db.session.commit()

    # Test role conditions
    grc1 = GroupRoleCondition(role_id=RoleIds.President)
    grc2 = GroupRoleCondition(
        role_id=RoleIds.ActivitySupervisor,
        activity_id=supervisor_user.get_supervised_activities()[0].id,
    )
    group0.role_conditions.append(grc1)
    group0.role_conditions.append(grc2)

    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 2
    assert supervisor_user in group0_members
    assert president_user in group0_members
    assert leader_user not in group0_members

    grc2.activity_id += 1
    db.session.add(grc2)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 1
    assert supervisor_user not in group0_members
    assert president_user in group0_members

    group0.role_conditions.clear()
    db.session.delete(grc1)
    db.session.delete(grc2)
    db.session.commit()

    # Test license conditions
    user1.license_category = "J1"
    president_user.license_category = "J2"

    glc1 = GroupLicenseCondition(license_category="J1")
    glc2 = GroupLicenseCondition(license_category="J2")
    group0.license_conditions.append(glc1)
    group0.license_conditions.append(glc2)

    db.session.add(group0)
    db.session.add(user1)
    db.session.add(president_user)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 2
    assert supervisor_user not in group0_members
    assert president_user in group0_members
    assert user1 in group0_members

    # Test combination
    grc1 = GroupRoleCondition(role_id=RoleIds.President)
    group0.role_conditions.append(grc1)
    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 1
    assert president_user in group0_members

    gec = GroupEventCondition(event_id=event1_with_reg.id)
    group0.event_conditions.append(gec)
    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 0

    # Test negation
    gec.invert = True
    db.session.add(gec)
    db.session.commit()
    group0_members = group0.get_members()
    assert len(group0_members) == 1
    assert president_user in group0_members

    group0.badge_conditions.clear()
    group0.role_conditions.clear()
    group0.event_conditions.clear()
    for cond in group0.license_conditions:
        cond.invert = True
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 5
    assert president_user not in group0_members
    assert user1 not in group0_members


def test_badge_user_group_members(
    user_with_expired_benevole_badge,
    user_with_valid_benevole_badge,
    user_with_valid_suspended_badge,
):
    """Test listing user group members with bagde conditions"""

    time = current_time()
    group0 = UserGroup()

    # Test event conditions
    grc = GroupBadgeCondition(badge_id=BadgeIds.Benevole)
    db.session.add(grc)

    group0.badge_conditions.append(grc)
    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members(time=time)
    assert len(group0_members) == 1
    assert user_with_valid_benevole_badge in group0_members

    grc.invert = True
    db.session.commit()

    group0_members = group0.get_members(time=time)
    assert len(group0_members) >= 2
    assert user_with_valid_benevole_badge not in group0_members

    grc.invert = False
    grc.badge_id = None
    db.session.commit()

    group0_members = group0.get_members(time=time)
    assert len(group0_members) == 2
    assert user_with_valid_benevole_badge in group0_members
    assert user_with_valid_suspended_badge in group0_members
    assert user_with_expired_benevole_badge not in group0_members


def test_badge_level_user_group_members(
    user1: User,
    user_with_practitioner_badge: User,
    user_with_skill_badge: User,
):
    """Test listing user group members with bagde conditions and levels"""

    group0 = UserGroup()

    # Test event conditions
    user_level = user_with_practitioner_badge.get_most_relevant_competency_badge(
        BadgeIds.Practitioner
    ).level
    grc = GroupBadgeCondition(badge_id=BadgeIds.Practitioner, level=user_level)
    db.session.add(grc)

    group0.badge_conditions.append(grc)
    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 1
    assert user_with_practitioner_badge in group0_members

    grc.level += 1
    db.session.add(grc)
    db.session.commit()
    group0_members = group0.get_members()
    assert len(group0_members) == 0

    grc.level = user_with_skill_badge.get_most_relevant_competency_badge(
        BadgeIds.Skill
    ).level
    grc.badge_id = BadgeIds.Skill
    db.session.commit()

    group0_members = group0.get_members()
    assert len(group0_members) == 1
    assert user_with_skill_badge in group0_members


def test_any_role_condition(user1, president_user, leader_user):
    """Test "any role" group condition"""

    group0 = UserGroup()

    any_role_condition = GroupRoleCondition()
    group0.role_conditions.append(any_role_condition)

    db.session.add(group0)
    db.session.commit()

    group0_members = group0.get_members()
    assert user1 not in group0_members
    assert president_user in group0_members
    assert leader_user in group0_members


def test_badge_condition_with_null_and_non_null_expiration(
    user_with_valid_benevole_badge,
    user_with_expired_benevole_badge,
):
    """Test GroupBadgeCondition behavior with null and non-null expiration dates

    This test verifies that:
    - Badges with null expiration_date are considered valid
    - Badges with expiration_date in the future are considered valid
    - Badges with expiration_date in the past are considered expired
    """

    time = current_time()
    group0 = UserGroup()

    # Create a badge condition for Benevole badges
    gbc = GroupBadgeCondition()
    gbc.badge_id = BadgeIds.Benevole
    db.session.add(gbc)

    group0.badge_conditions.append(gbc)
    db.session.add(group0)
    db.session.commit()

    # User with valid badge should be in the group
    group0_members = group0.get_members(time=time)
    assert user_with_valid_benevole_badge in group0_members

    # User with expired badge should not be in the group
    assert user_with_expired_benevole_badge not in group0_members

    # Test: Add a badge with null expiration_date to the expired user
    # This badge should be considered valid
    badge_with_null_expiration = Badge()
    badge_with_null_expiration.user_id = user_with_expired_benevole_badge.id
    badge_with_null_expiration.badge_id = BadgeIds.Benevole
    badge_with_null_expiration.expiration_date = None  # Null expiration date
    badge_with_null_expiration.grantor_id = user_with_valid_benevole_badge.id
    db.session.add(badge_with_null_expiration)
    db.session.commit()

    # Now the user should be in the group due to the null-expiration badge
    group0_members = group0.get_members(time=time)
    assert user_with_expired_benevole_badge in group0_members

    # Test: Invert condition - users without Benevole badges
    gbc.invert = True
    db.session.commit()

    group0_members = group0.get_members(time=time)
    assert user_with_valid_benevole_badge not in group0_members
    assert (
        user_with_expired_benevole_badge not in group0_members
    )  # Has badge with null expiration


def test_license_season(app):
    """Test that seasons are named after the year they end in"""
    # pylint: disable=unused-argument
    assert Configuration.LICENSE_RENEWAL_MONTH == 9
    assert license_season(date(2026, 8, 31)) == 2026
    assert license_season(date(2026, 9, 1)) == 2027
    assert license_season(datetime(2027, 1, 15, 10, 0)) == 2027


def test_license_seniority_user_group_members(user1, user2, user3, user4):
    """Test license seniority conditions, which only match Extranet users"""

    # Season 2027 runs from September 2026 to August 2027
    event_time = datetime(2027, 1, 15, 10, 0)

    user1.type = UserType.Extranet
    user1.license = "740020270001"  # First license for season 2027
    user2.type = UserType.Extranet
    user2.license = "740020260001"  # First license for season 2026
    user3.type = UserType.Extranet
    user3.license = "740020140001"  # Long-time member
    user4.type = UserType.Local  # Not an Extranet user
    user4.license = "740020270002"
    db.session.commit()

    group = UserGroup()
    condition = GroupLicenseSeniorityCondition(max_seniority=0)
    group.license_seniority_conditions.append(condition)
    db.session.add(group)
    db.session.commit()

    assert group.has_conditions()

    members = group.get_members(event_time)
    assert members == [user1]

    # For an event of the previous season, members of season 2026 are new
    assert set(group.get_members(datetime(2026, 8, 15))) == {user1, user2}

    condition.max_seniority = 1
    db.session.commit()
    members = group.get_members(event_time)
    assert set(members) == {user1, user2}

    # Inverted: only Extranet users with more seniority
    condition.max_seniority = 0
    condition.invert = True
    db.session.commit()
    members = group.get_members(event_time)
    assert set(members) == {user2, user3}

    clone = group.clone()
    assert clone.license_seniority_conditions[0].max_seniority == 0
    assert clone.license_seniority_conditions[0].invert
