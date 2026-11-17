import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me")
    SQLALCHEMY_DATABASE_URI = "sqlite:///emp.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    ADMIN_NAME = "Administrator"
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@emp.local")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")