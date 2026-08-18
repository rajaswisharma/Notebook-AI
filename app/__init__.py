# app/__init__.py
# =============================================================================
# FLASK APPLICATION INITIALIZATION
# =============================================================================
# This file creates the Flask app, connects the database,
# sets up authentication, and imports all routes.

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from app.config import Config

# Create Flask application
app = Flask(__name__)

# Load configuration
app.config.from_object(Config)

# Print database path for debugging
print(f"📁 Database path: {app.config['SQLALCHEMY_DATABASE_URI']}")

# Initialize database
db = SQLAlchemy(app)
migrate = Migrate(app, db)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "info"

# User loader for Flask-Login
@login_manager.user_loader
def load_user(user_id):
    """Load a user by ID for Flask-Login."""
    from app.models import User
    return User.query.get(int(user_id))

# Import models and routes
from app import models
from app import routes