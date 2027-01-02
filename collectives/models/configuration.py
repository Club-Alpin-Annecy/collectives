"""Model to store flask config into sql."""

import enum
import json
import logging
from datetime import datetime
from threading import Lock
from typing import List

import yaml
from flask import Config, current_app
from sqlalchemy.sql import func

from collectives.models.globals import db
from collectives.utils import secrets_crypto

logger = logging.getLogger(__name__)

ENCRYPTED_KEY = "encrypted"
""" Only key of the JSON object that stores an encrypted value."""


class ConfigurationTypeEnum(enum.Enum):
    """Enum to list type of configuration item"""

    # pylint: disable=invalid-name
    Integer = 1
    """ An integer will be stored in the attribute ``content`` """

    Float = 2
    """ A float will be stored in the attribute ``content`` """

    Date = 3
    """ A date will be stored in the attribute ``content`` """

    ShortString = 4
    """ A one line string will be stored in the attribute ``content``.
     
    In HMI, it will be modified with a one line input """

    LongString = 5
    """ A multiline string will be stored in the attribute ``content``.
     
    In HMI, it will be modified with a multiline line textarea """

    Array = 6
    """ An array will be stored in the attribute ``content`` as JSON."""

    Dictionnary = 7
    """ A dictionnary will be stored in the attribute ``content`` as JSON."""

    Boolean = 8
    """ A boolean will be stored in the attribute ``content``."""

    File = 9
    """ A file will be stored.
    
    Actual file is stored in local file system, in
    ``collectives/static/uploads/tech``. The ``content`` attribute
    of a ``File`` configuration instance only contains the path,
    relative to the ``uploads`` folder.
    
    Often, default content are not in ``uploads``."""

    SecretFile = 10
    """ A file will be stored, but that should not be exposed in static.

    Actual file is stored in local file system, in
    ``collectives/private_assets``. The ``content`` attribute
    of a ``SecretFile`` configuration instance only contains the path,
    relative to the current working directory of the application.

    Often, default content are not in ``private_assets``."""

    Enum = 11
    """ A string will be stored in the attribute ``content``, restricted to
    choices listed in ``configuration.yaml`` (see :py:func:`get_enum_choices`)."""


def get_enum_choices(name: str) -> List[str]:
    """:param name: Name of the configuration item
    :returns: The valid choices declared for this item in ``configuration.yaml``"""
    with open("collectives/configuration.yaml", "r", encoding="utf-8") as file:
        yaml_content = yaml.safe_load(file.read())
    for config_item in yaml_content.values():
        if name in config_item:
            return config_item[name].get("choices", [])
    return []


# pylint: disable=invalid-name


class Meta(type):
    """Meta Class of Configuration to build __getattr__. Allow
    using Configuration.xxxx"""

    _cache = {}
    _lock: Lock = Lock()

    # pylint: disable=no-value-for-parameter

    def __getattr__(cls, name):
        """Get content of the named configuration item when dot is used.

        Eg Configuration.TEST

        :param string name: Name of the configuration item
        :returns: the configuration item content"""
        return cls.get(name)

    def __getitem__(cls, name):
        """Get content of the named configuration item when brackets are used.

        Eg Configuration['TEST']

        :param string name: Name of the configuration item
        :returns: the configuration item content"""
        return cls.get(name)

    def get(cls, name):
        """Get content of the named configuration item.

        If it exists in cache, it will check age and returns the
        cache if it not too old. Else, the function will retrieve
        it.

        :param string name: Name of the configuration item
        :returns: the configuration item content"""

        with cls._lock:
            cached_entry = cls._cache.get(name)

        if cached_entry:
            age = (datetime.now() - cached_entry["creation"]).total_seconds()
            if age < current_app.config["CONFIGURATION_CACHE_TIME"]:
                return cached_entry["content"]

        item = ConfigurationItem.query.filter_by(name=name).first()
        if item is None:
            raise AttributeError(f"Configuration variable '{name}' does not exist")
        return cls._cache_content(item)

    def _cache_content(cls, item):
        """Caches the content of an item, with a thread safe method.

        :param item: The configuration item
        :returns: its content, read (and decrypted) once"""
        content = item.content
        with cls._lock:
            cls._cache[item.name] = {"creation": datetime.now(), "content": content}
        return content

    def get_item(cls, name):
        """Get the named configuration item.

        It caches its content with a thread safe method.

        :param string name: Name of the configuration item
        :returns: the configuration item"""
        item = ConfigurationItem.query.filter_by(name=name).first()
        if item is not None:
            cls._cache_content(item)
        return item

    def uncache(cls, name):
        """Remove the configuration item from cache.

        :param string name: Name of the configuration item"""

        with cls._lock:
            cls._cache[name] = None


class Configuration(metaclass=Meta):
    """Base configuration class that will be called"""

    pass


class ConfigurationItem(db.Model):
    """Configuration item class. All available configuration items are listed in config.py."""

    __tablename__ = "config"
    """ Name of the table used to store configuration"""

    id = db.Column(db.Integer, primary_key=True)
    """Configuration unique id used as primary key.

    :type: int
    """

    name = db.Column(db.Text(), nullable=False, unique=True, index=True)
    """Name of the configuration item.

    :type: string"""

    json_content = db.Column(db.Text(), nullable=False)
    """Content of the configuration item saved as json.

    :type: string"""

    hidden = db.Column(db.Boolean, nullable=False, default=False)
    """Is this value should be hidden or displayed.

    :type: Boolean"""

    description = db.Column(db.Text(), nullable=False)
    """Description of the item.

    :type: string"""

    folder = db.Column(db.Text(), nullable=False)
    """Configuration folder to sort them.

    :type: string"""

    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), index=True, nullable=True
    )
    """ Primary key of the user editing this configuration

    :type: int"""

    date = db.Column(
        db.DateTime,
        server_default=func.now(),  # pylint: disable=not-callable
    )
    """ Edition date

    :type: datetime"""

    type = db.Column(db.Enum(ConfigurationTypeEnum), nullable=False)
    """ Configuration type. See :py:class:`ConfigurationTypeEnum` """

    def __init__(self, name):
        """Constructor of Configuration.

        :param string name: Configuration item name."""
        self.name = name

    @property
    def is_encrypted(self) -> bool:
        """:returns: True if the stored value is an encrypted token"""
        stored = json.loads(self.json_content)
        return (
            isinstance(stored, dict)
            and list(stored) == [ENCRYPTED_KEY]
            and isinstance(stored[ENCRYPTED_KEY], str)
        )

    @property
    def needs_reentry(self) -> bool:
        """:returns: True if the value is encrypted with a key that is no longer
        known: a technician has to enter it again."""
        if not (self.hidden and self.is_encrypted):
            return False
        try:
            secrets_crypto.decrypt(
                json.loads(self.json_content)[ENCRYPTED_KEY], self.name
            )
        except secrets_crypto.DecryptionError:
            return True
        return False

    def sync_protection(self):
        """Makes the stored value match the ``hidden`` flag. Done at start.

        * A hidden value still in clear is encrypted.
        * A hidden value encrypted under an old key (``SECRET_KEY_FALLBACKS``) is
          encrypted again with the current ``SECRET_KEY``.
        * A value that is no longer hidden but still encrypted is stored in clear
          again, if it can be read.

        Only item names are logged, never values."""
        stored = json.loads(self.json_content)
        if not self.hidden:
            self._reveal(stored)
        elif self.is_encrypted:
            token = stored[ENCRYPTED_KEY]
            if secrets_crypto.needs_rotation(token, self.name):
                self._store({ENCRYPTED_KEY: secrets_crypto.rotate(token, self.name)})
                logger.info(
                    "Configuration item %s encrypted again with the current SECRET_KEY",
                    self.name,
                )
        elif isinstance(stored, str):
            self.content = stored
        else:
            logger.warning(
                "Hidden configuration item %s is not a string: it stays in clear",
                self.name,
            )

    def _reveal(self, stored):
        """Stores in clear a value that is no longer hidden, if it is encrypted.

        :param stored: The decoded stored value"""
        if not self.is_encrypted:
            return
        try:
            self._store(secrets_crypto.decrypt(stored[ENCRYPTED_KEY], self.name))
        except secrets_crypto.DecryptionError:
            logger.warning(
                "Configuration item %s is no longer hidden but cannot be decrypted",
                self.name,
            )

    def _store(self, value):
        """:param value: Value to dump as the stored JSON"""
        self.json_content = json.dumps(value, ensure_ascii=False).encode("utf8")

    @property
    def content(self):
        """:returns: Converted content to right type.

        An encrypted value is decrypted. If it cannot be (``SECRET_KEY`` changed
        without a fallback, damaged token), the content is empty, as for an unset
        secret, and one warning names the item; the value is never logged."""
        content = json.loads(self.json_content)
        if self.hidden and self.is_encrypted:
            try:
                content = secrets_crypto.decrypt(content[ENCRYPTED_KEY], self.name)
            except secrets_crypto.DecryptionError:
                logger.warning(
                    "Configuration item %s cannot be decrypted: SECRET_KEY changed "
                    "or damaged value, it must be entered again",
                    self.name,
                )
                return ""
        if ConfigurationTypeEnum.Date == self.type:
            content = datetime.strptime(content, "%Y/%m/%d %H:%M:%S")
        return content

    @content.setter
    def content(self, content):
        """Set the configuration content by dumping it to json.

        The value of a hidden item (a string, such as a password) is encrypted
        first and stored as ``{"encrypted": "<token>"}``.

        :param object content: new content that will be converted to JSON."""
        if isinstance(content, datetime):
            content = content.strftime("%Y/%m/%d %H:%M:%S")
        if self.type == ConfigurationTypeEnum.Enum:
            choices = get_enum_choices(self.name)
            if choices and content not in choices:
                raise ValueError(
                    f"Invalid value {content!r} for enum configuration item "
                    f"'{self.name}': must be one of {choices}"
                )
        if self.hidden and isinstance(content, str):
            content = {ENCRYPTED_KEY: secrets_crypto.encrypt(content, self.name)}
        self._store(content)


class DBAdaptedFlaskConfig(Config):
    """Flask Config class modified to allow Flask to fetch config
    in hot configuration."""

    def __missing__(self, key: str):
        """:returns: the hot config if the key does not exists in cold config.

        It still raise a KeyError if key does not exist in cold config"""
        try:
            return Configuration.get(key)
        except AttributeError as err:
            raise KeyError(key) from err

    def __init__(self, obj: Config, *args, **kwargs) -> None:
        """Constructor that copies a Flask Config object.

        :param obj: flask  Config to copy"""

        super().__init__(obj.root_path, *args, **kwargs)

        self.update(obj)
