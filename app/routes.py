# app/routes.py
# =============================================================================
# APPLICATION ROUTES
# =============================================================================
# This file contains all the URL routes for the application.

import os
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from app import app, db
from app.models import User, Notebook, Source
from app.crawler import extract_text_from_url
from app.gemini_client import GeminiClient
from app.simple_rag import answer_question


# =============================================================================
# FILE UPLOAD HELPERS
# =============================================================================

def allowed_file(filename):
    """Check if the uploaded file has an allowed extension."""
    ALLOWED_EXTENSIONS = {'pdf', 'txt', 'docx'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def extract_text_from_file(file_path, file_extension):
    """Extract text from uploaded files. Supports: PDF, TXT, DOCX."""
    text = ""
    
    # PDF files
    if file_extension == 'pdf':
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            # Fallback to PyPDF2
            try:
                import PyPDF2
                with open(file_path, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text += page_text + "\n"
            except Exception as e2:
                text = f"Error extracting text: {str(e2)}"
    
    # TXT files
    elif file_extension == 'txt':
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
        except Exception as e:
            text = f"Error reading text file: {str(e)}"
    
    # DOCX files
    elif file_extension == 'docx':
        try:
            import docx
            doc = docx.Document(file_path)
            for para in doc.paragraphs:
                text += para.text + "\n"
        except Exception as e:
            text = f"Error reading DOCX file: {str(e)}"
    
    return text


# =============================================================================
# HOME PAGE
# =============================================================================

@app.route('/')
def home():
    """Home page - landing page for the application."""
    return render_template('index.html')


# =============================================================================
# USER REGISTRATION
# =============================================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """User registration page."""
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not username or not email or not password:
            flash('All fields are required.', 'error')
            return redirect(url_for('register'))
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return redirect(url_for('register'))
        
        existing_user = User.query.filter(
            (User.username == username) | (User.email == email)
        ).first()
        
        if existing_user:
            flash('Username or email already exists.', 'error')
            return redirect(url_for('register'))
        
        hashed_password = generate_password_hash(password)
        new_user = User(
            username=username,
            email=email,
            password_hash=hashed_password
        )
        
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')


# =============================================================================
# USER LOGIN
# =============================================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login page."""
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if not username or not password:
            flash('Username and password are required.', 'error')
            return redirect(url_for('login'))
        
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            flash(f'Welcome back, {user.username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'error')
            return redirect(url_for('login'))
    
    return render_template('login.html')


# =============================================================================
# USER LOGOUT
# =============================================================================

@app.route('/logout')
@login_required
def logout():
    """User logout."""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))


# =============================================================================
# USER DASHBOARD
# =============================================================================

@app.route('/dashboard')
@login_required
def dashboard():
    """User dashboard - shows all notebooks."""
    notebooks = current_user.notebooks
    return render_template('dashboard.html', notebooks=notebooks)


# =============================================================================
# CREATE NOTEBOOK
# =============================================================================

@app.route('/create-notebook', methods=['GET', 'POST'])
@login_required
def create_notebook():
    """Create a new notebook."""
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        
        if not title:
            flash('Title is required.', 'error')
            return redirect(url_for('create_notebook'))
        
        new_notebook = Notebook(
            title=title,
            description=description,
            user_id=current_user.id
        )
        
        db.session.add(new_notebook)
        db.session.commit()
        
        flash(f'Notebook "{title}" created successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('create_notebook.html')


# =============================================================================
# VIEW NOTEBOOK
# =============================================================================

@app.route('/notebook/<int:notebook_id>')
@login_required
def view_notebook(notebook_id):
    """View a specific notebook."""
    notebook = Notebook.query.get_or_404(notebook_id)
    
    if notebook.user_id != current_user.id:
        flash('You do not have permission to view this notebook.', 'error')
        return redirect(url_for('dashboard'))
    
    return render_template('notebook.html', notebook=notebook)


# =============================================================================
# ADD SOURCE TO NOTEBOOK
# =============================================================================

@app.route('/notebook/<int:notebook_id>/add-source', methods=['POST'])
@login_required
def add_source(notebook_id):
    """Add a source (file or URL) to a notebook."""
    notebook = Notebook.query.get_or_404(notebook_id)
    
    if notebook.user_id != current_user.id:
        flash('You do not have permission to modify this notebook.', 'error')
        return redirect(url_for('dashboard'))
    
    source_type = request.form.get('source_type')
    
    # Handle file upload
    if source_type == 'file':
        file = request.files.get('file')
        
        if not file or file.filename == '':
            flash('Please select a file.', 'error')
            return redirect(url_for('view_notebook', notebook_id=notebook_id))
        
        if not allowed_file(file.filename):
            flash('File type not allowed. Please upload PDF, TXT, or DOCX.', 'error')
            return redirect(url_for('view_notebook', notebook_id=notebook_id))
        
        filename = secure_filename(file.filename)
        upload_folder = app.config.get('UPLOAD_FOLDER', 'uploads')
        os.makedirs(upload_folder, exist_ok=True)
        file_path = os.path.join(upload_folder, f"{notebook_id}_{filename}")
        file.save(file_path)
        
        file_extension = filename.rsplit('.', 1)[1].lower()
        try:
            content = extract_text_from_file(file_path, file_extension)
        except Exception as e:
            content = f"Error extracting text: {str(e)}"
        
        new_source = Source(
            title=filename,
            source_type='file',
            file_path=file_path,
            content=content,
            notebook_id=notebook_id
        )
        
        db.session.add(new_source)
        db.session.commit()
        flash(f'File "{filename}" uploaded and processed successfully!', 'success')
    
    # Handle URL with crawling
    elif source_type == 'url':
        url = request.form.get('url')
        crawl_depth = int(request.form.get('crawl_depth', 0))
        max_pages = int(request.form.get('max_pages', 1))
        
        if not url:
            flash('Please enter a URL.', 'error')
            return redirect(url_for('view_notebook', notebook_id=notebook_id))
        
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        result = extract_text_from_url(
            url=url,
            crawl_depth=crawl_depth,
            max_pages=max_pages
        )
        
        if result['success']:
            page_count = len(result.get('pages', []))
            metadata = f'Pages crawled: {page_count}, Depth: {crawl_depth}'
            
            new_source = Source(
                title=url,
                source_type='url',
                url=url,
                content=result['content'],
                source_metadata=metadata,
                notebook_id=notebook_id
            )
            
            db.session.add(new_source)
            db.session.commit()
            flash(f'URL "{url}" added successfully! Crawled {page_count} page(s).', 'success')
        else:
            error_msg = result.get('error', 'Failed to crawl URL')
            
            new_source = Source(
                title=url,
                source_type='url',
                url=url,
                content=f'Error: {error_msg}',
                notebook_id=notebook_id
            )
            
            db.session.add(new_source)
            db.session.commit()
            flash(f'URL "{url}" added but content could not be extracted: {error_msg}', 'warning')
    
    else:
        flash('Invalid source type.', 'error')
    
    return redirect(url_for('view_notebook', notebook_id=notebook_id))


# =============================================================================
# DELETE SOURCE
# =============================================================================

@app.route('/notebook/<int:notebook_id>/delete-source/<int:source_id>', methods=['POST'])
@login_required
def delete_source(notebook_id, source_id):
    """Delete a source from a notebook."""
    notebook = Notebook.query.get_or_404(notebook_id)
    
    if notebook.user_id != current_user.id:
        flash('You do not have permission to modify this notebook.', 'error')
        return redirect(url_for('dashboard'))
    
    source = Source.query.get_or_404(source_id)
    
    if source.notebook_id != notebook_id:
        flash('Source does not belong to this notebook.', 'error')
        return redirect(url_for('view_notebook', notebook_id=notebook_id))
    
    if source.file_path and os.path.exists(source.file_path):
        try:
            os.remove(source.file_path)
        except Exception as e:
            print(f"Could not delete file: {e}")
    
    db.session.delete(source)
    db.session.commit()
    
    flash(f'Source "{source.title}" deleted successfully.', 'success')
    return redirect(url_for('view_notebook', notebook_id=notebook_id))


# =============================================================================
# CHAT WITH NOTEBOOK - Using Simple RAG
# =============================================================================

@app.route('/notebook/<int:notebook_id>/chat', methods=['POST'])
@login_required
def chat_with_notebook(notebook_id):
    """Chat with a notebook using simple RAG (no ChromaDB)."""
    notebook = Notebook.query.get_or_404(notebook_id)
    
    if notebook.user_id != current_user.id:
        flash('You do not have permission to chat with this notebook.', 'error')
        return redirect(url_for('dashboard'))
    
    question = request.form.get('question')
    
    if not question or not question.strip():
        flash('Please enter a question.', 'error')
        return redirect(url_for('view_notebook', notebook_id=notebook_id))
    
    # Get all sources for this notebook
    sources = Source.query.filter_by(notebook_id=notebook_id).all()
    
    if not sources:
        flash('This notebook has no sources. Please add some first.', 'warning')
        return redirect(url_for('view_notebook', notebook_id=notebook_id))
    
    # Check if sources have content
    has_content = False
    for source in sources:
        if source.content and len(source.content) > 10:
            has_content = True
            break
    
    if not has_content:
        flash('No usable content found in sources. Please upload files with text or add valid URLs.', 'warning')
        return redirect(url_for('view_notebook', notebook_id=notebook_id))
    
    # Use the simple RAG system
    from app.simple_rag import answer_question
    
    print(f"🔍 Question: {question}")
    print(f"📚 Sources: {len(sources)}")
    
    result = answer_question(question, sources)
    
    print(f"✅ Answer generated: {result['answer'][:100]}...")
    
    return render_template(
        'notebook.html',
        notebook=notebook,
        chat_question=question,
        chat_answer=result['answer'],
        chat_sources=result['sources']
    )


# =============================================================================
# TEST CONFIG ROUTE
# =============================================================================

@app.route('/test-config')
def test_config():
    """Test route to check Gemini configuration."""
    gemini_model = app.config.get('GEMINI_MODEL', 'Not set')
    return f"Gemini model configured: {gemini_model}"


# =============================================================================
# TEST ROUTE
# =============================================================================

@app.route('/test')
def test():
    """Simple test route to verify Flask is working."""
    return "Test route is working!"