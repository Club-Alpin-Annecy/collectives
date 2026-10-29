.. _configuration:

Application configuration
=======================================

Configuration is achieved bu two means:

* `Cold configuration`_, using local file.
* `Hot configuration`_, in HMI 


Cold configuration
--------------------

It contains basic and highly technical data. It is meant to be tweaked 
by a technician and requires a full reboot to be taken into account.

Default configuration is in `config.py`. Override paramteters should be in `instance/config.py`.

Most configuration variables can be set using eponym environment variables.

Cold configuration description
.................................

.. automodule:: config
    :members:

Hot configuration
--------------------

This configuration contains less technical data, such as login credentials
to external third parties (extranet, SMTP), appereance, and naming. It is
saved in database.

Default configuration is stored in `collectives/configuration.yaml`.

Configuration is modified on '/technician/configuration' by a technician or 
an administrator.

Encrypted secrets
..........................

The items marked ``hidden: true`` in `collectives/configuration.yaml` (passwords
and keys such as ``SMTP_PASSWORD`` or ``DKIM_KEY``) are encrypted before they are
written to the database, and decrypted when the application reads them. A copy of
the database alone (dump, backup) therefore does not give these secrets away. In
the table, such an item is stored as ``{"encrypted": "<token>"}``.

The encryption key is derived from :py:attr:`config.SECRET_KEY`, which is not in
the database, and from the name of the item: a value copied into the row of another
item cannot be read there. This has consequences:

* In production, ``SECRET_KEY`` **must be set** (see :doc:`docker`) and
  **kept**: with the default, public key, the encryption protects nothing.
* A site that has already run this version with the default key has its secrets
  encrypted with that key. To set ``SECRET_KEY`` then, follow the rotation below
  with the default key as the old key: in ``instance/config.py``, write
  ``from config import DEFAULT_SECRET_KEY`` and
  ``SECRET_KEY_FALLBACKS = [DEFAULT_SECRET_KEY]`` (the default key holds quotes
  and a carriage return, which are hard to pass in an environment variable).
* If ``SECRET_KEY`` is lost or changed without the steps below, the encrypted
  values cannot be read. The application still starts: the secrets read as empty,
  a warning names each item in the logs, and the technician page tells that the
  value must be entered again.
* Values still in clear (existing installations, or an item that becomes
  ``hidden``) are encrypted by the database migration, and at the next start of
  the application.

To rotate ``SECRET_KEY``:

#. Put the old key in :py:attr:`config.SECRET_KEY_FALLBACKS` (with Docker, set the
   environment variable ``SECRET_KEY_FALLBACK`` to the old key) and set the new
   ``SECRET_KEY``. The old values stay readable.
#. Restart the application once. At start, it encrypts again with the new key every
   hidden value that only the old key could read, and logs the name of each item.
#. Check the start-up log: for each hidden secret there must be an "encrypted again
   with the current SECRET_KEY" line, no "cannot be decrypted" warning, and no
   database error or "db is not available" warning after it. A start
   that could not reach the database skips the rotation, and removing the old key
   then would make the secrets unreadable.
#. Remove the old key from the fallbacks (and unset ``SECRET_KEY_FALLBACK``) as
   soon as the check of step 3 is done: while the old key is a fallback, Flask also
   still accepts the session cookies signed with it.

Do not remove the old key before the restart of step 2: the values would become
unreadable.

When going back with ``flask db downgrade``, the migration decrypts the values with
``SECRET_KEY`` and its fallbacks, and stops without changing anything if one value
cannot be read. To go back, run the downgrade, then start only the old code. The
other ``flask db`` commands (``current``, ``history``...) do not write to the
configuration, but any other start of the new code on the downgraded database (the
web server, ``flask shell``...) encrypts the values again, and the old code cannot
read them. To fix it, with the new code, run ``flask db upgrade`` then
``flask db downgrade a3d5f7c9e1b2`` (the revision before this migration).

Files stored as ``SecretFile`` are not encrypted by this mechanism.

Hot configuration types
..........................

See :py:class:`collectives.models.configuration.ConfigurationTypeEnum`

