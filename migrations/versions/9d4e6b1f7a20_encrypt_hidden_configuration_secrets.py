"""Encrypt the hidden configuration secrets

Revision ID: 9d4e6b1f7a20
Revises: a3d5f7c9e1b2
Create Date: 2026-10-29 21:30:00.000000

The value of every hidden configuration item (passwords, keys) is replaced by
``{"encrypted": "<Fernet token>"}``. The key is derived from ``SECRET_KEY``
and the item's name (see ``collectives.utils.secrets_crypto``). This migration keeps its own copy of
the derivation, as it must keep working whatever happens to that module.
"""

import base64
import json
import logging

import sqlalchemy as sa
from alembic import op
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app

# revision identifiers, used by Alembic.
revision = "9d4e6b1f7a20"
down_revision = "a3d5f7c9e1b2"
branch_labels = None
depends_on = None

logger = logging.getLogger(__name__)

ENCRYPTED_KEY = "encrypted"
KEY_LABEL = b"collectives-configuration-secrets-v1"
KEY_SALT = b"collectives-configuration-secrets-salt"

config_table = sa.table(
    "config",
    sa.column("id", sa.Integer),
    sa.column("name", sa.Text),
    sa.column("json_content", sa.Text),
    sa.column("hidden", sa.Boolean),
)


def _as_bytes(key):
    """A key as bytes (Flask accepts str and bytes)."""
    return key.encode("utf-8") if isinstance(key, str) else key


def _fallbacks(value):
    """The old keys: none for an empty value, one for a single str or bytes."""
    if not value:
        return []
    if isinstance(value, (str, bytes)):
        return [value]
    return list(value)


def _fernet(secret_key, name):
    """Version 1 derivation: HKDF-SHA256 of the secret key, with the item name in
    the info, as a Fernet key."""
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=KEY_SALT,
        info=KEY_LABEL + b":" + name.encode("utf-8"),
    ).derive(_as_bytes(secret_key))
    return Fernet(base64.urlsafe_b64encode(derived))


def _cipher(name):
    """For the item ``name``: encrypts with SECRET_KEY, decrypts with it then with
    the fallbacks."""
    app_config = current_app.config
    fallbacks = _fallbacks(app_config.get("SECRET_KEY_FALLBACKS"))
    keys = [app_config["SECRET_KEY"], *reversed(fallbacks)]
    return MultiFernet([_fernet(key, name) for key in keys])


def _refuse(message):
    """Logs the message at ERROR, then raises it: Alembic's logging setup hides the
    text of an exception from the operator."""
    logger.error(message)
    raise RuntimeError(message)


def _require_online():
    """The values have to be read from the database: no offline (--sql) mode."""
    if op.get_context().as_sql:
        _refuse(
            "This migration encrypts the stored values: it needs an online "
            "upgrade, not the offline --sql mode."
        )


def _as_text(value):
    """The stored value as text (some drivers return bytes)."""
    return value.decode("utf-8") if isinstance(value, bytes) else value


def _is_encrypted(payload):
    """Is the JSON payload an encrypted value?"""
    return (
        isinstance(payload, dict)
        and list(payload) == [ENCRYPTED_KEY]
        and isinstance(payload[ENCRYPTED_KEY], str)
    )


def upgrade():
    """Encrypts the hidden values still stored in clear."""
    _require_online()
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(
            config_table.c.id, config_table.c.name, config_table.c.json_content
        ).where(config_table.c.hidden.is_(True))
    ).fetchall()
    encrypted = 0
    for row_id, name, stored in rows:
        payload = json.loads(_as_text(stored))
        if not isinstance(payload, str):
            continue
        token = _cipher(name).encrypt(payload.encode("utf-8")).decode("ascii")
        connection.execute(
            config_table.update()
            .where(config_table.c.id == row_id)
            .values(json_content=json.dumps({ENCRYPTED_KEY: token}))
        )
        encrypted += 1

    default_key = current_app.config.get("DEFAULT_SECRET_KEY")
    secret_key = current_app.config["SECRET_KEY"]
    if encrypted and default_key and _as_bytes(secret_key) == _as_bytes(default_key):
        logger.warning(
            "The secrets are encrypted with the default SECRET_KEY, which is public: "
            "to set SECRET_KEY, keep the default key as a fallback for one restart "
            "(SECRET_KEY_FALLBACKS = [DEFAULT_SECRET_KEY]), see the configuration "
            "documentation."
        )


def downgrade():
    """Decrypts the encrypted hidden values.

    Nothing is changed if one value cannot be decrypted with the keys at hand
    (SECRET_KEY and SECRET_KEY_FALLBACKS): a secret is never blanked. A failed
    write is reported by item name and error class only, never with the clear
    value."""
    _require_online()
    connection = op.get_bind()
    rows = connection.execute(
        sa.select(
            config_table.c.id, config_table.c.name, config_table.c.json_content
        ).where(config_table.c.hidden.is_(True))
    ).fetchall()
    clear_values = {}
    unreadable = []
    for row_id, name, stored in rows:
        payload = json.loads(_as_text(stored))
        if not _is_encrypted(payload):
            continue
        try:
            clear_values[row_id] = (
                name,
                _cipher(name)
                .decrypt(payload[ENCRYPTED_KEY].encode("utf-8"))
                .decode("utf-8"),
            )
        except (InvalidToken, UnicodeError):
            unreadable.append(name)
    if unreadable:
        _refuse(
            "Cannot decrypt the configuration item(s) "
            + ", ".join(unreadable)
            + ": give the SECRET_KEY (and SECRET_KEY_FALLBACKS) they were encrypted "
            "with. Nothing was changed."
        )
    for row_id, (name, clear) in clear_values.items():
        try:
            connection.execute(
                config_table.update()
                .where(config_table.c.id == row_id)
                .values(json_content=json.dumps(clear, ensure_ascii=False))
            )
        except sa.exc.SQLAlchemyError as error:
            message = (
                f"Cannot write the configuration item {name} in clear "
                f"({type(error).__name__})."
            )
            logger.error(message)
            raise RuntimeError(message) from None
