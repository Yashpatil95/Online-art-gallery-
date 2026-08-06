import base64
from decimal import Decimal

import pytest
from werkzeug.security import generate_password_hash

from application import app as production_app
from application import create_app
from db import db
from models import Product, User

PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def pytest_sessionfinish(session, exitstatus):
    """Close the module-level application's SQLite connection under Python 3.14."""
    del session, exitstatus
    with production_app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture()
def app(tmp_path):
    test_app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "WTF_CSRF_ENABLED": False,
        "UPLOAD_FOLDER": str(tmp_path),
        "CONTENT_MODERATION_ENABLED": False,
    })
    with test_app.app_context():
        db.drop_all()
        db.create_all()
        artist = User(fullname="Alex Artist", username="artist", role="merchant",
                      password=generate_password_hash("password1"))
        buyer = User(fullname="Billie Buyer", username="buyer", role="buyer",
                     password=generate_password_hash("password1"))
        other_artist = User(fullname="Other Artist", username="other", role="merchant",
                            password=generate_password_hash("password1"))
        other_buyer = User(fullname="Other Buyer", username="otherbuyer", role="buyer",
                           password=generate_password_hash("password1"))
        db.session.add_all([artist, buyer, other_artist, other_buyer])
        db.session.flush()
        db.session.add_all([
            Product(name="Sunrise", category="Painting", description="Warm original",
                    price=Decimal("25.00"), stock=2, filename="sunrise.jpg", seller_id=artist.usr_id,
                    comments="Original · 30 × 40 cm"),
            Product(name="Blue Hour", category="Photography", description="Cool coastal print",
                    price=Decimal("75.00"), stock=4, filename="blue-hour.jpg", seller_id=artist.usr_id),
            Product(name="Sold Work", category="Painting", description="No longer available",
                    price=Decimal("10.00"), stock=0, filename="sold.jpg", seller_id=other_artist.usr_id),
        ])
        db.session.commit()
    yield test_app
    with test_app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def ids(app):
    with app.app_context():
        return {
            "artist": User.query.filter_by(username="artist").one().usr_id,
            "buyer": User.query.filter_by(username="buyer").one().usr_id,
            "other_artist": User.query.filter_by(username="other").one().usr_id,
            "other_buyer": User.query.filter_by(username="otherbuyer").one().usr_id,
            "sunrise": Product.query.filter_by(name="Sunrise").one().pro_id,
            "blue_hour": Product.query.filter_by(name="Blue Hour").one().pro_id,
            "sold": Product.query.filter_by(name="Sold Work").one().pro_id,
        }


def login(client, username, endpoint=None, password="password1"):
    endpoint = endpoint or ("/user_login" if "buyer" in username else "/login")
    return client.post(endpoint, data={"username": username, "password": password})
