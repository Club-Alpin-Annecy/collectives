"""Module containing the whole `collectives` Flask application

This file is the entry point to build the `collectives` Flask application. It
imports all the submodule and contains the application factory.

Typical usage example::

  import collectives

  collectives.create_app().run(debug=True)
"""

import os
from logging.config import fileConfig

import werkzeug
from flask import Flask, abort, current_app, request
from flask_assets import Bundle, Environment
from flask_login import LoginManager, current_user
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect

from collectives import api, forms, models
from collectives.models import Configuration, DBAdaptedFlaskConfig
from collectives.models.upload import STATIC_SAFE_IMAGES, documents
from collectives.routes import (
    activity_supervison,
    administration,
    auth,
    event,
    payment,
    profile,
    question,
    retex,
    root,
    technician,
)
from collectives.utils import error, extranet, init, jinja, payment_provider, static
from collectives.utils.scheduled_tasks import init_scheduler

csrf = CSRFProtect()


class ReverseProxied:
    """Wrapper around WSGI environ to make Flask aware of actual
    proxy url scheme"""

    def __init__(self, app):
        self.app = app

    def __call__(self, environ, start_response):
        scheme = environ.get("HTTP_X_FORWARDED_PROTO")
        if scheme:
            environ["wsgi.url_scheme"] = scheme
        return self.app(environ, start_response)


def set_security_headers(response):
    """Add defensive HTTP headers to every response.

    HSTS is only sent when the request was made over HTTPS (as seen through the
    reverse proxy), so that plain HTTP development setups are not affected.

    :param response: The response about to be sent.
    :type response: :py:class:`flask.Response`
    :return: The same response, with headers added.
    """
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.is_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    return response


def refuse_private_uploads():
    """Never serve the files of the private upload set.

    Flask-Uploads serves every configured upload set under ``/_uploads/``,
    including the private one (``collectives/private_assets``), whose files
    (e.g. ``SecretFile`` configuration items) are only read by the server.
    """
    if (
        request.endpoint == "_uploads.uploaded_file"
        and (request.view_args or {}).get("setname") == technician.private_upload.name
    ):
        abort(404)


def _served_file_path():
    """Path on disk of the static or uploaded file being requested.

    :return: The absolute path, or None if the request is not for such a file.
    """
    view_args = request.view_args or {}
    if request.endpoint == "static":
        folder = current_app.static_folder
    elif request.endpoint == "_uploads.uploaded_file":
        upload_set = current_app.upload_set_config.get(view_args["setname"])
        if upload_set is None:
            return None
        folder = upload_set.destination
    else:
        return None
    return os.path.abspath(os.path.join(folder, view_args["filename"]))


def _is_in_upload_set(path, upload_set):
    """Whether a file is in the folder of an upload set.

    :param path: Absolute path of the file.
    :type path: string
    :param upload_set: The upload set.
    :type upload_set: :py:class:`flask_uploads.UploadSet`
    :return: True if the file is below the folder of the upload set.
    """
    folder = os.path.abspath(upload_set.config.destination)
    return path.startswith(folder + os.sep)


def restrict_uploaded_files(response):
    """Restrict what browsers may do with uploaded files.

    Uploaded files are served from the site's origin, both by Flask-Uploads
    (``/_uploads/``) and as static files.

    A browser displays some documents itself (e.g. GPX files, served as XML) and
    would run the scripts they contain, so every file of the documents folder other
    than a safe image is sent as an attachment, whatever the URL serving it.

    SVG images uploaded by technicians, such as the club logo, can contain scripts
    too. They are sent with a ``sandbox`` policy, which prevents scripts from
    running when the file is opened on its own, and does not affect its display
    as an image in a page.

    :param response: The response about to be sent.
    :type response: :py:class:`flask.Response`
    :return: The same response, with headers added if needed.
    """
    path = _served_file_path()
    if path is None:
        return response

    if response.mimetype == "image/svg+xml" and _is_in_upload_set(
        path, technician.upload
    ):
        response.headers["Content-Security-Policy"] = "sandbox"

    if not _is_in_upload_set(path, documents):
        return response

    extension = os.path.splitext(path)[1][1:].lower()
    if extension not in STATIC_SAFE_IMAGES:
        response.headers["Content-Disposition"] = "attachment"
    return response


def check_default_secrets(app):
    """Log a critical message if insecure default secrets are still in use.

    With the default ``SECRET_KEY``, anyone can forge a session cookie and
    impersonate any account (including the administrator); with the default
    ``ADMINPWD`` the admin account is trivially accessible. Nothing is logged
    in testing mode.

    :param app: The application being configured.
    :type app: :py:class:`flask.Flask`
    :return: True if a default secret is in use.
    """
    if app.testing:
        return False

    insecure = []
    if app.config.get("SECRET_KEY") == app.config.get("DEFAULT_SECRET_KEY"):
        insecure.append("SECRET_KEY")
    if app.config.get("ADMINPWD") == app.config.get("DEFAULT_ADMINPWD"):
        insecure.append("ADMINPWD")

    for name in insecure:
        app.logger.critical(
            "%s is set to its insecure default value. Set it through the "
            "environment or instance/config.py before exposing this instance.",
            name,
        )
    return bool(insecure)


def create_app(config_filename="config.py", extra_config=None):
    """Flask application factory.

    This is the flask application factory for this project. It loads the
    other submodules used to runs the collectives website. It also creates
    the blueprins and init apps.

    :param config_filename: name of the application config file relative to instance/.
    :type config_filename: string
    :param extra_config: Additionnal configuration not in the config file
    :type extra_config: dict

    :return: A flask application for collectives
    :rtype: :py:class:`flask.Flask`
    """
    app = Flask(__name__, instance_relative_config=True)
    app.wsgi_app = ReverseProxied(app.wsgi_app)

    # Config options - Make sure you created a 'config.py' file.
    app.config.from_object("config")
    app.config.from_pyfile(config_filename, silent=True)
    if extra_config is not None:
        app.config.update(**extra_config)
    # To get one variable, tape app.config['MY_VARIABLE']

    fileConfig(app.config["LOGGING_CONFIGURATION"], disable_existing_loggers=False)
    check_default_secrets(app)

    # Initialize plugins
    models.db.init_app(app)
    auth.login_manager.init_app(app)  # app is a Flask object
    api.marshmallow.init_app(app)
    profile.images.init_app(app)
    extranet.api.init_app(app)
    payment_provider.init_providers()
    static.init_app(app)
    csrf.init_app(app)  # CSRF-protect non FLaskWTF views

    app.context_processor(jinja.helpers_processor)
    app.after_request(set_security_headers)
    app.after_request(restrict_uploaded_files)
    app.before_request(refuse_private_uploads)

    _migrate = Migrate(app, models.db)

    with app.app_context():
        init.populate_db(app)

        app.config = DBAdaptedFlaskConfig(app.config)

        # Initialize asset compilation
        assets = Environment(app)
        # Static URLs are already versioned, see collectives.utils.static
        assets.url_expire = False

        filters = "libsass"
        if app.config.get("DEBUG", False):
            assets.auto_build = True
            assets.debug = True
        else:
            filters = "libsass, cssmin"
            assets.auto_build = False
            assets.debug = False
            assets.cache = True
        scss = Bundle(
            "css/all.scss",
            filters=filters,
            depends=("/static/css/**/*.scss", "**/*.scss", "**/**/*.scss"),
            output="dist/css/all.css",
        )

        assets.register("scss_all", scss)
        if not app.config.get("DEBUG", False):
            # production environment
            scss.build()

        # Register blueprints
        app.register_blueprint(root.blueprint)
        app.register_blueprint(profile.blueprint)
        app.register_blueprint(api.blueprint)
        app.register_blueprint(administration.blueprint)
        app.register_blueprint(auth.blueprint)
        app.register_blueprint(event.blueprint)
        app.register_blueprint(payment.blueprint)
        app.register_blueprint(technician.blueprint)
        app.register_blueprint(activity_supervison.blueprint)
        app.register_blueprint(question.blueprint)
        app.register_blueprint(retex.blueprint)

        # Error handling
        app.register_error_handler(werkzeug.exceptions.NotFound, error.not_found)
        app.register_error_handler(
            werkzeug.exceptions.InternalServerError, error.server_error
        )

        forms.configure_forms(app)
        forms.csrf.init_app(app)

        init_scheduler(app)

        return app


if __name__ == "__main__":
    create_app().run()
