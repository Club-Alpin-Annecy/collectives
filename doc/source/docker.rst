Docker
========

The docker produces by the ``Dockerfile`` file is meant to be used in production. 
It uses waitress to serve requests.

.. note::

    A DB update is automatically done before docker start, by the ``entrypoint.sh``
    script.

DockerHub
---------

Offical docker of collectives are distributed on `DockerHub cafannecy repository <https://hub.docker.com/repository/docker/cafannecy/collectives>`_ .

Versions are linked to those on github.

Upload are done by Github during release creation by the Github Action ``Publish Docker image``. 

Use cafannecy/collectives docker
---------------------------------

Mounts
..........

Those mounts are recommended since they contains app generated data that should be kept.

* ``/app/collectives/static/uploads`` contains user uploads
* ``/app/collectives/private_assets`` contains data that should not be exposed by ``static`` blueprint.

With a single persistent volume (for instance on `once <https://github.com/basecamp/once>`_),
set ``STORAGE_DIR`` to its mount point: uploads, private assets and, unless
:py:attr:`config.SQLALCHEMY_DATABASE_URI` is set, a SQLite database are kept there.

Application configuration
...........................
Cold Configuration is to be done through environment variables. Look for configuration that can be set
by environment variables in :ref:`configuration` .

.. warning::

    For security reasons, these configurations should be configured:

    * :py:attr:`config.SECRET_KEY` : Default key is public and should not be trusted in the wild. It also encrypts the hidden hot configuration secrets in the database, so keep it: see :ref:`configuration`. To change it, set the environment variable ``SECRET_KEY_FALLBACK`` to the old key for one restart.
    * :py:attr:`config.ADMINPWD` : Default password is public and should not be trusted in the wild.

.. warning::

    :py:attr:`config.SQLALCHEMY_DATABASE_URI` should be set to avoid loss of data.

Waitress configuration
...........................

Waitress listens on port 5000, or on ``PORT`` if set. ``/up`` answers ``OK`` when the
application and its database are up, for health checks.

Additionnal parameter for waitress (wsgi engine) can be set using ``WAITRESS_OPTS``.
See `waitress-serve manual <https://docs.pylonsproject.org/projects/waitress/en/stable/runner.html#invocation>`_ .

Database migration
...........................

On startup, the container applies database migrations (``flask db upgrade``). If the
migration fails, the container stops. Set ``FORCE_START_ON_MIGRATION_FAILURE=1`` to start
the server anyway.

.. warning::

    Starting with a failed migration may leave the database schema out of date and cause
    runtime errors. Only use this option for troubleshooting.

Build cafannecy/collectives docker
-----------------------------------

On a machine with `docker <https://docs.docker.com/get-docker/>`_, perform these steps to build
the version ``vX.X``:

.. code-block::
    
    docker build -t cafannecy/collectives:vX.X https://github.com/Club-Alpin-Annecy/collectives.git#vX.X

Then, it can be published by:

.. code-block::
    
    docker login # if required
    docker push cafannecy/collectives:vx4

