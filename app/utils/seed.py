from flask_security import hash_password

from app.extensions import db
from app.models import Role, User


def seed_admin(app, user_datastore):
    admin = db.session.scalar(
        db.select(User).where(User.roles.any(Role.name == "admin"))
    )
    admin_role = user_datastore.find_or_create_role(
        "admin", description="System administrator"
    )

    if admin is None:
        user_datastore.create_user(
            name=app.config["ADMIN_NAME"],
            email=app.config["ADMIN_EMAIL"],
            password=hash_password(app.config["ADMIN_PASSWORD"]),
            roles=[admin_role],
        )
        db.session.commit()
    elif admin.email != app.config["ADMIN_EMAIL"]:
        email_in_use = db.session.scalar(
            db.select(User.id).where(User.email == app.config["ADMIN_EMAIL"])
        )
        if email_in_use is None:
            admin.email = app.config["ADMIN_EMAIL"]
            db.session.commit()
