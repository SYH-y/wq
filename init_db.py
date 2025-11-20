import sys
import os

# Correctly adjust the path to include the 'src' directory
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.web.run import app, db
from src.models.user import User

with app.app_context():
    print("Creating database tables...")
    db.create_all()
    print("Database tables created.")

    # Optional: Add a default user for testing if the user table is empty
    if not User.query.first():
        print("Adding a default user...")
        default_user = User(username='testuser', email='test@example.com')
        default_user.set_password('password')
        db.session.add(default_user)
        db.session.commit()
        print("Default user 'testuser' with password 'password' added.")