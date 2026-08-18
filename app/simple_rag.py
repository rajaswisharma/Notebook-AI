# app/simple_rag.py
# Simple RAG for Notebook AI - Fast and efficient with structured answers

import re
from app.gemini_client import GeminiClient

# Simple cache for answers
_answer_cache = {}


def get_relevant_chunks(content: str, question: str, max_chunks: int = 3, chunk_size: int = 1000):
    """
    Find the most relevant chunks for the question.
    Uses keyword matching to find relevant content.
    
    Args:
        content: The full text content
        question: The user's question
        max_chunks: Maximum number of chunks to return
        chunk_size: Size of each chunk in characters
    
    Returns:
        List of relevant text chunks
    """
    if not content:
        return []
    
    # Step 1: Split into chunks
    chunks = []
    start = 0
    content_length = len(content)
    
    while start < content_length:
        end = min(start + chunk_size, content_length)
        
        # Try to break at sentence boundaries
        if end < content_length:
            for delimiter in ['. ', '! ', '? ', '\n\n', '\n', ' ']:
                last_delimiter = content.rfind(delimiter, start, end)
                if last_delimiter != -1:
                    end = last_delimiter + len(delimiter)
                    break
        
        chunk = content[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end
    
    # Step 2: Score chunks by keyword relevance
    # Extract keywords from the question (words longer than 3 characters)
    keywords = [word.lower() for word in question.split() if len(word) > 3]
    
    scored_chunks = []
    for chunk in chunks:
        score = 0
        chunk_lower = chunk.lower()
        for keyword in keywords:
            if keyword in chunk_lower:
                # Count occurrences of the keyword
                score += chunk_lower.count(keyword) * 2
        if score > 0:
            scored_chunks.append((score, chunk))
    
    # Step 3: Sort by score and return top chunks
    scored_chunks.sort(reverse=True)
    
    # Return top chunks
    result = [chunk for score, chunk in scored_chunks[:max_chunks]]
    
    # If no chunks matched keywords, return the first few chunks
    if not result and chunks:
        result = chunks[:max_chunks]
    
    return result


def answer_question(question: str, sources) -> dict:
    """
    Answer a question using the notebook's sources.
    Uses chunking to be fast and efficient.
    Returns structured, detailed answers.
    
    Args:
        question: The user's question
        sources: List of Source objects from the database
    
    Returns:
        dict: {
            'answer': The generated answer,
            'sources': List of source titles used
        }
    """
    # Check cache first
    cache_key = question.lower().strip()
    if cache_key in _answer_cache:
        print(f"📦 Using cached answer for: {question}")
        return _answer_cache[cache_key]
    
    # Step 1: Build context from all sources
    full_context = ""
    source_titles = []
    
    for source in sources:
        if source.content and len(source.content) > 10:
            full_context += f"\n--- Source: {source.title} ---\n"
            full_context += source.content
            full_context += "\n"
            source_titles.append(source.title)
    
    if not full_context:
        result = {
            'answer': "No content found in the sources.",
            'sources': []
        }
        _answer_cache[cache_key] = result
        return result
    
    # Step 2: ALWAYS use chunking for speed
    total_chars = len(full_context)
    print(f"📊 Content size: {total_chars} chars")
    
    # Get relevant chunks based on the question
    chunks = get_relevant_chunks(full_context, question, max_chunks=3, chunk_size=1000)
    
    if chunks:
        context = "\n\n--- Chunk ---\n\n".join(chunks)
        context_chars = len(context)
        print(f"   ✅ Using {len(chunks)} relevant chunks ({context_chars} chars)")
    else:
        # Fallback: use first 1500 characters
        context = full_context[:1500]
        print(f"   ⚠️ No chunks matched, using first 1500 chars")
    
    # Step 3: Enhanced question with formatting instructions
    enhanced_question = f"""{question}

Please structure your answer with:
1. Brief introduction (1-2 sentences)
2. Use **bold** for section headings
3. Use bullet points (•) for listing items (each on new line)
4. Blank lines between sections
5. Specific numbers and details from the context

Example format:
**Traditional Models:**
• Model 1 - accuracy details
• Model 2 - accuracy details

**Deep Learning Models:**
• Model 3 - accuracy details
• Model 4 - accuracy details

**Summary:**
Brief conclusion."""

    # Step 4: Generate answer using Gemini
    try:
        gemini = GeminiClient()
        answer = gemini.generate_response(enhanced_question, context)
    except Exception as e:
        answer = f"Error generating response: {str(e)}"
    
    result = {
        'answer': answer,
        'sources': source_titles
    }
    
    # Store in cache
    _answer_cache[cache_key] = result
    
    return result