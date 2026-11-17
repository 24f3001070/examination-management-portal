from flask_security import hash_password

from app.extensions import db
from app.models import Role, User


def seed_admin(app, user_datastore):
    admin = User.query.filter(User.roles.any(Role.name == "admin")).first()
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
        email_in_use = User.query.filter_by(email=app.config["ADMIN_EMAIL"]).first()
        if email_in_use is None:
            admin.email = app.config["ADMIN_EMAIL"]
            db.session.commit()
