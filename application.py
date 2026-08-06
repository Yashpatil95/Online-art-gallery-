import logging
import os
import re
import uuid
import warnings
from decimal import Decimal, InvalidOperation
from email.errors import HeaderParseError
from email.headerregistry import Address
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFProtect
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from db import db, db_init
from helpers import load_current_user, role_required
from models import Cart, Order, OrderItem, Product, User
from moderation import ModerationUnavailable, moderate_artwork

load_dotenv()
csrf = CSRFProtect()
logger = logging.getLogger(__name__)
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
IMAGE_FORMATS_BY_EXTENSION = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".gif": "GIF",
    ".webp": "WEBP",
}
MAX_IMAGE_PIXELS = 40_000_000
DOMAIN_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$", re.IGNORECASE)


def normalized_email(value):
    """Return a normalized address, or None when its syntax is unsuitable."""
    value = value.strip()
    if not value or len(value) > 255:
        return None
    try:
        address = Address(addr_spec=value)
        domain = address.domain.encode("idna").decode("ascii").lower()
    except (HeaderParseError, UnicodeError, ValueError):
        return None
    username = address.username
    labels = domain.split(".")
    if (
        not username
        or len(username) > 64
        or len(domain) > 253
        or len(labels) < 2
        or any(not DOMAIN_LABEL_PATTERN.fullmatch(label) for label in labels)
    ):
        return None
    return f"{username}@{domain}"


def safe_redirect_target(target, host_url):
    """Allow only HTTP(S) redirects that resolve to the current origin."""
    if not target:
        return None
    reference = urlsplit(host_url)
    candidate = urlsplit(urljoin(host_url, target))
    if candidate.scheme != reference.scheme or candidate.netloc != reference.netloc:
        return None
    return target


def validate_image_upload(image, extension):
    """Decode an upload and ensure its bytes match its allowed extension."""
    try:
        image.stream.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(image.stream) as candidate:
                if candidate.format != IMAGE_FORMATS_BY_EXTENSION[extension]:
                    raise ValueError("Image format does not match its filename.")
                width, height = candidate.size
                if width <= 0 or height <= 0 or width * height > MAX_IMAGE_PIXELS:
                    raise ValueError("Image dimensions are invalid or too large.")
                candidate.verify()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        KeyError,
        OSError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        raise ValueError("Upload a valid JPG, PNG, GIF, or WebP image.") from error
    finally:
        image.stream.seek(0)


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=os.getenv("SQLALCHEMY_DATABASE_URI", "sqlite:///items.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        UPLOAD_FOLDER=str(Path(app.root_path) / "static" / "images"),
        CONTENT_MODERATION_ENABLED=os.getenv("CONTENT_MODERATION_ENABLED", "true").lower() == "true",
        NSFW_SEXUAL_SCORE_THRESHOLD=float(os.getenv("NSFW_SEXUAL_SCORE_THRESHOLD", "0.25")),
    )
    if test_config:
        app.config.update(test_config)

    db_init(app)
    csrf.init_app(app)
    app.before_request(load_current_user)
    register_routes(app)
    return app


def register_routes(app):
    @app.context_processor
    def template_context():
        cart_count = 0
        if g.get("user") and g.user.role == "buyer":
            cart_count = db.session.query(func.coalesce(func.sum(Cart.quantity), 0)).filter_by(user_id=g.user.usr_id).scalar()
        return {"current_user": g.get("user"), "cart_count": cart_count}

    def register_user(role, login_endpoint):
        fullname = request.form.get("fullname", "").strip()
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if not fullname or not username or len(password) < 8:
            flash("Enter a name and username, and use a password of at least 8 characters.", "error")
            return None
        if password != request.form.get("repassword"):
            flash("Passwords do not match.", "error")
            return None
        try:
            db.session.add(User(fullname=fullname, username=username, password=generate_password_hash(password), role=role))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("That username is already in use.", "error")
            return None
        flash("Account created. You can now sign in.", "success")
        return redirect(url_for(login_endpoint))

    def authenticate(role, success_endpoint):
        username = request.form.get("username", "").strip().lower()
        user = User.query.filter_by(username=username, role=role).first()
        if user is None or not check_password_hash(user.password, request.form.get("password", "")):
            flash("Invalid username or password for this account type.", "error")
            return None
        session.clear()
        session["user_id"] = user.usr_id
        flash("Welcome back!", "success")
        return redirect(url_for(success_endpoint))

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if request.method == "POST":
            result = register_user("merchant", "login")
            if result:
                return result
        return render_template("signup.html")

    @app.route("/user_signup", methods=["GET", "POST"])
    def user_signup():
        if request.method == "POST":
            result = register_user("buyer", "user_login")
            if result:
                return result
        return render_template("user_signup.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            result = authenticate("merchant", "home")
            if result:
                return result
        return render_template("login.html")

    @app.route("/user_login", methods=["GET", "POST"])
    def user_login():
        if request.method == "POST":
            result = authenticate("buyer", "index")
            if result:
                return result
        return render_template("user_login.html")

    @app.route("/user")
    def user():
        return render_template("user.html")

    @app.route("/logout", methods=["POST"])
    def logout():
        session.clear()
        flash("You have been signed out.", "success")
        return redirect(url_for("index"))

    @app.route("/")
    def index():
        query = Product.query.filter(Product.stock > 0)
        search = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        sort = request.args.get("sort", "newest")
        if search:
            term = f"%{search}%"
            query = query.filter(or_(Product.name.ilike(term), Product.description.ilike(term)))
        if category:
            query = query.filter_by(category=category)
        orderings = {
            "price_asc": Product.price.asc(),
            "price_desc": Product.price.desc(),
            "newest": Product.pro_id.desc(),
        }
        products = query.order_by(orderings.get(sort, Product.pro_id.desc())).all()
        categories = [row[0] for row in db.session.query(Product.category).distinct().order_by(Product.category)]
        recent_products = Product.query.filter(Product.stock > 0).order_by(Product.pro_id.desc()).limit(3).all()
        featured_sellers = (
            db.session.query(User.username, func.count(Product.pro_id).label("product_count"))
            .join(Product, Product.seller_id == User.usr_id)
            .group_by(User.usr_id)
            .order_by(func.count(Product.pro_id).desc())
            .limit(5).all()
        )
        return render_template("index.html", rows=products, recent_products=recent_products,
                               featured_sellers=featured_sellers, user_count=User.query.count(),
                               categories=categories, search=search, selected_category=category, sort=sort)

    def parse_product_form():
        try:
            price = Decimal(request.form.get("price", "")).quantize(Decimal("0.01"))
            stock = int(request.form.get("stock", ""))
        except (InvalidOperation, ValueError):
            raise ValueError("Price and stock must be valid numbers.")
        if price <= 0 or stock < 0:
            raise ValueError("Price must be positive and stock cannot be negative.")
        name = request.form.get("pro_name", "").strip()
        category = request.form.get("category", "").strip()
        if not name or not category:
            raise ValueError("Name and category are required.")
        return name, category, request.form.get("description", "").strip(), price, stock, request.form.get("comments", "").strip()

    @app.route("/home", methods=["GET", "POST"])
    @role_required("merchant")
    def home():
        if request.method == "POST":
            image = request.files.get("image")
            extension = Path(secure_filename(image.filename if image else "")).suffix.lower()
            if not image or extension not in ALLOWED_IMAGE_EXTENSIONS:
                flash("Upload a JPG, PNG, GIF, or WebP image.", "error")
            else:
                try:
                    validate_image_upload(image, extension)
                    name, category, description, price, stock, comments = parse_product_form()
                    moderation_text = f"Category: {category}\nDescription: {description}\nNotes: {comments}"
                    decision = moderate_artwork(
                        image,
                        name,
                        moderation_text,
                        enabled=app.config["CONTENT_MODERATION_ENABLED"],
                        threshold=app.config["NSFW_SEXUAL_SCORE_THRESHOLD"],
                    )
                    if not decision.allowed:
                        flash("This artwork was not published because it may contain nudity or sexual content.", "error")
                        return render_template("home.html", rows=Product.query.filter_by(seller_id=g.user.usr_id).all())
                    filename = f"{uuid.uuid4().hex}{extension}"
                    image.save(Path(app.config["UPLOAD_FOLDER"]) / filename)
                    db.session.add(Product(name=name, category=category, description=description,
                                           price=price, stock=stock, comments=comments,
                                           filename=filename, seller_id=g.user.usr_id))
                    db.session.commit()
                    flash("Artwork added.", "success")
                    return redirect(url_for("home"))
                except ValueError as error:
                    flash(str(error), "error")
                except ModerationUnavailable:
                    flash("Safety screening is temporarily unavailable, so the artwork was not published. Please try again later.", "error")
        return render_template("home.html", rows=Product.query.filter_by(seller_id=g.user.usr_id).all())

    @app.route("/edit/<int:pro_id>", methods=["GET", "POST"])
    @role_required("merchant")
    def edit(pro_id):
        product = db.get_or_404(Product, pro_id)
        if product.seller_id != g.user.usr_id:
            abort(403)
        if request.method == "POST":
            try:
                name, category, description, price, stock, comments = parse_product_form()
                moderation_text = f"Category: {category}\nDescription: {description}\nNotes: {comments}"
                decision = moderate_artwork(
                    None,
                    name,
                    moderation_text,
                    enabled=app.config["CONTENT_MODERATION_ENABLED"],
                    threshold=app.config["NSFW_SEXUAL_SCORE_THRESHOLD"],
                )
                if not decision.allowed:
                    flash("This artwork was not updated because it may contain nudity or sexual content.", "error")
                    return render_template("edit.html", result=product)
                product.name = name
                product.category = category
                product.description = description
                product.price = price
                product.stock = stock
                product.comments = comments
                db.session.commit()
                flash("Artwork updated.", "success")
                return redirect(url_for("home"))
            except ValueError as error:
                flash(str(error), "error")
            except ModerationUnavailable:
                flash("Safety screening is temporarily unavailable, so the artwork was not updated. Please try again later.", "error")
        return render_template("edit.html", result=product)

    @app.route("/delete/<int:pro_id>", methods=["POST"])
    @role_required("merchant")
    def delete(pro_id):
        product = db.get_or_404(Product, pro_id)
        if product.seller_id != g.user.usr_id:
            abort(403)
        db.session.delete(product)
        db.session.commit()
        flash("Artwork deleted.", "success")
        return redirect(url_for("home"))

    @app.route("/add_to_cart/<int:product_id>", methods=["POST"])
    @role_required("buyer")
    def add_to_cart(product_id):
        product = db.get_or_404(Product, product_id)
        item = Cart.query.filter_by(user_id=g.user.usr_id, product_id=product_id).first()
        quantity = item.quantity if item else 0
        if quantity >= product.stock:
            flash("No more stock is available.", "error")
        elif item:
            item.quantity += 1
            db.session.commit()
        else:
            db.session.add(Cart(user_id=g.user.usr_id, product_id=product_id))
            db.session.commit()
        return redirect(safe_redirect_target(request.referrer, request.host_url) or url_for("index"))

    @app.route("/cart")
    @role_required("buyer")
    def view_cart():
        items = Cart.query.filter_by(user_id=g.user.usr_id).all()
        return render_template("cart.html", cart_items=items, total=sum((i.subtotal for i in items), Decimal(0)))

    @app.route("/remove_from_cart/<int:item_id>", methods=["POST"])
    @role_required("buyer")
    def remove_from_cart(item_id):
        item = db.get_or_404(Cart, item_id)
        if item.user_id != g.user.usr_id:
            abort(403)
        db.session.delete(item)
        db.session.commit()
        return redirect(url_for("view_cart"))

    @app.route("/checkout")
    @role_required("buyer")
    def checkout():
        items = Cart.query.filter_by(user_id=g.user.usr_id).all()
        if not items:
            flash("Your cart is empty.", "error")
            return redirect(url_for("view_cart"))
        return render_template("checkout.html", cart_items=items,
                               total=sum((i.subtotal for i in items), Decimal(0)))

    @app.route("/place_order", methods=["POST"])
    @role_required("buyer")
    def place_order():
        items = Cart.query.filter_by(user_id=g.user.usr_id).all()
        if not items or any(item.quantity > item.product.stock for item in items):
            flash("Your cart is empty or its stock has changed.", "error")
            return redirect(url_for("view_cart"))
        name = request.form.get("name", "").strip()
        email = normalized_email(request.form.get("email", ""))
        address = request.form.get("address", "").strip()
        if not name or not email or not address:
            flash("Complete all shipping details with a valid email.", "error")
            return redirect(url_for("checkout"))
        total = sum((item.subtotal for item in items), Decimal(0))
        order = Order(buyer_id=g.user.usr_id, customer_name=name, email=email,
                      shipping_address=address, total=total)
        db.session.add(order)
        for item in items:
            item.product.stock -= item.quantity
            order.items.append(OrderItem(product_id=item.product.pro_id, seller_id=item.product.seller_id,
                                         product_name=item.product.name, unit_price=item.product.price,
                                         quantity=item.quantity))
            db.session.delete(item)
        db.session.commit()
        return render_template("order_success.html", order=order)

    @app.route("/orders")
    @role_required("buyer")
    def orders():
        return render_template("orders.html", orders=Order.query.filter_by(buyer_id=g.user.usr_id)
                               .order_by(Order.created_at.desc()).all())

    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("error.html", message="You are not authorised to perform this action."), 403


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
