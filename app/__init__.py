import os
from flask import Flask, render_template
from flask_security import SQLAlchemySessionUserDatastore, Security
from app.extensions import db
from config import LocalDevelopmentConfig
from app.models import Role, User
from app.utils.seed import seed_admin


def create_app():
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="views/templates",
        static_folder="views/static",
    )

    if os.getenv("ENV", "development") == "production":
        app.logger.info("No production configuration is set up.")
        raise RuntimeError("No production configuration is set up.")

    app.logger.info("Starting local development.")
    app.config.from_object(LocalDevelopmentConfig)
    os.makedirs(app.config["SQLITE_DB_DIR"], exist_ok=True)

    db.init_app(app)

    with app.app_context():
        

        user_datastore = SQLAlchemySessionUserDatastore(db.session, User, Role)
        Security(app, user_datastore)
        db.create_all()
        seed_admin(app, user_datastore)

    @app.get("/")
    def home():
        return render_template("base.html")

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404

    return app
