from application import app, db
from models import User
from werkzeug.security import generate_password_hash

with app.app_context():
    test_user = User(fullname='Test User', username='testuser', password=generate_password_hash('testpass', method='pbkdf2:sha256', salt_length=8))
    db.session.add(test_user)
    db.session.commit()
    print("Test user created")
