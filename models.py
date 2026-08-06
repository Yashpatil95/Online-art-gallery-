from datetime import datetime, timezone
from decimal import Decimal

from db import db


class User(db.Model):
    usr_id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="buyer", index=True)

    products = db.relationship("Product", back_populates="seller", lazy=True)
    orders = db.relationship("Order", back_populates="buyer", lazy=True)

    def __repr__(self):
        return f"<User {self.username}>"


class Product(db.Model):
    pro_id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(50), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.String(500))
    price = db.Column(db.Numeric(10, 2), nullable=False)
    stock = db.Column(db.Integer, nullable=False, default=1)
    comments = db.Column(db.String(200))
    filename = db.Column(db.String(255), nullable=False, unique=True)
    seller_id = db.Column(db.Integer, db.ForeignKey("user.usr_id"), nullable=False)

    seller = db.relationship("User", back_populates="products")

    def __repr__(self):
        return f"<Product {self.name}>"


class Cart(db.Model):
    __table_args__ = (db.UniqueConstraint("user_id", "product_id", name="uq_cart_product"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.usr_id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.pro_id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    user = db.relationship("User", backref=db.backref("cart_items", lazy=True, cascade="all, delete-orphan"))
    product = db.relationship("Product", backref=db.backref("cart_items", lazy=True, cascade="all, delete-orphan"))

    @property
    def subtotal(self):
        return (self.product.price or Decimal(0)) * self.quantity


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    buyer_id = db.Column(db.Integer, db.ForeignKey("user.usr_id"), nullable=False)
    customer_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    shipping_address = db.Column(db.String(500), nullable=False)
    total = db.Column(db.Numeric(10, 2), nullable=False)
    status = db.Column(db.String(30), nullable=False, default="placed")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    buyer = db.relationship("User", back_populates="orders")
    items = db.relationship("OrderItem", back_populates="order", cascade="all, delete-orphan", lazy=True)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, nullable=False)
    seller_id = db.Column(db.Integer, nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    order = db.relationship("Order", back_populates="items")

    @property
    def subtotal(self):
        return self.unit_price * self.quantity
