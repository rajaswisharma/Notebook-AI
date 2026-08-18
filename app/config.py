# app/config.py
# =============================================================================
# APPLICATION CONFIGURATION
# =============================================================================
# This file centralizes all configuration settings for the application.
# Settings are loaded from environment variables (via .env file).

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()
print(f"🔑 GEMINI_API_KEY loaded: {'Yes' if os.getenv('GEMINI_API_KEY') else 'No'}")

# Get the base directory of the project
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)


class Config:
    """Main configuration class."""
    
    # Flask settings
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-this')
    
    # Database settings
    DATABASE_PATH = os.path.join(PROJECT_ROOT, 'notebook_ai.db')
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{DATABASE_PATH}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Gemini API settings
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-3.6-flash')
    
    # File upload settings
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50MB
    UPLOAD_FOLDER = os.path.join(PROJECT_ROOT, 'uploads')
    ALLOWED_EXTENSIONS = {'pdf', 'txt', 'docx'}
    
    # ChromaDB settings
    CHROMA_PERSIST_DIR = os.path.join(PROJECT_ROOT, 'chroma_db')
    
    # Crawler settings
    MAX_CRAWL_DEPTH = 2
    MAX_CRAWL_PAGES = 10
    
    # Embedding model
    EMBEDDING_MODEL = 'all-MiniLM-L6-v2'