How To
=============
This document is meant to help new comers to the project to handle it

I want to suggest a modification
------------------------------------
Please submit a Pull Request on our project on `github <https://github.com/Club-Alpin-Annecy/collectives>`_ .

We are using standard github PR process. This
`link <https://opensource.com/article/19/7/create-pull-request-github>`_
will help you to follow it.

Please READ the CODING file before creating the PR.
In particular:

#. Format Python files using `ruff format`. `ruff` is available as a formatter in some IDEs, or can be run manually from the repo root as ``uvx ruff format``
#. Check Python files for errors using `ruff check`, ``uvx ruff check`` or your IDE. Note that many errors can be fixed automatically using ``uvx ruff check --fix``. 
#. Make sure you are documenting your classes, methods and functions.
#. If you changed ``frontend/``, run ``npm --prefix frontend run lint``, ``npm --prefix frontend run test`` and ``npm --prefix frontend run build`` (see below).

I want to install it on my computer to develop it
------------------------------------------------------
Regular method with VS Code
............................
For Windows, Linux and probably Mac:

#. Please install `git`, `VS Code` and `uv <https://docs.astral.sh/uv/>`_.
#. Create an empty folder somewhere on your computer. The folder will be the workspace.
#. Open VSCode. 
#. In Extension (Ctrl+Shift+X), install `Python` module. Other recommended modules are `Ruff` and `SQLite`.
#. Click on  `Clone git repository`. Select `Clone from github`. Sign into Github. 
#. Clone "Club-Alpin-Annecy/collectives" or your personnal fork.
#. When asked, open the cloned repository
#. Open terminal (Ctrl+shift+ù)
#. Execute ``uv sync`` 
#. In VSCode run `Select interpreter` and choose `./.venv/bin/python` (Recommended)
#. Run ``uv run flask --app collectives:create_app db upgrade`` to populate the local database.
#. Start debugging (F5)
#. On MacOS, the port 5000 may already be used by Apple Airplay Receiver. Deactivate it in your parameters (Airport & Handoff tab).
#. Open your browser to `http://localhost:5000 <http://localhost:5000>`_

I want to work on the frontend (React islands)
------------------------------------------------------
Most pages are server-rendered Jinja templates and need no JavaScript tooling.
Interactive pages are progressively moved to *React islands*: a small React
application mounted inside a Jinja page. The event list on the homepage is the
first one. Everything lives in ``frontend/`` and is built with
`Vite <https://vite.dev/>`_, in TypeScript, with `PrimeReact <https://primereact.org/>`_ components.

You only need Node.js (see ``.node-version``) when you touch ``frontend/``. Working
on Python, Jinja or the other pages does not require it.

#. Install the dependencies once: ``npm --prefix frontend install``
#. Start Flask and Vite together: ``uv run run.py --vite``. Vite serves the
   frontend with hot reload on port 5173, and Flask detects it automatically.
   You can also run ``npm --prefix frontend run dev`` next to ``./tasks.py start``.
#. Without the Vite server, Flask serves the production build. Create it with
   ``npm --prefix frontend run build``.

How it fits together:

- A template mounts an island with ``{{ react_island("EventList", props=event_list_props) }}``.
  Flask gives the data (the ``props``) as JSON: there is no second server and no
  separate login, since the page, the session and the CSRF token are Flask's.
- The island fetches further data from the usual JSON API (``collectives/api/``).
- Islands are registered in ``frontend/src/islands/registry.ts`` and loaded
  only on the pages that mount them.
- ``collectives/utils/vite.py`` is the only link between Flask and Vite.

To add an island:

#. Create ``frontend/src/islands/MyIsland/MyIsland.tsx`` with a default exported component.
#. Register it in ``frontend/src/islands/registry.ts``.
#. Mount it in a template with ``react_island("MyIsland", props=...)``.
#. Add a test next to it (``MyIsland.test.tsx``, run with Vitest).

Before opening a pull request that touches ``frontend/``, run:

- ``npm --prefix frontend run lint`` (``npm --prefix frontend run format`` fixes most issues)
- ``npm --prefix frontend run test``
- ``npm --prefix frontend run build``

See rules ``FE1`` to ``FE3`` in the CODING file. Check the page at phone width too (``UI2``).

I want to generate the documentation
--------------------------------------
For windows:

Install pip ``Sphinx``, then

.. code-block:: bash

    cd doc
    ./make_html.bat

For Linux and Mac:

.. code-block:: bash

    cd doc
    uv run make html

I want to file a bug
---------------------
Bugs can be opened on the github issue system: 
`https://github.com/Club-Alpin-Annecy/collectives/issues <https://github.com/Club-Alpin-Annecy/collectives/issues>`_

Fixes are very welcomed since we cannot treat bugs very quickly.

I want to talk with the developper team
----------------------------------------
The CAF Annecy has a Slack where collectives development is discussed.
Please contact digital@cafannecy.fr for access.