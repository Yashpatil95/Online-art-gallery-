from decimal import Decimal

import pytest

from db import db
from models import Cart, Order, Product
from tests.conftest import login


def test_buyer_cart_increments_but_never_exceeds_stock(client, app, ids):
    login(client, "buyer")
    for _ in range(3):
        client.post(f"/add_to_cart/{ids['sunrise']}")
    with app.app_context():
        item = Cart.query.filter_by(user_id=ids["buyer"], product_id=ids["sunrise"]).one()
        assert item.quantity == 2


def test_cart_total_renders(client, ids):
    login(client, "buyer")
    client.post(f"/add_to_cart/{ids['sunrise']}")
    client.post(f"/add_to_cart/{ids['blue_hour']}")
    response = client.get("/cart")
    assert response.status_code == 200
    assert b"100.00" in response.data


def test_merchant_cannot_add_to_cart(client, ids):
    login(client, "artist")
    assert client.post(f"/add_to_cart/{ids['sunrise']}").status_code == 403


def test_nonexistent_product_returns_404(client):
    login(client, "buyer")
    assert client.post("/add_to_cart/999999").status_code == 404


def test_buyer_can_remove_own_cart_item(client, app, ids):
    with app.app_context():
        item = Cart(user_id=ids["buyer"], product_id=ids["sunrise"])
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    login(client, "buyer")
    assert client.post(f"/remove_from_cart/{item_id}").status_code == 302
    with app.app_context():
        assert db.session.get(Cart, item_id) is None


def test_buyer_cannot_remove_another_users_cart_item(client, app, ids):
    with app.app_context():
        item = Cart(user_id=ids["other_buyer"], product_id=ids["sunrise"])
        db.session.add(item)
        db.session.commit()
        item_id = item.id
    login(client, "buyer")
    assert client.post(f"/remove_from_cart/{item_id}").status_code == 403
    with app.app_context():
        assert db.session.get(Cart, item_id) is not None


def test_empty_cart_cannot_checkout_or_place_order(client, app):
    login(client, "buyer")
    assert client.get("/checkout").status_code == 302
    assert client.post("/place_order", data={"name": "Buyer", "email": "b@example.com", "address": "1 Road"}).status_code == 302
    with app.app_context():
        assert Order.query.count() == 0


@pytest.mark.parametrize("email", ["", "invalid"])
def test_invalid_shipping_details_do_not_create_order(client, app, ids, email):
    login(client, "buyer")
    client.post(f"/add_to_cart/{ids['sunrise']}")
    response = client.post("/place_order", data={"name": "Buyer", "email": email, "address": "1 Road"})
    assert response.status_code == 302
    with app.app_context():
        assert Order.query.count() == 0
        assert Cart.query.filter_by(user_id=ids["buyer"]).count() == 1


@pytest.mark.parametrize(
    "email",
    ["@example.com", "buyer@example", "buyer@-example.com", "buyer@exa_mple.com"],
)
def test_malformed_email_is_rejected(client, app, ids, email):
    login(client, "buyer")
    client.post(f"/add_to_cart/{ids['sunrise']}")
    response = client.post(
        "/place_order",
        data={"name": "Buyer", "email": email, "address": "1 Road"},
    )
    assert response.status_code == 302
    with app.app_context():
        assert Order.query.count() == 0
        assert Cart.query.filter_by(user_id=ids["buyer"]).count() == 1


def test_checkout_persists_snapshot_reduces_stock_and_clears_cart(client, app, ids):
    login(client, "buyer")
    client.post(f"/add_to_cart/{ids['sunrise']}")
    response = client.post("/place_order", data={
        "name": "Billie Buyer", "email": "buyer@EXAMPLE.COM", "address": "1 Art Street"
    })
    assert response.status_code == 200
    with app.app_context():
        order = Order.query.one()
        assert order.total == Decimal("25.00")
        assert order.customer_name == "Billie Buyer"
        assert order.email == "buyer@example.com"
        assert order.items[0].product_name == "Sunrise"
        assert order.items[0].unit_price == Decimal("25.00")
        assert db.session.get(Product, ids["sunrise"]).stock == 1
        assert Cart.query.filter_by(user_id=ids["buyer"]).count() == 0


def test_stock_change_before_checkout_prevents_order(client, app, ids):
    login(client, "buyer")
    client.post(f"/add_to_cart/{ids['sunrise']}")
    with app.app_context():
        db.session.get(Product, ids["sunrise"]).stock = 0
        db.session.commit()
    assert client.post("/place_order", data={
        "name": "Buyer", "email": "buyer@example.com", "address": "1 Road"
    }).status_code == 302
    with app.app_context():
        assert Order.query.count() == 0


def test_order_history_is_isolated_by_buyer(client, app, ids):
    with app.app_context():
        db.session.add(Order(buyer_id=ids["other_buyer"], customer_name="Other", email="other@example.com",
                             shipping_address="2 Road", total=Decimal("10.00")))
        db.session.commit()
    login(client, "buyer")
    response = client.get("/orders")
    assert response.status_code == 200
    assert b"other@example.com" not in response.data


def test_add_to_cart_does_not_open_redirect(client, ids):
    login(client, "buyer")
    response = client.post(f"/add_to_cart/{ids['sunrise']}", headers={"Referer": "https://evil.example/phish"})
    assert response.headers["Location"] == "/"


def test_add_to_cart_preserves_same_origin_referrer(client, ids):
    login(client, "buyer")
    response = client.post(
        f"/add_to_cart/{ids['sunrise']}",
        headers={"Referer": "http://localhost/?category=Painting"},
    )
    assert response.headers["Location"] == "http://localhost/?category=Painting"
