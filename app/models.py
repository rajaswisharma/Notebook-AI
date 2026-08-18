# app/models.py
# =============================================================================
# DATABASE MODELS
# =============================================================================
# This file defines the database tables using SQLAlchemy ORM.

from app import db
from flask_login import UserMixin
from datetime import datetime


class User(UserMixin, db.Model):
    """User model for authentication."""
    
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship: one user has many notebooks
    notebooks = db.relationship('Notebook', backref='owner', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<User {self.username}>'


class Notebook(db.Model):
    """Notebook model - belongs to a user."""
    
    __tablename__ = 'notebooks'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship: one notebook has many sources
    sources = db.relationship('Source', backref='notebook', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Notebook {self.title}>'


class Source(db.Model):
    """Source model - belongs to a notebook."""
    
    __tablename__ = 'sources'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    source_type = db.Column(db.String(50), nullable=False)  # 'file' or 'url'
    file_path = db.Column(db.String(500))
    url = db.Column(db.String(500))
    content = db.Column(db.Text)
    source_metadata = db.Column(db.Text)
    notebook_id = db.Column(db.Integer, db.ForeignKey('notebooks.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Source {self.title}>'
    
    def get_content_summary(self, max_length=200):
        """Get a summary of the content."""
        if not self.content:
            return "(No content)"
        if len(self.content) > max_length:
            return self.content[:max_length] + "..."
        return self.content