# House of Arts Marketplace

A Flask marketplace where independent artists list artwork and buyers discover, purchase, and track orders.

## Marketplace features

- Separate merchant and buyer accounts with role-based permissions
- Seller-owned artwork creation, editing, deletion, pricing, and inventory
- Image uploads decoded and verified as JPG, PNG, GIF, or WebP with file-size and pixel limits
- Automated NSFW screening of new artwork images and all new or edited listing text
- Search, category filters, and price sorting
- Stock-aware buyer carts with ownership protection
- Persistent orders, line-item price snapshots, and buyer order history
- CSRF protection, password hashing, server-side validation, and safe database rollbacks
- Automated tests for permissions, inventory, carts, and checkout

## Local setup

```bash
git clone https://github.com/Yashpatil95/Online-art-gallery-.git
cd Online-art-gallery-
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
flask --app application run
```

Open `http://127.0.0.1:5000`.

Generate a production secret with `python -c "import secrets; print(secrets.token_hex(32))"` and put it in `.env`. Never deploy with the development fallback key or with `FLASK_DEBUG=1`.

## Automated content moderation

New listings are screened with OpenAI's `omni-moderation-latest` model before the image is saved. Listing edits re-screen the title, category, description, and notes before any changes are committed. The marketplace blocks a listing when the sexual category is flagged or its score reaches `NSFW_SEXUAL_SCORE_THRESHOLD`. If the moderation service or API key is unavailable, publication and editing are blocked while the rest of the marketplace remains online.

Set these values in `.env`:

```dotenv
OPENAI_API_KEY=your-server-side-key
CONTENT_MODERATION_ENABLED=true
NSFW_SEXUAL_SCORE_THRESHOLD=0.25
```

Keep the API key on the server; never expose it in HTML or browser JavaScript. `CONTENT_MODERATION_ENABLED=false` is intended only for local development and automated tests. Automated classifiers can make mistakes, so evaluate the threshold against representative permitted and prohibited artwork before production use.

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q -ra
```

See [TESTING.md](TESTING.md) for the full automated, browser, responsive,
accessibility, security, dependency, database, and performance test report.

## Data model

- `User`: buyer or merchant identity
- `Product`: seller-owned artwork with decimal price and stock
- `Cart`: unique buyer/product cart line
- `Order`: buyer, delivery details, status, timestamp, and total
- `OrderItem`: immutable purchase snapshot containing product name, seller, price, and quantity

SQLite is the default for local development. Configure `SQLALCHEMY_DATABASE_URI` for a production database.

## Upgrading from the earlier prototype

This release replaces the original schema rather than silently guessing how old users and price ranges map to roles and exact prices. If you have an existing `instance/items.db`, back it up and remove it before starting this version. A future migration can import old records after roles and exact prices are supplied.

## Next improvements

- Database migrations with Flask-Migrate
- Payment-provider integration
- Merchant order fulfilment dashboard
- Cloud object storage for uploaded images
- Email confirmations and password reset
- Pagination, favourites, reviews, and admin moderation
