from werkzeug.security import check_password_hash

from db import db
from models import User
from tests.conftest import login


def test_public_pages_render(client):
    for path in ("/", "/user", "/login", "/signup", "/user_login", "/user_signup"):
        response = client.get(path)
        assert response.status_code == 200
        assert b"House of Arts" in response.data


def test_buyer_registration_normalizes_username_and_hashes_password(client, app):
    response = client.post("/user_signup", data={
        "fullname": "  Casey Collector  ", "username": "  NewBuyer  ",
        "password": "long-password", "repassword": "long-password",
    })
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/user_login")
    with app.app_context():
        user = User.query.filter_by(username="newbuyer").one()
        assert user.fullname == "Casey Collector"
        assert user.role == "buyer"
        assert user.password != "long-password"
        assert check_password_hash(user.password, "long-password")


def test_merchant_registration_sets_role(client, app):
    response = client.post("/signup", data={
        "fullname": "New Artist", "username": "NewArtist",
        "password": "long-password", "repassword": "long-password",
    })
    assert response.status_code == 302
    with app.app_context():
        assert User.query.filter_by(username="newartist").one().role == "merchant"


def test_registration_rejects_short_password(client, app):
    response = client.post("/user_signup", data={
        "fullname": "Short Password", "username": "shorty", "password": "short", "repassword": "short",
    })
    assert response.status_code == 200
    assert b"at least 8 characters" in response.data
    with app.app_context():
        assert User.query.filter_by(username="shorty").first() is None


def test_registration_rejects_password_mismatch(client, app):
    response = client.post("/signup", data={
        "fullname": "Mismatch", "username": "mismatch",
        "password": "password-one", "repassword": "password-two",
    })
    assert b"Passwords do not match" in response.data
    with app.app_context():
        assert User.query.filter_by(username="mismatch").first() is None


def test_registration_rejects_duplicate_username_without_breaking_session(client, app):
    response = client.post("/user_signup", data={
        "fullname": "Duplicate", "username": "artist",
        "password": "password2", "repassword": "password2",
    })
    assert response.status_code == 200
    assert b"already in use" in response.data
    with app.app_context():
        assert User.query.filter_by(username="artist").count() == 1
        db.session.execute(db.select(User)).all()


def test_login_is_role_specific(client):
    assert login(client, "buyer", endpoint="/login").status_code == 200
    assert login(client, "artist", endpoint="/user_login").status_code == 200
    assert login(client, "buyer").status_code == 302


def test_login_rejects_wrong_password(client):
    response = login(client, "buyer", password="wrong-password")
    assert response.status_code == 200
    assert b"Invalid username or password" in response.data


def test_logout_is_post_only_and_clears_session(client):
    login(client, "buyer")
    assert client.get("/logout").status_code == 405
    assert client.post("/logout").status_code == 302
    assert client.get("/cart").status_code == 302


def test_protected_routes_require_authentication(client, ids):
    for path in ("/home", "/cart", "/checkout", "/orders", f"/edit/{ids['sunrise']}"):
        response = client.get(path)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/user_login")


def test_roles_cannot_cross_privileged_surfaces(client, ids):
    login(client, "buyer")
    assert client.get("/home").status_code == 403
    assert client.post(f"/delete/{ids['sunrise']}").status_code == 403
    client.post("/logout")
    login(client, "artist")
    assert client.get("/cart").status_code == 403
    assert client.get("/orders").status_code == 403


def test_csrf_rejects_unprotected_post(tmp_path):
    from application import create_app

    csrf_app = create_app({
        "TESTING": True, "SECRET_KEY": "csrf-secret",
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "UPLOAD_FOLDER": str(tmp_path), "WTF_CSRF_ENABLED": True,
    })
    response = csrf_app.test_client().post("/logout")
    assert response.status_code == 400
