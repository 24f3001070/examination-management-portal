from flask import Flask
 
from config import Config
from app.extensions import db
 
 
def create_app():
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="views/templates",
        static_folder="views/static",
    )
    app.config.from_object(Config)
 
    db.init_app(app)
 
    with app.app_context():
        from app import models
        from app.utils.seed import seed_admin
 
        db.create_all()
        seed_admin(app)
 
    return app