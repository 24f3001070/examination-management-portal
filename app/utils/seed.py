from app.extensions import db
from app.models import User


def seed_admin(app):
    if User.query.filter_by(role="admin").first() is None:
        admin = User(
            name=app.config["ADMIN_NAME"],
            email=app.config["ADMIN_EMAIL"],
            role="admin",
        )
        admin.set_password(app.config["ADMIN_PASSWORD"])
        db.session.add(admin)
        db.session.commit()