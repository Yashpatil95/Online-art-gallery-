# Flask E-Commerce Site

A simple e-commerce application built with Flask, allowing users to sign up as merchants or buyers, add products, manage carts, and place orders.

## Features

- User registration and login (merchants and buyers)
- Product management for merchants
- Shopping cart functionality
- Order placement
- SQLite database for data storage

## Setup Instructions

1. **Clone the repository:**
   ```
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Install dependencies:**
   ```
   pip install -r requirements.txt
   ```

3. **Set up environment variables:**
   - Copy `.env.example` to `.env`:
     ```
     cp .env.example .env
     ```
   - Edit `.env` and set your `SECRET_KEY` (generate a random secret key for security).

4. **Initialize the database:**
   - The database will be created automatically when you run the app for the first time.

5. **Run the application:**
   - Set environment variables (Windows):
     ```
     set FLASK_APP=application.py
     set FLASK_DEBUG=1
     flask run
     ```
   - Or (Unix/Linux/Mac):
     ```
     export FLASK_APP=application.py
     export FLASK_DEBUG=1
     flask run
     ```

6. **Access the app:**
   - Open your browser and go to `http://127.0.0.1:5000/`

## Project Structure

- `application.py`: Main Flask application
- `models.py`: Database models (User, Product, Cart)
- `db.py`: Database initialization
- `helpers.py`: Utility functions (e.g., login_required decorator)
- `templates/`: HTML templates
- `static/`: CSS, JS, and image files
- `requirements.txt`: Python dependencies
- `test_app.py`, `test_user.py`: Unit tests

## Testing

Run the tests with:
```
python -m pytest test_app.py test_user.py
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests
5. Submit a pull request
