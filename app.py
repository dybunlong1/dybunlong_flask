import os
from dotenv import load_dotenv
from flask import Flask
from flask_migrate import Migrate

from extensions import limiter, csrf, cors
from models import db, User
from upload_config import UPLOAD_FOLDER, MAX_CONTENT_LENGTH, ensure_upload_folder
from customer import auth_bp, customer_bp
from customer.product import get_cart_from_cookie, get_wishlist_from_cookie
from admin import dashboard_bp, product_bp, category_bp, user_bp
from api import api_bp

load_dotenv()

migrate = Migrate()


def media_url(filename, default=""):
    if not filename:
        return default or "/static/admin/img/no-profile.png"
    if isinstance(filename, str) and filename.startswith(
        ("http://", "https://", "data:", "/static/", "/")
    ):
        return filename
    return f"/static/admin/uploads/{filename}"


def init_db(app: Flask):
    with app.app_context():
        db.create_all()
        if User.query.count() == 0:
            admin_user = User(
                username="admin",
                email="admin@store.com",
                role="admin",
                phone_number="012345678",
                profile_image="no-profile.png",
            )
            admin_user.set_password("admin123")
            db.session.add(admin_user)
            db.session.commit()


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv(
        "SECRET_KEY", "kroma-dev-secret-key-change-in-production"
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///app.db"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

    ensure_upload_folder(app.config["UPLOAD_FOLDER"])

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)
    csrf.init_app(app)
    cors.init_app(app)

    csrf.exempt(api_bp)

    app.register_blueprint(auth_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(category_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(api_bp)

    app.jinja_env.filters["media_url"] = media_url

    @app.context_processor
    def inject_global_data():
        cart = get_cart_from_cookie()
        wishlist_ids = get_wishlist_from_cookie()
        return {
            "cart_count": sum(cart.values()),
            "wishlist_count": len(wishlist_ids),
            "wishlist_ids": wishlist_ids,
            "media_url": media_url,
        }

    init_db(app)
    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
