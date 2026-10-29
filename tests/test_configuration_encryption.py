"""Tests of the encryption of hidden configuration items (issue #973).

Contract pinned here:

* ``collectives.utils.secrets_crypto`` offers ``encrypt(text, name) -> str``,
  ``decrypt(token, name) -> str``, ``needs_rotation(token, name)`` and
  ``rotate(token, name)``, using a key derived per item name from ``SECRET_KEY``
  and the entries of ``SECRET_KEY_FALLBACKS``;
* a hidden item is stored as the JSON object ``{"encrypted": "<token>"}``;
* ``ConfigurationItem.content`` and ``Configuration.<NAME>`` return clear values;
* an unreadable value reads as ``""`` with one warning that never shows the value;
* the migration that encrypts existing values is found by its key-derivation
  label and run through Alembic operations on the test database.
"""

# pylint: disable=unused-argument,redefined-outer-name
import base64
import importlib.util
import json
import logging
import os
import sys
import traceback
from pathlib import Path

import flask
import pytest
from itsdangerous import URLSafeTimedSerializer

import collectives
from collectives.models import Configuration, ConfigurationItem, db
from collectives.utils import init
from collectives.utils.anonymize import anonymize

HIDDEN = "test_hidden"
PLAIN = "test_string"
CONFIGURATION_FOLDER = "TEST"
TEST_YAML = "tests/assets/configuration.test.yaml"
KEY_LABEL = "collectives-configuration-secrets-v1"
MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations" / "versions"
SECRETS = [
    "mot de passe é à ü",
    "-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg\nkqhkiG9w0BAQEFAA\n-----END PRIVATE KEY-----\n",
    "日本語 and \"quotes\" and 'apostrophes'",
]


def crypto():
    """The ``collectives.utils.secrets_crypto`` module, imported when a test needs it."""
    return importlib.import_module("collectives.utils.secrets_crypto")


def raw_json(name: str) -> str:
    """The text stored in the ``json_content`` column of an item."""
    db.session.commit()
    db.session.expire_all()
    value = ConfigurationItem.query.filter_by(name=name).one().json_content
    return value.decode("utf-8") if isinstance(value, bytes) else value


def store(name: str, value) -> None:
    """Sets an item's content through the model, and forgets any cached copy."""
    ConfigurationItem.query.filter_by(name=name).one().content = value
    db.session.commit()
    Configuration.uncache(name)


def store_in_clear(name: str, value) -> None:
    """Writes a clear JSON value straight into the column, as before #973."""
    item = ConfigurationItem.query.filter_by(name=name).one()
    item.json_content = json.dumps(value, ensure_ascii=False)
    db.session.commit()
    Configuration.uncache(name)


def read(name: str):
    """The content of an item, read afresh from the database."""
    Configuration.uncache(name)
    db.session.expire_all()
    return ConfigurationItem.query.filter_by(name=name).one().content


# ------------------------------------------------------- the crypto module


def test_encrypt_returns_a_token_that_hides_the_text(app):
    """The token is a string, different each time, and does not show the text."""
    first = crypto().encrypt(SECRETS[0], HIDDEN)
    second = crypto().encrypt(SECRETS[0], HIDDEN)
    assert isinstance(first, str)
    assert first != second
    assert SECRETS[0] not in first


@pytest.mark.parametrize("text", SECRETS)
def test_decrypt_gives_back_the_text(app, text):
    """Round trip, accents and line breaks included."""
    assert crypto().decrypt(crypto().encrypt(text, HIDDEN), HIDDEN) == text


def test_encryption_works_with_the_default_secret_key(app):
    """Development setups keep working."""
    assert app.config["SECRET_KEY"] == app.config["DEFAULT_SECRET_KEY"]
    assert crypto().decrypt(crypto().encrypt("x", HIDDEN), HIDDEN) == "x"


def test_the_key_depends_on_secret_key(app):
    """A token made under one key is not readable under an unrelated one."""
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = "another-key-entirely"
    with pytest.raises(Exception):
        crypto().decrypt(token, HIDDEN)


def test_decrypt_tries_the_fallback_keys(app):
    """After rotation, the old key in SECRET_KEY_FALLBACKS still decrypts."""
    app.config["SECRET_KEY"] = "old-key"
    token = crypto().encrypt("kept", HIDDEN)
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    assert crypto().decrypt(token, HIDDEN) == "kept"


def test_encryption_always_uses_the_current_key(app):
    """A new token must be readable without the fallback."""
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    token = crypto().encrypt("fresh", HIDDEN)
    app.config["SECRET_KEY_FALLBACKS"] = []
    assert crypto().decrypt(token, HIDDEN) == "fresh"


# ------------------------------------------------ storage and transparent reads


def test_hidden_item_is_stored_as_an_encrypted_object(app):
    """json_content is {"encrypted": token} and the clear text is nowhere in it."""
    store(HIDDEN, SECRETS[0])
    raw = raw_json(HIDDEN)
    stored = json.loads(raw)
    assert list(stored) == ["encrypted"]
    assert isinstance(stored["encrypted"], str)
    assert SECRETS[0] not in raw
    assert "mot de passe" not in raw


def test_configuration_returns_the_clear_value(app):
    """The rest of the app keeps reading clear values."""
    store(HIDDEN, SECRETS[0])
    assert getattr(Configuration, HIDDEN) == SECRETS[0]


@pytest.mark.parametrize("text", SECRETS)
def test_hidden_item_round_trip(app, text):
    """Accents, quotes and multi-line values (DKIM_KEY) survive."""
    store(HIDDEN, text)
    assert read(HIDDEN) == text


def test_non_hidden_item_is_stored_as_before(app):
    """Other items are plain JSON, readable in the table."""
    store(PLAIN, "texte clair é")
    assert json.loads(raw_json(PLAIN)) == "texte clair é"
    assert "texte clair" in raw_json(PLAIN)
    assert read(PLAIN) == "texte clair é"


def test_cache_never_holds_a_token(app):
    """Configuration._cache keeps the clear value, never the encrypted object."""
    store(HIDDEN, SECRETS[0])
    assert getattr(Configuration, HIDDEN) == SECRETS[0]
    entry = Configuration._cache[HIDDEN]  # pylint: disable=protected-access
    assert entry["content"] == SECRETS[0]
    assert "encrypted" not in repr(entry)


# ------------------------------------------------------ rotation and failures


def test_resaving_after_rotation_uses_the_new_key(app):
    """Old key as fallback: still readable; saved again, readable without it."""
    app.config["SECRET_KEY"] = "old-key"
    store(HIDDEN, SECRETS[0])
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    assert read(HIDDEN) == SECRETS[0]
    store(HIDDEN, read(HIDDEN))
    app.config["SECRET_KEY_FALLBACKS"] = []
    assert read(HIDDEN) == SECRETS[0]


def test_wrong_key_reads_as_empty_with_one_warning(app, caplog):
    """No crash; "" as for an unset secret; a warning naming the item only."""
    store(HIDDEN, SECRETS[0])
    token = json.loads(raw_json(HIDDEN))["encrypted"]
    app.config["SECRET_KEY"] = "lost-key"
    with caplog.at_level(logging.WARNING):
        assert read(HIDDEN) == ""
    warnings = [r for r in caplog.records if HIDDEN in r.getMessage()]
    assert len(warnings) == 1
    assert warnings[0].levelno == logging.WARNING
    text = " ".join(record.getMessage() for record in caplog.records)
    assert SECRETS[0] not in text
    assert token not in text


def test_corrupt_token_reads_as_empty(app, caplog):
    """A damaged token behaves like a lost key."""
    db.session.commit()
    item = ConfigurationItem.query.filter_by(name=HIDDEN).one()
    item.json_content = json.dumps({"encrypted": "not-a-fernet-token"})
    db.session.commit()
    with caplog.at_level(logging.WARNING):
        assert read(HIDDEN) == ""
    assert any(HIDDEN in record.getMessage() for record in caplog.records)


def test_secret_is_never_logged(app, caplog):
    """Writing and reading a hidden item leaves no clear value in any log."""
    with caplog.at_level(logging.DEBUG):
        store(HIDDEN, SECRETS[0])
        assert read(HIDDEN) == SECRETS[0]
    text = " ".join(record.getMessage() for record in caplog.records)
    assert SECRETS[0] not in text


# --------------------------------------------------------- admin and export


def test_admin_page_masks_the_value_and_shows_no_token(admin_client):
    """The page shows ***** (as before) and neither the secret nor its token."""
    store(HIDDEN, "TOPSECRETVALUE")
    token = json.loads(raw_json(HIDDEN))["encrypted"]
    response = admin_client.get(f"/technician/configuration/{CONFIGURATION_FOLDER}")
    assert response.status_code == 200
    assert "TOPSECRETVALUE" not in response.text
    assert token not in response.text
    assert 'value="*****"' in response.text


def test_admin_update_of_a_hidden_item_is_stored_encrypted(admin_client):
    """A new value typed in the admin form is encrypted and readable."""
    data = {"name": HIDDEN, "content": "nouveau secret é"}
    response = admin_client.post(
        f"/technician/configuration/{CONFIGURATION_FOLDER}", data=data
    )
    assert response.status_code == 302
    assert "nouveau secret" not in raw_json(HIDDEN)
    assert list(json.loads(raw_json(HIDDEN))) == ["encrypted"]
    assert read(HIDDEN) == "nouveau secret é"


def test_anonymized_export_still_empties_encrypted_items(app):
    """The scrubber writes a plain empty string, which reads as ''."""
    store(HIDDEN, SECRETS[0])
    db.session.commit()
    with db.engine.begin() as connection:
        anonymize(connection)
    db.session.expire_all()
    assert json.loads(raw_json(HIDDEN)) == ""
    assert read(HIDDEN) == ""


# ---------------------------------------------------- start-up synchronisation


def test_startup_sync_encrypts_a_hidden_value_still_in_clear(app):
    """An item that is hidden but stored in clear is encrypted on next start."""
    store_in_clear(HIDDEN, "clair avant")
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert "clair avant" not in raw_json(HIDDEN)
    assert list(json.loads(raw_json(HIDDEN))) == ["encrypted"]
    assert read(HIDDEN) == "clair avant"


def test_startup_sync_leaves_encrypted_values_alone(app):
    """Running the sync twice does not re-encrypt: the stored text is unchanged."""
    store(HIDDEN, SECRETS[0])
    before = raw_json(HIDDEN)
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert raw_json(HIDDEN) == before


def test_startup_sync_encrypts_a_newly_created_hidden_item(app):
    """A hidden item created from the YAML default is stored encrypted."""
    ConfigurationItem.query.filter_by(name=HIDDEN).delete()
    db.session.commit()
    Configuration.uncache(HIDDEN)
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert "Mot de pass" not in raw_json(HIDDEN)
    assert read(HIDDEN) == "Mot de pass"


def test_startup_sync_keeps_plain_items_plain(app):
    """Non-hidden items are not encrypted by the sync."""
    init.init_config(app=app, force=True, path=TEST_YAML, clean=False)
    assert json.loads(raw_json(PLAIN)) == read(PLAIN)


# ------------------------------------------------------------ the migration


def load_migration():
    """Imports the migration file that carries the key-derivation label."""
    candidates = [
        path
        for path in MIGRATIONS_DIR.glob("*.py")
        if KEY_LABEL in path.read_text(encoding="utf-8")
    ]
    assert len(candidates) == 1, f"expected one migration with {KEY_LABEL!r}"
    spec = importlib.util.spec_from_file_location("secrets_migration", candidates[0])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_migration(direction: str) -> None:
    """Runs ``upgrade()`` or ``downgrade()`` of the migration on the test database."""
    # pylint: disable=import-outside-toplevel
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    module = load_migration()
    db.session.commit()
    with db.engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            getattr(module, direction)()
    db.session.expire_all()


def test_migration_upgrade_encrypts_existing_hidden_values(app):
    """Clear hidden values become {"encrypted": token}; plain ones are untouched."""
    store_in_clear(HIDDEN, "ancien secret é")
    store_in_clear(PLAIN, "reste clair")
    run_migration("upgrade")
    assert "ancien secret" not in raw_json(HIDDEN)
    assert list(json.loads(raw_json(HIDDEN))) == ["encrypted"]
    assert read(HIDDEN) == "ancien secret é"
    assert json.loads(raw_json(PLAIN)) == "reste clair"


def test_migration_upgrade_is_idempotent(app):
    """Already-encrypted values are left exactly as they are."""
    store_in_clear(HIDDEN, "ancien")
    run_migration("upgrade")
    once = raw_json(HIDDEN)
    run_migration("upgrade")
    assert raw_json(HIDDEN) == once


def test_migration_downgrade_restores_clear_values(app):
    """Going back decrypts hidden values into plain JSON strings."""
    store(HIDDEN, "secret à garder")
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "secret à garder"


def test_migration_downgrade_leaves_clear_values_alone(app):
    """A value that is not encrypted stays as it is when going back."""
    store_in_clear(HIDDEN, "déjà clair")
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "déjà clair"


def test_migration_derives_its_key_like_the_module(app):
    """Pinned: a value encrypted by the module is decrypted by the migration."""
    token = crypto().encrypt("depuis le module", HIDDEN)
    item = ConfigurationItem.query.filter_by(name=HIDDEN).one()
    item.json_content = json.dumps({"encrypted": token})
    db.session.commit()
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "depuis le module"


@pytest.mark.parametrize("direction", ["upgrade", "downgrade"])
def test_migration_refuses_offline_sql_mode(app, direction):
    """Without a database to read, it cannot encrypt: it stops with a clear error."""
    # pylint: disable=import-outside-toplevel
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    module = load_migration()
    context = MigrationContext.configure(
        dialect_name="sqlite", opts={"as_sql": True, "output_buffer": None}
    )
    with Operations.context(context):
        with pytest.raises(Exception) as raised:
            getattr(module, direction)()
    assert "offline" in str(raised.value).lower() or "--sql" in str(raised.value)


# ---------------------------------------- edge cases

CONFIG_PY = Path(__file__).resolve().parents[1] / "config.py"


def stored_token(name: str) -> str:
    """The Fernet token stored for an encrypted item."""
    return json.loads(raw_json(name))["encrypted"]


def clear_other_hidden_items() -> None:
    """Empties every hidden item but ``test_hidden``, so key changes affect one row."""
    for item in ConfigurationItem.query.filter_by(hidden=True).all():
        if item.name != HIDDEN:
            item.json_content = json.dumps("")
    db.session.commit()


def snapshot() -> dict[str, str]:
    """Every item's stored text, by name."""
    db.session.commit()
    db.session.expire_all()
    rows = ConfigurationItem.query.all()
    return {
        row.name: (
            row.json_content.decode("utf-8")
            if isinstance(row.json_content, bytes)
            else row.json_content
        )
        for row in rows
    }


@pytest.fixture
def rotated_secret(app):
    """A secret stored under "old-key" while the app now runs on "new-key"."""
    app.config["SECRET_KEY"] = "old-key"
    store(HIDDEN, SECRETS[0])
    clear_other_hidden_items()
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    return stored_token(HIDDEN)


# rotation at start-up


def test_needs_rotation_only_for_tokens_a_fallback_alone_reads(app, rotated_secret):
    """True for an old-key token, False for a current-key token."""
    assert crypto().needs_rotation(rotated_secret, HIDDEN) is True
    assert crypto().needs_rotation(crypto().encrypt("x", HIDDEN), HIDDEN) is False


def test_rotate_reencrypts_under_the_current_key(app, rotated_secret):
    """The new token is readable without the fallback."""
    token = crypto().rotate(rotated_secret, HIDDEN)
    assert isinstance(token, str)
    assert token != rotated_secret
    app.config["SECRET_KEY_FALLBACKS"] = []
    assert crypto().decrypt(token, HIDDEN) == SECRETS[0]


def test_startup_sync_rotates_a_token_only_a_fallback_reads(app, rotated_secret):
    """After one start, the fallback can be dropped without losing the secret."""
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert stored_token(HIDDEN) != rotated_secret
    app.config["SECRET_KEY_FALLBACKS"] = []
    assert read(HIDDEN) == SECRETS[0]


def test_startup_sync_logs_the_rotation_by_name_only(app, rotated_secret, caplog):
    """One info line for the rotated item, never the value or the token."""
    with caplog.at_level(logging.INFO):
        init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    lines = [r.getMessage() for r in caplog.records if HIDDEN in r.getMessage()]
    assert len(lines) >= 1
    text = " ".join(record.getMessage() for record in caplog.records)
    assert SECRETS[0] not in text
    assert rotated_secret not in text


def test_startup_sync_leaves_current_key_tokens_byte_identical(app):
    """Nothing to rotate: the stored text does not change."""
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    store(HIDDEN, SECRETS[0])
    before = raw_json(HIDDEN)
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert raw_json(HIDDEN) == before


# str or bytes keys


def test_bytes_secret_key_works(app):
    """Flask accepts bytes for SECRET_KEY: so does the encryption."""
    app.config["SECRET_KEY"] = b"\x00binary-key\xff"
    assert crypto().decrypt(crypto().encrypt("é", HIDDEN), HIDDEN) == "é"


def test_bytes_and_str_keys_with_the_same_text_are_the_same_key(app):
    """Only str is encoded; bytes are used as they are."""
    app.config["SECRET_KEY"] = "same-key"
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = b"same-key"
    assert crypto().decrypt(token, HIDDEN) == "x"


def test_bytes_fallback_works(app):
    """A bytes entry in SECRET_KEY_FALLBACKS decrypts old tokens."""
    app.config["SECRET_KEY"] = b"old-key"
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = [b"old-key"]
    assert crypto().decrypt(token, HIDDEN) == "x"


def test_migration_accepts_a_bytes_secret_key(app):
    """Upgrade and downgrade run with a bytes SECRET_KEY."""
    app.config["SECRET_KEY"] = b"bytes-key"
    clear_other_hidden_items()
    store_in_clear(HIDDEN, "à chiffrer")
    run_migration("upgrade")
    assert crypto().decrypt(stored_token(HIDDEN), HIDDEN) == "à chiffrer"
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "à chiffrer"


def test_migration_accepts_a_bytes_fallback(app):
    """Downgrade reads a token made under a bytes fallback."""
    app.config["SECRET_KEY"] = b"old-key"
    store(HIDDEN, "ancien")
    clear_other_hidden_items()
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = [b"old-key"]
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "ancien"


# a single string is one key


@pytest.mark.parametrize("wrap", [str, bytes], ids=["str", "bytes"])
def test_single_fallback_given_as_text_is_one_key(app, wrap):
    """ "old-key" is one key, not the characters 'o', 'l', 'd'…"""
    app.config["SECRET_KEY"] = "old-key"
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = (
        wrap("old-key".encode()) if wrap is bytes else "old-key"
    )
    assert crypto().decrypt(token, HIDDEN) == "x"


@pytest.mark.parametrize(
    "empty", [None, "", [], ()], ids=["none", "empty", "list", "tuple"]
)
def test_empty_fallbacks_mean_no_fallback(app, empty):
    """None, '' and empty sequences: only SECRET_KEY decrypts."""
    app.config["SECRET_KEY"] = "old-key"
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = empty
    with pytest.raises(Exception):
        crypto().decrypt(token, HIDDEN)
    assert crypto().decrypt(crypto().encrypt("y", HIDDEN), HIDDEN) == "y"


def test_tuple_of_fallbacks_is_used_as_is(app):
    """A tuple lists several keys."""
    app.config["SECRET_KEY"] = "oldest"
    token = crypto().encrypt("x", HIDDEN)
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = ("oldest", "older")
    assert crypto().decrypt(token, HIDDEN) == "x"


def test_migration_single_text_fallback_is_one_key(app):
    """Same rule in the migration's downgrade."""
    app.config["SECRET_KEY"] = "old-key"
    store(HIDDEN, "ancien")
    clear_other_hidden_items()
    app.config["SECRET_KEY"] = "new-key"
    app.config["SECRET_KEY_FALLBACKS"] = "old-key"
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "ancien"


# the environment variable in config.py


def load_config_py():
    """Executes ``config.py`` afresh; pinned: it is read as a module, no helper."""
    spec = importlib.util.spec_from_file_location("config_under_test", CONFIG_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_config_py_turns_the_env_fallback_into_a_one_element_list(monkeypatch):
    """SECRET_KEY_FALLBACK='old' gives SECRET_KEY_FALLBACKS == ['old']."""
    monkeypatch.setenv("SECRET_KEY_FALLBACK", "old-key")
    assert load_config_py().SECRET_KEY_FALLBACKS == ["old-key"]


def test_config_py_has_no_fallback_when_the_variable_is_unset(monkeypatch):
    """Absent variable: an empty list."""
    monkeypatch.delenv("SECRET_KEY_FALLBACK", raising=False)
    assert load_config_py().SECRET_KEY_FALLBACKS == []


# downgrade never blanks a secret


def test_downgrade_with_an_unknown_key_raises_and_changes_nothing(app):
    """One unreadable value aborts the whole downgrade, readable rows included."""
    store(HIDDEN, "sous la clé par défaut")
    app.config["SECRET_KEY"] = "unrelated-key"
    store("PAYLINE_ACCESS_KEY", "lisible")
    before = snapshot()
    with pytest.raises(Exception):
        run_migration("downgrade")
    assert snapshot() == before


# the default key is public


def warning_text(caplog, capsys) -> str:
    """Everything a migration may have logged or printed."""
    captured = capsys.readouterr()
    logged = " ".join(record.getMessage() for record in caplog.records)
    return f"{logged} {captured.out} {captured.err}"


def test_upgrade_with_the_default_key_warns_and_still_encrypts(app, caplog, capsys):
    """Development keeps working, with one warning about the public key."""
    assert app.config["SECRET_KEY"] == app.config["DEFAULT_SECRET_KEY"]
    store_in_clear(HIDDEN, "à chiffrer")
    with caplog.at_level(logging.WARNING):
        run_migration("upgrade")
    text = warning_text(caplog, capsys)
    assert "SECRET_KEY" in text
    assert "default" in text.lower()
    assert crypto().decrypt(stored_token(HIDDEN), HIDDEN) == "à chiffrer"


def test_upgrade_with_a_custom_key_does_not_warn(app, caplog, capsys):
    """No default-key warning when SECRET_KEY has been set."""
    app.config["SECRET_KEY"] = "a-real-production-key"
    clear_other_hidden_items()
    store_in_clear(HIDDEN, "à chiffrer")
    with caplog.at_level(logging.WARNING):
        run_migration("upgrade")
    assert "default" not in warning_text(caplog, capsys).lower()


# only hidden items are decrypted


def test_non_hidden_item_shaped_like_a_token_is_returned_as_it_is(app):
    """A visible dictionary item with an 'encrypted' key is just data."""
    item = ConfigurationItem.query.filter_by(name=PLAIN).one()
    item.json_content = json.dumps({"encrypted": "not-a-token"})
    db.session.commit()
    assert read(PLAIN) == {"encrypted": "not-a-token"}


def test_startup_sync_decrypts_an_item_that_is_no_longer_hidden(app):
    """An item stored encrypted but not hidden in the YAML is put back in clear."""
    item = ConfigurationItem.query.filter_by(name=PLAIN).one()
    token = crypto().encrypt("était secret", PLAIN)
    item.json_content = json.dumps({"encrypted": token})
    db.session.commit()
    init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert json.loads(raw_json(PLAIN)) == "était secret"
    assert read(PLAIN) == "était secret"


def test_migration_downgrade_ignores_non_hidden_rows(app):
    """A visible row shaped like a token is not touched when going back."""
    clear_other_hidden_items()
    store_in_clear(HIDDEN, "clair")
    item = ConfigurationItem.query.filter_by(name=PLAIN).one()
    shaped = json.dumps({"encrypted": crypto().encrypt("x", PLAIN)})
    item.json_content = shaped
    db.session.commit()
    run_migration("downgrade")
    assert raw_json(PLAIN) == shaped


# hidden items that are not strings


def test_startup_sync_warns_about_a_hidden_item_that_is_not_a_string(app, caplog):
    """It stays in clear, as before, with one warning naming the item."""
    item = ConfigurationItem.query.filter_by(name=HIDDEN).one()
    item.json_content = json.dumps(12345)
    db.session.commit()
    with caplog.at_level(logging.WARNING):
        init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    warnings = [r for r in caplog.records if HIDDEN in r.getMessage()]
    assert len(warnings) == 1
    assert json.loads(raw_json(HIDDEN)) == 12345


# ---------------------------------------- edge cases

OTHER_HIDDEN = "PAYLINE_ACCESS_KEY"


def put_token(name: str, token: str) -> None:
    """Writes ``{"encrypted": token}`` straight into an item's column, as SQL would."""
    item = ConfigurationItem.query.filter_by(name=name).one()
    item.json_content = json.dumps({"encrypted": token})
    db.session.commit()
    Configuration.uncache(name)


# a token is bound to its item


def test_token_decrypts_only_with_its_own_item_name(app):
    """The same token, same key: readable for its name, refused for another."""
    token = crypto().encrypt(SECRETS[0], HIDDEN)
    assert crypto().decrypt(token, HIDDEN) == SECRETS[0]
    with pytest.raises(crypto().DecryptionError):
        crypto().decrypt(token, OTHER_HIDDEN)


def test_key_is_derived_per_item_with_the_name_in_the_hkdf_info(app):
    """Pinned: HKDF-SHA256, info = label + b":" + name (the migration copies it)."""
    # pylint: disable=import-outside-toplevel
    from cryptography.fernet import Fernet
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    app.config["SECRET_KEY"] = "derivation-key"
    token = crypto().encrypt("é", HIDDEN)
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=b"collectives-configuration-secrets-salt",
        info=KEY_LABEL.encode("utf-8") + b":" + HIDDEN.encode("utf-8"),
    ).derive(b"derivation-key")
    fernet = Fernet(base64.urlsafe_b64encode(derived))
    assert fernet.decrypt(token.encode("ascii")).decode("utf-8") == "é"


def test_token_swapped_between_two_hidden_items_reads_empty(app, caplog):
    """The row of Y holding X's token reads "" with a warning naming Y."""
    store(HIDDEN, SECRETS[0])
    store(OTHER_HIDDEN, "payline")
    put_token(OTHER_HIDDEN, stored_token(HIDDEN))
    with caplog.at_level(logging.WARNING):
        assert read(OTHER_HIDDEN) == ""
    warnings = [r for r in caplog.records if OTHER_HIDDEN in r.getMessage()]
    assert len(warnings) == 1
    assert warnings[0].levelno == logging.WARNING
    assert SECRETS[0] not in " ".join(r.getMessage() for r in caplog.records)
    assert read(HIDDEN) == SECRETS[0]


def test_hidden_token_copied_into_a_plain_item_is_not_revealed(app, caplog):
    """Start-up leaves the stored value as it is and warns by the target's name."""
    store(HIDDEN, SECRETS[0])
    put_token(PLAIN, stored_token(HIDDEN))
    before = raw_json(PLAIN)
    with caplog.at_level(logging.WARNING):
        init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert raw_json(PLAIN) == before
    assert SECRETS[0] not in raw_json(PLAIN)
    assert SECRETS[0] not in json.dumps(read(PLAIN), ensure_ascii=False)
    warnings = [
        r
        for r in caplog.records
        if PLAIN in r.getMessage() and r.levelno == logging.WARNING
    ]
    assert len(warnings) >= 1
    assert SECRETS[0] not in " ".join(r.getMessage() for r in caplog.records)


def test_migration_upgrade_encrypts_with_the_item_key(app):
    """The upgrade's token is read by the module for its own name only."""
    clear_other_hidden_items()
    store_in_clear(HIDDEN, "ancien secret é")
    run_migration("upgrade")
    token = stored_token(HIDDEN)
    assert crypto().decrypt(token, HIDDEN) == "ancien secret é"
    with pytest.raises(crypto().DecryptionError):
        crypto().decrypt(token, OTHER_HIDDEN)


def test_migration_downgrade_decrypts_a_module_token_for_its_name(app):
    """A value encrypted by the module for name N is decrypted by the downgrade."""
    clear_other_hidden_items()
    put_token(HIDDEN, crypto().encrypt("lié à son nom", HIDDEN))
    run_migration("downgrade")
    assert json.loads(raw_json(HIDDEN)) == "lié à son nom"


def test_migration_downgrade_refuses_a_swapped_token(app):
    """X's token in Y's row is unreadable: the downgrade raises, nothing changes."""
    store(HIDDEN, SECRETS[0])
    store(OTHER_HIDDEN, "payline")
    put_token(OTHER_HIDDEN, stored_token(HIDDEN))
    before = snapshot()
    with pytest.raises(RuntimeError) as raised:
        run_migration("downgrade")
    assert OTHER_HIDDEN in str(raised.value)
    assert snapshot() == before


# a token that is not encodable text never stops the app

NOT_ENCODABLE = "\ud800"


def test_needs_rotation_of_a_non_encodable_token_is_false(app):
    """A lone surrogate is not a token: nothing to rotate, no exception."""
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    assert crypto().needs_rotation(NOT_ENCODABLE, HIDDEN) is False


def test_rotate_of_a_non_encodable_token_raises_decryption_error(app):
    """Not UnicodeEncodeError: the module's own error."""
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    with pytest.raises(crypto().DecryptionError):
        crypto().rotate(NOT_ENCODABLE, HIDDEN)


def test_startup_with_a_non_encodable_stored_token_succeeds(app, caplog):
    """{"encrypted": "\\ud800"} in a hidden row: start-up runs, the item reads ""."""
    clear_other_hidden_items()
    item = ConfigurationItem.query.filter_by(name=HIDDEN).one()
    item.json_content = json.dumps({"encrypted": NOT_ENCODABLE})
    db.session.commit()
    Configuration.uncache(HIDDEN)
    app.config["SECRET_KEY_FALLBACKS"] = ["old-key"]
    with caplog.at_level(logging.WARNING):
        init.init_config(app=app, force=False, path=TEST_YAML, clean=False)
    assert read(HIDDEN) == ""


# the migration's refusals reach the operator


def migration_errors(caplog, module) -> list:
    """The ERROR records of the migration module's own logger."""
    return [
        r
        for r in caplog.records
        if r.name == module.__name__ and r.levelno == logging.ERROR
    ]


def test_downgrade_refusal_is_logged_at_error_with_the_item_names(app, caplog):
    """Logged by the migration's logger before it raises; the raise stays."""
    store(HIDDEN, "sous la clé par défaut")
    app.config["SECRET_KEY"] = "unrelated-key"
    store(OTHER_HIDDEN, "lisible")
    module = load_migration()
    with caplog.at_level(logging.ERROR):
        with pytest.raises(RuntimeError) as raised:
            run_migration("downgrade")
    errors = migration_errors(caplog, module)
    assert len(errors) >= 1
    text = " ".join(r.getMessage() for r in errors)
    assert HIDDEN in text
    assert OTHER_HIDDEN not in text
    assert "Nothing was changed" in text
    assert HIDDEN in str(raised.value)
    assert "sous la clé" not in caplog.text


@pytest.mark.parametrize("direction", ["upgrade", "downgrade"])
def test_offline_refusal_is_logged_at_error(app, caplog, direction):
    """The --sql refusal is logged at ERROR by the migration's logger, and raised."""
    # pylint: disable=import-outside-toplevel
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    module = load_migration()
    context = MigrationContext.configure(
        dialect_name="sqlite", opts={"as_sql": True, "output_buffer": None}
    )
    with caplog.at_level(logging.ERROR):
        with Operations.context(context):
            with pytest.raises(RuntimeError):
                getattr(module, direction)()
    errors = migration_errors(caplog, module)
    assert len(errors) >= 1
    assert "offline" in " ".join(r.getMessage() for r in errors).lower()


# a failed write in the downgrade never prints a clear value


def test_failed_downgrade_write_never_shows_the_clear_value(app, caplog, monkeypatch):
    """A DB error on the UPDATE becomes a RuntimeError naming the item, from None."""
    # pylint: disable=import-outside-toplevel
    from sqlalchemy.engine import Connection
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.sql.dml import Update

    clear = "TRES-SECRET-à-ne-pas-montrer"
    clear_other_hidden_items()
    store(HIDDEN, clear)
    before = snapshot()
    original_execute = Connection.execute

    def failing_execute(self, statement, *args, **kwargs):
        if isinstance(statement, Update):
            params = statement.compile().params
            raise OperationalError(
                str(statement), params, Exception("Lock wait timeout exceeded")
            )
        return original_execute(self, statement, *args, **kwargs)

    monkeypatch.setattr(Connection, "execute", failing_execute)
    module = load_migration()
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(Exception) as raised:
            run_migration("downgrade")
    monkeypatch.undo()
    err = raised.value
    assert isinstance(err, RuntimeError), f"{type(err).__name__} escaped"
    assert HIDDEN in str(err)
    assert "OperationalError" in str(err)
    assert err.__cause__ is None
    assert err.__suppress_context__ is True
    assert clear not in "".join(traceback.format_exception(err))
    assert clear not in caplog.text
    assert clear not in " ".join(r.getMessage() for r in caplog.records)
    errors = migration_errors(caplog, module)
    assert any(HIDDEN in r.getMessage() for r in errors)
    assert snapshot() == before


# ---------------------------------------- edge cases

# a `flask db` command never re-encrypts behind a downgrade


@pytest.mark.parametrize(
    "sub", ["current", "history", "heads", "downgrade", "upgrade", "stamp"]
)
def test_every_flask_db_subcommand_is_a_migration(monkeypatch, sub):
    """``flask db <sub>``: sys.argv holds "db" after the program name."""
    monkeypatch.setattr(sys, "argv", ["flask", "db", sub])
    assert init.is_running_migration() is True


@pytest.mark.parametrize(
    "argv",
    [
        ["/usr/local/bin/flask", "--app", "collectives:create_app", "db", "current"],
        [
            "/venv/lib/python3.12/site-packages/flask/__main__.py",
            "db",
            "history",
        ],
        ["some-wrapper", "db", "upgrade"],
    ],
    ids=["flask-full-path-with-options", "python-m-flask", "db-upgrade-any-program"],
)
def test_other_forms_of_a_db_command_are_a_migration(monkeypatch, argv):
    """The flask CLI under another path or with options, and "db" with "upgrade"."""
    monkeypatch.setattr(sys, "argv", argv)
    assert init.is_running_migration() is True


@pytest.mark.parametrize(
    "argv",
    [
        ["flask", "run"],
        ["pytest"],
        ["pytest", "-k", "db"],
        ["waitress-serve", "--host", "db", "collectives:create_app"],
    ],
    ids=["flask-run", "pytest", "pytest-k-db", "waitress-host-db"],
)
def test_other_commands_are_not_a_migration(monkeypatch, argv):
    """Only the flask CLI's "db" group is a migration, not a bare "db" value."""
    monkeypatch.setattr(sys, "argv", argv)
    assert init.is_running_migration() is False


def test_pytest_selecting_db_tests_still_populates_the_database(app, monkeypatch):
    """``pytest -k db`` is not a migration: populate_db encrypts a clear value."""
    name = "SMTP_PASSWORD"
    store_in_clear(name, "clair sous pytest")
    monkeypatch.setattr(sys, "argv", ["pytest", "-k", "db"])
    init.populate_db(app)
    assert "clair sous pytest" not in raw_json(name)
    assert list(json.loads(raw_json(name))) == ["encrypted"]
    assert read(name) == "clair sous pytest"


def test_flask_db_current_after_a_downgrade_leaves_values_in_clear(app, monkeypatch):
    """``flask db current`` loads the app: populate_db must not encrypt again."""
    name = "SMTP_PASSWORD"
    store(name, "secret après retour")
    run_migration("downgrade")
    assert json.loads(raw_json(name)) == "secret après retour"
    monkeypatch.setattr(sys, "argv", ["flask", "db", "current"])
    init.populate_db(app)
    assert json.loads(raw_json(name)) == "secret après retour"


# a fallback given as one string is one key for Flask too

FALLBACK_TEXT = "k-old-fallback-key-9f3e"


def make_app(db_file, monkeypatch, **config):
    """A fresh application from ``create_app``, built like the ``app`` fixture.

    ``fileConfig`` is neutralised so that pytest's log capture survives."""
    monkeypatch.setattr(collectives, "fileConfig", lambda *args, **kwargs: None)
    db_uri = os.environ.get("SQLALCHEMY_DATABASE_URI") or f"sqlite:///{db_file}"
    extra_config = {
        "SQLALCHEMY_DATABASE_URI": db_uri,
        "SERVER_NAME": "localhost",
        **config,
    }
    new_app = collectives.create_app(
        "../tests/assets/config.test.py", extra_config=extra_config
    )
    Configuration._cache.clear()  # pylint: disable=protected-access
    return new_app


def fallback_warnings(caplog) -> list[str]:
    """Messages of WARNING or above that name SECRET_KEY_FALLBACKS."""
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelno >= logging.WARNING
        and "SECRET_KEY_FALLBACKS" in record.getMessage()
    ]


@pytest.mark.parametrize("wrap", [str, bytes], ids=["str", "bytes"])
def test_create_app_turns_a_single_text_fallback_into_a_list(
    db_file, monkeypatch, caplog, capsys, wrap
):
    """str or bytes becomes a one-element list, with a warning that hides the key."""
    value = FALLBACK_TEXT.encode() if wrap is bytes else FALLBACK_TEXT
    with caplog.at_level(logging.DEBUG):
        new_app = make_app(db_file, monkeypatch, SECRET_KEY_FALLBACKS=value)
    assert list(new_app.config["SECRET_KEY_FALLBACKS"]) == [value]
    assert isinstance(new_app.config["SECRET_KEY_FALLBACKS"], list)
    assert fallback_warnings(caplog), "no warning names SECRET_KEY_FALLBACKS"
    captured = capsys.readouterr()
    everything = " ".join(r.getMessage() for r in caplog.records)
    everything += f" {captured.out} {captured.err}"
    assert FALLBACK_TEXT not in everything


@pytest.mark.parametrize(
    "value",
    [["old-one", "old-two"], ("old-one", "old-two")],
    ids=["list", "tuple"],
)
def test_create_app_leaves_a_sequence_of_fallbacks_as_is(
    db_file, monkeypatch, caplog, value
):
    """A list or a tuple is kept, with no warning."""
    with caplog.at_level(logging.DEBUG):
        new_app = make_app(db_file, monkeypatch, SECRET_KEY_FALLBACKS=value)
    assert new_app.config["SECRET_KEY_FALLBACKS"] == value
    assert not fallback_warnings(caplog)


@pytest.mark.parametrize("empty", [[], ()], ids=["list", "tuple"])
def test_create_app_keeps_empty_fallbacks_empty(db_file, monkeypatch, empty):
    """No fallback stays no fallback."""
    new_app = make_app(db_file, monkeypatch, SECRET_KEY_FALLBACKS=empty)
    assert not new_app.config["SECRET_KEY_FALLBACKS"]


@pytest.mark.parametrize("empty", ["", b""], ids=["str", "bytes"])
def test_create_app_turns_an_empty_text_fallback_into_no_fallback(
    db_file, monkeypatch, caplog, empty
):
    """An empty str or bytes is no fallback: an empty list, with no warning."""
    with caplog.at_level(logging.DEBUG):
        new_app = make_app(db_file, monkeypatch, SECRET_KEY_FALLBACKS=empty)
    assert new_app.config["SECRET_KEY_FALLBACKS"] == []
    assert isinstance(new_app.config["SECRET_KEY_FALLBACKS"], list)
    assert not fallback_warnings(caplog)


def session_cookie(flask_app, key, data: dict) -> str:
    """A session cookie value signed with ``key`` the way Flask signs it."""
    interface = flask_app.session_interface
    serializer = URLSafeTimedSerializer(
        key,
        salt=interface.salt,
        serializer=interface.serializer,
        signer_kwargs={
            "key_derivation": interface.key_derivation,
            "digest_method": interface.digest_method,
        },
    )
    return serializer.dumps(data)


def opened_session(flask_app, cookie: str):
    """The session Flask loads from a request that carries ``cookie``."""
    name = flask_app.config["SESSION_COOKIE_NAME"]
    with flask_app.test_request_context(headers={"Cookie": f"{name}={cookie}"}):
        return dict(
            flask_app.session_interface.open_session(flask_app, flask.request) or {}
        )


def test_session_signed_with_one_character_of_the_fallback_is_refused(
    db_file, monkeypatch
):
    """A cookie signed with "k" (first character of the key) does not load."""
    new_app = make_app(
        db_file,
        monkeypatch,
        SECRET_KEY="the-current-key",
        SECRET_KEY_FALLBACKS=FALLBACK_TEXT,
    )
    forged = session_cookie(new_app, FALLBACK_TEXT[0], {"forged": "char"})
    assert "forged" not in opened_session(new_app, forged)
    whole = session_cookie(new_app, FALLBACK_TEXT, {"signed": "whole"})
    assert opened_session(new_app, whole).get("signed") == "whole"


@pytest.mark.parametrize("empty", ["", b""], ids=["str", "bytes"])
def test_session_signed_with_the_empty_key_is_refused(db_file, monkeypatch, empty):
    """With an empty fallback, a cookie signed with the empty key does not load."""
    new_app = make_app(
        db_file,
        monkeypatch,
        SECRET_KEY="the-current-key",
        SECRET_KEY_FALLBACKS=empty,
    )
    forged = session_cookie(new_app, empty, {"forged": "empty"})
    assert "forged" not in opened_session(new_app, forged)
    current = session_cookie(new_app, "the-current-key", {"signed": "current"})
    assert opened_session(new_app, current).get("signed") == "current"
