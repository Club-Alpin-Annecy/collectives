"""Authenticated encryption of the secrets kept in the database.

The key is derived from the application's ``SECRET_KEY`` (never stored in the
database), so a copy of the database alone does not give the secrets away.
During a key rotation, the previous keys listed in ``SECRET_KEY_FALLBACKS`` are
still accepted to decrypt; encryption always uses the current ``SECRET_KEY``.
Each configuration item has its own key (its name is part of the derivation), so a
token copied into the row of another item cannot be read there.
"""

import base64

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app

KEY_LABEL = b"collectives-configuration-secrets-v1"
""" Context string of the key derivation. Changing it makes every stored
secret unreadable: a new scheme needs a new label and a migration."""

KEY_SALT = b"collectives-configuration-secrets-salt"
""" Fixed salt of the key derivation (``SECRET_KEY`` is high entropy)."""

KEY_LENGTH = 32
""" Length in bytes of the derived key, as Fernet requires."""


class DecryptionError(Exception):
    """The token cannot be read with any known key, or is corrupt."""


def as_bytes(key: str | bytes) -> bytes:
    """:param key: A key, as Flask accepts it
    :returns: The key as bytes (only a ``str`` is encoded)"""
    return key.encode("utf-8") if isinstance(key, str) else key


def fallback_keys(value) -> list:
    """:param value: The ``SECRET_KEY_FALLBACKS`` setting
    :returns: The list of old keys: nothing for ``None`` or an empty value, one key
        for a single ``str`` or ``bytes``, the items of a list or a tuple"""
    if not value:
        return []
    if isinstance(value, (str, bytes)):
        return [value]
    return list(value)


def _fernet(secret_key: str | bytes, name: str) -> Fernet:
    """:param secret_key: A ``SECRET_KEY`` value
    :param name: The name of the configuration item
    :returns: The Fernet cipher whose key is derived from both"""
    derived = HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_LENGTH,
        salt=KEY_SALT,
        info=KEY_LABEL + b":" + name.encode("utf-8"),
    ).derive(as_bytes(secret_key))
    return Fernet(base64.urlsafe_b64encode(derived))


def _current(name: str) -> Fernet:
    """:param name: The name of the configuration item
    :returns: The cipher of the current ``SECRET_KEY`` for this item"""
    return _fernet(current_app.config["SECRET_KEY"], name)


def _cipher(name: str) -> MultiFernet:
    """:param name: The name of the configuration item
    :returns: A cipher for this item, encrypting with ``SECRET_KEY`` and decrypting
        with it, then with ``SECRET_KEY_FALLBACKS`` from the newest (last) to the
        oldest."""
    config = current_app.config
    fallbacks = fallback_keys(config.get("SECRET_KEY_FALLBACKS"))
    keys = [config["SECRET_KEY"], *reversed(fallbacks)]
    return MultiFernet([_fernet(key, name) for key in keys])


def encrypt(text: str, name: str) -> str:
    """:param text: The clear text
    :param name: The name of the configuration item that will store the token
    :returns: The encrypted token, as text, made with the current ``SECRET_KEY``"""
    return _cipher(name).encrypt(text.encode("utf-8")).decode("ascii")


def decrypt(token: str, name: str) -> str:
    """:param token: A token made by :py:func:`encrypt`
    :param name: The name of the configuration item that stores the token
    :returns: The clear text
    :raises DecryptionError: If no known key fits (the token of another item
        included), or the token is corrupt"""
    try:
        return _cipher(name).decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, UnicodeError) as error:
        raise DecryptionError("Cannot decrypt the token") from error


def needs_rotation(token: str, name: str) -> bool:
    """:param token: A token made by :py:func:`encrypt`
    :param name: The name of the configuration item that stores the token
    :returns: True if only a fallback key reads it, so it should be re-encrypted
        with the current ``SECRET_KEY`` before that fallback is dropped; False
        also for a token that is not text encodable in UTF-8"""
    try:
        data = token.encode("utf-8")
    except UnicodeError:
        return False
    try:
        _current(name).decrypt(data)
        return False
    except InvalidToken:
        pass
    try:
        _cipher(name).decrypt(data)
    except InvalidToken:
        return False
    return True


def rotate(token: str, name: str) -> str:
    """:param token: A token readable with any known key
    :param name: The name of the configuration item that stores the token
    :returns: The same text, encrypted again with the current ``SECRET_KEY``
    :raises DecryptionError: If no known key fits, or the token is corrupt"""
    try:
        return _cipher(name).rotate(token.encode("utf-8")).decode("ascii")
    except (InvalidToken, UnicodeError) as error:
        raise DecryptionError("Cannot decrypt the token") from error
