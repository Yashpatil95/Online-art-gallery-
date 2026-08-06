import io
from decimal import Decimal
from pathlib import Path

import pytest

from db import db
from models import Cart, Product
from moderation import ModerationDecision, ModerationUnavailable
from tests.conftest import PNG_BYTES, login


def artwork_form(**overrides):
    data = {
        "pro_name": "Moonlight", "category": "Print", "description": "Limited edition",
        "price": "39.99", "stock": "3", "comments": "Signed",
        "image": (io.BytesIO(PNG_BYTES), "moonlight.png"),
    }
    data.update(overrides)
    return data


def test_search_is_case_insensitive_and_checks_description(client):
    assert b"Sunrise" in client.get("/?q=SUNRISE").data
    assert b"Blue Hour" in client.get("/?q=coastal").data


def test_category_filter_and_sorting(client):
    response = client.get("/?category=Painting&sort=price_asc")
    product_grid = response.data.split(b'<div class="product-grid">', 1)[1].split(
        b'</section>', 1
    )[0]
    assert b"Sunrise" in product_grid
    assert b"Blue Hour" not in product_grid
    response = client.get("/?sort=price_desc")
    assert response.data.index(b"Blue Hour") < response.data.index(b"Sunrise")


def test_out_of_stock_products_are_hidden(client):
    response = client.get("/")
    assert b"Sold Work" not in response.data


def test_invalid_sort_falls_back_safely(client):
    response = client.get("/?sort=not-a-real-sort")
    assert response.status_code == 200
    assert b"Sunrise" in response.data


def test_merchant_can_add_artwork_and_file(client, app):
    login(client, "artist")
    response = client.post("/home", data=artwork_form(), content_type="multipart/form-data")
    assert response.status_code == 302
    with app.app_context():
        product = Product.query.filter_by(name="Moonlight").one()
        assert product.price == Decimal("39.99")
        assert product.seller.username == "artist"
        assert (Path(app.config["UPLOAD_FOLDER"]) / product.filename).is_file()


@pytest.mark.parametrize(("field", "value", "message"), [
    ("price", "abc", b"valid numbers"),
    ("price", "0", b"Price must be positive"),
    ("stock", "-1", b"stock cannot be negative"),
    ("pro_name", "", b"Name and category are required"),
])
def test_product_validation_rejects_invalid_values(client, app, field, value, message):
    login(client, "artist")
    response = client.post("/home", data=artwork_form(**{field: value}), content_type="multipart/form-data")
    assert response.status_code == 200
    assert message in response.data
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_upload_rejects_unsupported_extension(client, app):
    login(client, "artist")
    response = client.post("/home", data=artwork_form(image=(io.BytesIO(b"html"), "attack.html")),
                           content_type="multipart/form-data")
    assert b"Upload a JPG, PNG, GIF, or WebP" in response.data
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_upload_size_limit_returns_413(client):
    login(client, "artist")
    response = client.post("/home", data=artwork_form(image=(io.BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "huge.jpg")),
                           content_type="multipart/form-data")
    assert response.status_code == 413


def test_nsfw_artwork_is_rejected_before_save(client, app, monkeypatch):
    app.config["CONTENT_MODERATION_ENABLED"] = True
    monkeypatch.setattr("application.moderate_artwork", lambda *args, **kwargs:
                        ModerationDecision(allowed=False, sexual_score=0.97, reason="sexual_content"))
    login(client, "artist")
    response = client.post("/home", data=artwork_form(), content_type="multipart/form-data")
    assert b"nudity or sexual content" in response.data
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_moderation_outage_fails_closed(client, app, monkeypatch):
    app.config["CONTENT_MODERATION_ENABLED"] = True
    monkeypatch.setattr("application.moderate_artwork", lambda *args, **kwargs:
                        (_ for _ in ()).throw(ModerationUnavailable("offline")))
    login(client, "artist")
    response = client.post("/home", data=artwork_form(), content_type="multipart/form-data")
    assert b"Safety screening is temporarily unavailable" in response.data
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_owner_can_edit_artwork(client, app, ids):
    login(client, "artist")
    response = client.post(f"/edit/{ids['sunrise']}", data={
        "pro_name": "Sunrise Revised", "category": "Oil painting", "description": "Updated",
        "price": "42.50", "stock": "1", "comments": "Signed",
    })
    assert response.status_code == 302
    with app.app_context():
        product = db.session.get(Product, ids["sunrise"])
        assert product.name == "Sunrise Revised"
        assert product.price == Decimal("42.50")


def test_other_merchant_cannot_edit_or_delete_artwork(client, ids):
    login(client, "other")
    assert client.get(f"/edit/{ids['sunrise']}").status_code == 403
    assert client.post(f"/delete/{ids['sunrise']}").status_code == 403


def test_owner_delete_removes_cart_rows(client, app, ids):
    with app.app_context():
        db.session.add(Cart(user_id=ids["buyer"], product_id=ids["sunrise"]))
        db.session.commit()
    login(client, "artist")
    assert client.post(f"/delete/{ids['sunrise']}").status_code == 302
    with app.app_context():
        assert db.session.get(Product, ids["sunrise"]) is None
        assert Cart.query.filter_by(product_id=ids["sunrise"]).count() == 0


def test_disguised_non_image_file_is_rejected(client, app):
    login(client, "artist")
    client.post("/home", data=artwork_form(image=(io.BytesIO(b"not-an-image"), "fake.jpg")),
                content_type="multipart/form-data")
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_image_bytes_must_match_filename_extension(client, app):
    login(client, "artist")
    response = client.post(
        "/home",
        data=artwork_form(image=(io.BytesIO(PNG_BYTES), "mismatch.jpg")),
        content_type="multipart/form-data",
    )
    assert b"Upload a valid JPG, PNG, GIF, or WebP" in response.data
    with app.app_context():
        assert Product.query.filter_by(name="Moonlight").first() is None


def test_edited_listing_text_is_moderated(client, app, ids, monkeypatch):
    app.config["CONTENT_MODERATION_ENABLED"] = True
    monkeypatch.setattr("application.moderate_artwork", lambda *args, **kwargs:
                        ModerationDecision(allowed=False, sexual_score=0.99, reason="sexual_content"))
    login(client, "artist")
    response = client.post(f"/edit/{ids['sunrise']}", data={
        "pro_name": "Sunrise", "category": "Painting", "description": "Disallowed text",
        "price": "25", "stock": "2", "comments": "",
    })
    assert response.status_code == 200
    assert b"was not updated" in response.data
    with app.app_context():
        assert db.session.get(Product, ids["sunrise"]).description == "Warm original"


def test_edit_moderation_receives_all_listing_text(client, app, ids, monkeypatch):
    app.config["CONTENT_MODERATION_ENABLED"] = True
    captured = {}

    def allow_edit(image, title, description, **_kwargs):
        captured.update(image=image, title=title, description=description)
        return ModerationDecision(allowed=True)

    monkeypatch.setattr("application.moderate_artwork", allow_edit)
    login(client, "artist")
    response = client.post(f"/edit/{ids['sunrise']}", data={
        "pro_name": "Sunrise", "category": "Oil painting", "description": "Updated description",
        "price": "25", "stock": "2", "comments": "Updated notes",
    })
    assert response.status_code == 302
    assert captured == {
        "image": None,
        "title": "Sunrise",
        "description": "Category: Oil painting\nDescription: Updated description\nNotes: Updated notes",
    }
