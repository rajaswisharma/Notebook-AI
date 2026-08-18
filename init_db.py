# init_db.py
# =============================================================================
# DATABASE INITIALIZATION SCRIPT
# =============================================================================
# This script creates the database tables.
# Run this once before starting the application for the first time.
#
# To run: python init_db.py

from app import app
from app import db
from app.models import User, Notebook, Source
import os


def init_database():
    """Initialize the database by creating all tables."""
    
    with app.app_context():
        print("🔧 Creating database tables...")
        print("=" * 50)
        
        db_path = app.config['SQLALCHEMY_DATABASE_URI']
        print(f"📁 Database will be created at: {db_path}")
        
        try:
            # Drop all existing tables (clean slate)
            print("🗑️ Dropping existing tables (if any)...")
            db.drop_all()
            print("   ✅ Dropped existing tables")
            
            # Create all tables
            print("📝 Creating tables from models...")
            db.create_all()
            print("   ✅ Tables created successfully!")
            
            # Verify tables were created
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"📋 Tables created: {', '.join(tables)}")
            
            # Check if database file exists
            db_file = db_path.replace('sqlite:///', '')
            if os.path.exists(db_file):
                file_size = os.path.getsize(db_file)
                print(f"✅ Database file exists at: {db_file}")
                print(f"📏 File size: {file_size} bytes")
            
            if tables:
                print("✅ SUCCESS! Database is ready to use.")
            else:
                print("❌ ERROR: No tables were created!")
                
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        
        print("=" * 50)
        print("Done!")


if __name__ == '__main__':
    init_database()