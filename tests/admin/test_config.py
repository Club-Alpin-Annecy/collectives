""" " Testing administration"""

from datetime import datetime

import yaml
from bs4 import BeautifulSoup

from collectives.models import Configuration


def get_textarea_value(soup, name):
    """Select and return a textarea value
    :param soup: a beautiful soup object with the whole html page loaded
    :param name: the name of the textarea to extract
    :returns: the textarea value"""
    return soup.select_one(f'#form_{name} textarea[name="content"]').getText().strip()


def get_input_value(soup, name):
    """Select and return an input value
    :param soup: a beautiful soup object with the whole html page loaded
    :param name: the name of the input to extract
    :returns: the input value"""
    return soup.select_one(f'#form_{name} input[name="content"]')["value"]


def test_config_list(admin_client):
    """Test display of configuration page"""
    response = admin_client.get("/technician/configuration/TEST")
    assert response.status_code == 200

    soup = BeautifulSoup(response.text, features="lxml")

    assert "checked" in soup.select_one('#form_test_bool input[name="content"]').attrs
    assert get_input_value(soup, "test_int") == "1235"
    assert get_input_value(soup, "test_date") == "2022-02-03 00:02:02"
    assert get_input_value(soup, "test_float") == "5.0"
    assert get_input_value(soup, "test_string") == "ceci est un test 2 ü éè à"
    assert (
        'Съешь же ещё этих мягких французских булок, да выпей чаю"'
        in get_textarea_value(soup, "test_longstring")
    )
    assert get_input_value(soup, "test_hidden") == "*****"

    configuration = yaml.safe_load(get_textarea_value(soup, "test_dict"))
    assert configuration["test1"] == "ü éè à"


def test_config_update(admin_client):
    """Test update of a configuration item"""

    data = {"name": "test_bool"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    data = {"name": "test_int", "content": "5689"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    data = {"name": "test_date", "content": "2020-01-01 00:00:00"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    data = {"name": "test_float", "content": "1.69"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    data = {"name": "test_string", "content": "test é^"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    data = {"name": "test_hidden", "content": "*****"}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    long_test = """long test é^
    1236555"""
    data = {"name": "test_longstring", "content": long_test}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    dict_test = """test1: zzzzz
test2: oooooé$£¤"""
    data = {"name": "test_dict", "content": dict_test}
    response = admin_client.post("/technician/configuration/TEST", data=data)
    assert response.status_code == 302

    response = admin_client.get("/technician/configuration/TEST")
    assert response.status_code == 200
    soup = BeautifulSoup(response.text, features="lxml")

    assert (
        "checked" not in soup.select_one('#form_test_bool input[name="content"]').attrs
    )
    assert not Configuration.test_bool

    assert get_input_value(soup, "test_int") == "5689"
    assert Configuration.test_int == 5689

    assert get_input_value(soup, "test_date") == "2020-01-01 00:00:00"
    assert Configuration.test_date == datetime(2020, 1, 1, 0, 0, 0)

    assert get_input_value(soup, "test_float") == "1.69"
    assert Configuration.test_float == 1.69

    assert get_input_value(soup, "test_string") == "test é^"
    assert Configuration.test_string == "test é^"

    assert Configuration.test_longstring == long_test
    assert get_textarea_value(soup, "test_longstring") == long_test
    assert Configuration.test_longstring == long_test

    test_dict = yaml.safe_load(get_textarea_value(soup, "test_dict"))
    assert test_dict["test2"] == "oooooé$£¤"
    assert Configuration.test_dict["test2"] == "oooooé$£¤"

    assert Configuration.test_hidden == "Mot de pass"


def test_config_update_invalid_rejected(admin_client):
    """Test invalid configuration form data is rejected without modifying DB."""
    item = Configuration.get_item("test_int")
    original_content = item.content
    original_user_id = item.user_id
    original_date = item.date

    response = admin_client.post(
        "/technician/configuration/TEST",
        data={"name": "test_int", "content": "not-an-int"},
    )
    assert response.status_code == 302
    assert response.location == "/technician/configuration/TEST"

    item = Configuration.get_item("test_int")
    assert item.content == original_content
    assert item.user_id == original_user_id
    assert item.date == original_date


def test_config_update_invalid_yaml_rejected(admin_client):
    """Test malformed YAML is caught and rejected without modifying DB."""
    item = Configuration.get_item("test_dict")
    original_content = item.content
    original_user_id = item.user_id
    original_date = item.date

    response = admin_client.post(
        "/technician/configuration/TEST",
        data={"name": "test_dict", "content": "test1: [unclosed"},
    )
    assert response.status_code == 302
    assert response.location == "/technician/configuration/TEST"

    item = Configuration.get_item("test_dict")
    assert item.content == original_content
    assert item.user_id == original_user_id
    assert item.date == original_date


def test_config_update_hidden_placeholder_rejected(admin_client):
    """Test hidden placeholder '*****' does not modify content, user_id or date."""
    item = Configuration.get_item("test_hidden")
    original_content = item.content
    original_user_id = item.user_id
    original_date = item.date

    response = admin_client.post(
        "/technician/configuration/TEST",
        data={"name": "test_hidden", "content": "*****"},
    )
    assert response.status_code == 302
    assert response.location == "/technician/configuration/TEST"

    item = Configuration.get_item("test_hidden")
    assert item.content == original_content
    assert item.user_id == original_user_id
    assert item.date == original_date
