"""User autocomplete tests."""

from collectives.utils.profile_token import profile_token

# pylint: disable=unused-argument


def get_url(query, max_returns=8):
    """Creates the url to search for the query

    :param string query: the name part to find
    :param int max: the maximum number of returned users.
    :returns: the url to the autocomplete api"""
    return f"/api/users/autocomplete/?q={query}&l={max_returns}"


def test_search_users(leader_client, user1, user2, user3, user4):
    """Test to find Paterson users with autocomplete"""
    user4.last_name = "Paterson"
    response = leader_client.get(get_url("Pat"))
    assert response.status_code == 200
    assert len(response.json) == 2
    assert response.json[0]["full_name"] == "Jake PATERSON"


def test_search_users_full_name(leader_client, user1, user2, user3, user4):
    """Test to find Paterson users using both first and last name"""
    user4.last_name = "Paterson"
    response = leader_client.get(get_url("ly Pat"))
    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["full_name"] == "Kimberly PATERSON"


def test_search_no_found(leader_client, user1, user2, user3, user4):
    """Test to check the response if nothing is found"""
    response = leader_client.get(get_url("xxx"))
    assert response.status_code == 200
    assert len(response.json) == 0


def test_search_returns_license(leader_client, user1):
    """Each result must expose the license number."""
    response = leader_client.get(get_url(user1.last_name))
    assert response.status_code == 200
    assert len(response.json) >= 1
    assert "license" in response.json[0]
    assert response.json[0]["license"] == user1.license


def test_search_returns_valid_profile_token(leader_client, user1, user2):
    """Each result must carry a signed HMAC token bound to the requesting viewer."""
    response = leader_client.get(get_url(user1.last_name))
    assert response.status_code == 200
    assert len(response.json) >= 1

    result = next(r for r in response.json if r["id"] == user1.id)
    assert result["token"] == profile_token(leader_client.user.id, user1.id)
    # A different viewer would get a different token
    assert result["token"] != profile_token(user2.id, user1.id)


def test_search_users_escapes_like_wildcards(leader_client, user1, user2):
    """LIKE wildcards (% and _) in the query must be matched literally."""
    for wildcard_query in ("%%", "__", "%_%"):
        response = leader_client.get(get_url(wildcard_query, max_returns=100))
        assert response.status_code == 200
        assert response.json == []


def test_search_users_caps_limit(leader_client, user1, user2, user3, monkeypatch):
    """The l parameter is clamped to MAX_AUTOCOMPLETE_LIMIT."""
    from collectives.api import autocomplete_user

    monkeypatch.setattr(autocomplete_user, "MAX_AUTOCOMPLETE_LIMIT", 2)
    user1.last_name = "Dupont"
    user2.last_name = "Dupont"
    user3.last_name = "Dupont"

    response = leader_client.get(get_url("Dupont", max_returns=1000))
    assert response.status_code == 200
    assert len(response.json) == 2

    response = leader_client.get(get_url("Dupont", max_returns=-5))
    assert response.status_code == 200
    assert len(response.json) == 1
