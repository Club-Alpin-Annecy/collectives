"""App config file for automated tests"""

TESTING = True
WTF_CSRF_ENABLED = False
BCRYPT_LOG_ROUNDS = 4
# Skip the eager SCSS/cssmin build in create_app (~0.4s per call, and a
# filesystem cache race between pytest-xdist workers). Tests do not need
# compiled assets.
ASSETS_BUILD = False
