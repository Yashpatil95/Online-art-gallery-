"""Create a repeatable, clearly fictional marketplace demo catalogue."""

from decimal import Decimal

from werkzeug.security import generate_password_hash

from application import app
from db import db
from models import Product, User

SELLERS = [
    ("demoartist", "Asha Raman"),
    ("maravale", "Mara Vale"),
    ("elliotrowe", "Elliot Rowe"),
    ("niacalder", "Nia Calder"),
    ("elintrevethan", "Elin Trevethan"),
    ("theofinch", "Theo Finch"),
]

ARTWORKS = [
    {
        "seller": "demoartist",
        "name": "Tidal Memory",
        "category": "Abstract painting",
        "description": "Layered mineral colour and scraped pigment trace the shifting edge between land and water.",
        "price": "680.00",
        "stock": 1,
        "filename": "tidal-memory.jpg",
        "comments": "Original · 76 × 102 cm · Mixed media on Belgian linen · Signed verso",
    },
    {
        "seller": "maravale",
        "name": "Night Garden No. 3",
        "category": "Monoprint",
        "description": "Pressed fern forms emerge through smoky forest green and faded coral in this hand-pulled botanical study.",
        "price": "145.00",
        "stock": 6,
        "filename": "night-garden-no-3.jpg",
        "comments": "Edition of 12 · 50 × 70 cm · Archival cotton paper · Signed and numbered",
    },
    {
        "seller": "elliotrowe",
        "name": "Folded Light",
        "category": "Ceramic sculpture",
        "description": "A hand-built stoneware vessel exploring the tension between a soft fold and a precise cobalt edge.",
        "price": "320.00",
        "stock": 1,
        "filename": "folded-light.jpg",
        "comments": "Unique work · 38 cm high · Stoneware and matte glaze · Maker's mark at base",
    },
    {
        "seller": "niacalder",
        "name": "Soft Architecture I",
        "category": "Textile art",
        "description": "Looped wool and linen build a tactile landscape of warm neutrals, tobacco and a single saffron line.",
        "price": "540.00",
        "stock": 1,
        "filename": "soft-architecture-i.jpg",
        "comments": "Original · 72 × 110 cm · Wool, linen and oak hanging rail · Ready to hang",
    },
    {
        "seller": "elintrevethan",
        "name": "Low Tide, St Ives",
        "category": "Oil painting",
        "description": "An aerial memory of pale sandbars and deep tidal pools, built in translucent oil and palette-knife marks.",
        "price": "920.00",
        "stock": 1,
        "filename": "low-tide-st-ives.jpg",
        "comments": "Original · 80 × 100 cm · Oil on linen · Signed and dated verso",
    },
    {
        "seller": "theofinch",
        "name": "Bauhaus After Dark",
        "category": "Screen print",
        "description": "Architectural bars and overlapping circles meet in a crisp six-colour study of rhythm and balance.",
        "price": "95.00",
        "stock": 9,
        "filename": "bauhaus-after-dark.jpg",
        "comments": "Edition of 25 · A2 · Six-colour screen print · Signed and numbered",
    },
]


with app.app_context():
    # Retire only the earlier known demo listings; user-created work is untouched.
    for old_name in ("Coastal Light", "Quiet Geometry", "Garden Study"):
        old_product = Product.query.filter_by(name=old_name).first()
        if old_product:
            db.session.delete(old_product)

    sellers = {}
    for username, fullname in SELLERS:
        seller = User.query.filter_by(username=username).first()
        if seller is None:
            seller = User(username=username, role="merchant", password=generate_password_hash("demoartist123"))
            db.session.add(seller)
        seller.fullname = fullname
        seller.role = "merchant"
        sellers[username] = seller

    buyer = User.query.filter_by(username="demobuyer").first()
    if buyer is None:
        buyer = User(username="demobuyer", role="buyer", password=generate_password_hash("demobuyer123"))
        db.session.add(buyer)
    buyer.fullname = "Demo Collector"
    buyer.role = "buyer"

    db.session.flush()
    for data in ARTWORKS:
        artwork = Product.query.filter_by(name=data["name"]).first()
        if artwork is None:
            artwork = Product(name=data["name"], filename=data["filename"], seller_id=sellers[data["seller"]].usr_id)
            db.session.add(artwork)
        artwork.category = data["category"]
        artwork.description = data["description"]
        artwork.price = Decimal(data["price"])
        artwork.stock = data["stock"]
        artwork.comments = data["comments"]
        artwork.filename = data["filename"]
        artwork.seller_id = sellers[data["seller"]].usr_id

    db.session.commit()
    print(f"Demo catalogue ready: {len(SELLERS)} artists and {len(ARTWORKS)} artworks")
    print("Buyer: demobuyer / demobuyer123")
    print("Primary seller: demoartist / demoartist123")
