# run.py
# =============================================================================
# APPLICATION ENTRY POINT
# =============================================================================
# This is the main script to start the Flask application.
#
# To run: python run.py
# The server will start on http://127.0.0.1:5001

from app import app

if __name__ == '__main__':
    app.run(
        debug=True,
        host='0.0.0.0',
        port=5001
    )