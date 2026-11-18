import os


basedir = os.path.abspath(os.path.dirname(__file__))


class Config:
    DEBUG = False
    SQLITE_DB_DIR = None
    SQLALCHEMY_DATABASE_URI = None
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class LocalDevelopmentConfig(Config):
    SQLITE_DB_DIR = os.path.join(basedir, "instance")
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(
        SQLITE_DB_DIR, "testdb.sqlite3"
    )
    DEBUG = True
    SECRET_KEY = os.environ.get("SECRET_KEY", "emp-local-development-secret")
    SECURITY_PASSWORD_HASH = os.environ.get("SECURITY_PASSWORD_HASH", "bcrypt")
    SECURITY_PASSWORD_SALT = os.environ.get(
        "SECURITY_PASSWORD_SALT", "emp-local-development-password-salt"
    )
    SECURITY_LOGIN_USER_TEMPLATE = "auth/login.html"
    SECURITY_REGISTERABLE = False
    SECURITY_USE_REGISTER_V2 = True
    SECURITY_SEND_REGISTER_EMAIL = False
    SECURITY_POST_LOGIN_VIEW = "post_login_redirect"
    SECURITY_POST_LOGOUT_VIEW = "security.login"
    ADMIN_NAME = os.environ.get("ADMIN_NAME", "Administrator")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
