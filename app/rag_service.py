# app/rag_service.py
# =============================================================================
# RAG SERVICE - Retrieval Augmented Generation
# =============================================================================
# This file handles:
# - Text chunking (splitting documents into pieces)
# - Embeddings (converting text to vectors)
# - Vector storage (ChromaDB)
# - Semantic search

import os
from typing import List, Dict, Any
from app import app, db
from app.models import Source
from app.gemini_client import GeminiClient

import chromadb
from chromadb.config import Settings


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 100) -> List[str]:
    """
    Split text into overlapping chunks for better retrieval.
    Smaller chunks for faster processing.
    """
    if not text or len(text.strip()) < 50:
        return [text.strip()] if text and text.strip() else []
    
    chunks = []
    start = 0
    text_length = len(text)
    
    while start < text_length:
        end = min(start + chunk_size, text_length)
        
        if end < text_length:
            # Try to break at sentence boundaries
            for delimiter in ['. ', '! ', '? ', '\n\n', '\n', ' ']:
                last_delimiter = text.rfind(delimiter, start, end)
                if last_delimiter != -1:
                    end = last_delimiter + len(delimiter)
                    break
        
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        
        start = end - overlap if end < text_length else text_length
    
    if not chunks and text:
        chunks = [text.strip()]
    
    return chunks


def get_chunk_id(source_id: int, chunk_index: int) -> str:
    """Generate a unique ID for a chunk."""
    return f"source_{source_id}_chunk_{chunk_index}"


class VectorStore:
    """
    Handles storing and retrieving embeddings using ChromaDB.
    Each notebook gets its own collection.
    """
    
    def __init__(self, notebook_id: int):
        """Initialize the vector store for a specific notebook."""
        self.notebook_id = notebook_id
        
        persist_dir = app.config.get('CHROMA_PERSIST_DIR', 'chroma_db')
        os.makedirs(persist_dir, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(allow_reset=True)
        )
        
        self.collection_name = f"notebook_{notebook_id}"
        
        existing_collections = self.client.list_collections()
        collection_names = [c.name for c in existing_collections]
        
        if self.collection_name in collection_names:
            self.collection = self.client.get_collection(self.collection_name)
        else:
            self.collection = self.client.create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
    
    def add_chunks(self, chunks: List[str], source_id: int, source_title: str):
        """Add chunks to the vector store."""
        if not chunks:
            return
        
        print(f"📊 Adding {len(chunks)} chunks from source {source_id}")
        
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        ids = []
        documents = []
        metadatas = []
        
        for i, chunk in enumerate(chunks):
            chunk_id = get_chunk_id(source_id, i)
            ids.append(chunk_id)
            documents.append(chunk)
            metadatas.append({
                'source_id': source_id,
                'source_title': source_title,
                'chunk_index': i,
                'notebook_id': self.notebook_id
            })
        
        embeddings = model.encode(documents, show_progress_bar=True)
        
        self.collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings.tolist(),
            metadatas=metadatas
        )
        
        print(f"   ✅ Added {len(chunks)} chunks to vector store")
        print(f"   Total: {self.collection.count()}")
    
    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for relevant chunks using semantic similarity."""
        if self.collection.count() == 0:
            return []
        
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        query_embedding = model.encode([query])[0]
        
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=min(top_k, self.collection.count())
        )
        
        formatted_results = []
        if results['documents'] and results['documents'][0]:
            for i in range(len(results['documents'][0])):
                formatted_results.append({
                    'document': results['documents'][0][i],
                    'metadata': results['metadatas'][0][i] if results['metadatas'] else {},
                    'distance': results['distances'][0][i] if results['distances'] else None
                })
        
        return formatted_results
    
    def clear(self):
        """Clear all documents from the vector store."""
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"}
        )
        print(f"🗑️ Cleared vector store for notebook {self.notebook_id}")


class RAGChatbot:
    """
    Retrieval-Augmented Generation chatbot.
    """
    
    def __init__(self, notebook_id: int):
        """Initialize the RAG chatbot for a specific notebook."""
        self.notebook_id = notebook_id
        self.vector_store = VectorStore(notebook_id)
        self.gemini = None
        
        try:
            self.gemini = GeminiClient()
        except Exception as e:
            print(f"⚠️ Gemini client not available: {e}")
    
    def index_source(self, source_id: int):
        """Index a source for retrieval."""
        source = Source.query.get(source_id)
        if not source:
            print(f"❌ Source {source_id} not found")
            return
        
        if not source.content or len(source.content) < 50:
            print(f"⚠️ Source {source_id} has no content")
            return
        
        print(f"📄 Processing source {source_id}: {source.title}")
        print(f"   Content length: {len(source.content)} chars")
        
        chunks = chunk_text(source.content)
        print(f"   Generated {len(chunks)} chunks")
        
        if not chunks:
            return
        
        self.vector_store.add_chunks(
            chunks=chunks,
            source_id=source_id,
            source_title=source.title
        )
        print(f"✅ Indexed source {source_id}: {source.title}")
    
    def index_notebook(self):
        """Index all sources in the notebook."""
        sources = Source.query.filter_by(notebook_id=self.notebook_id).all()
        
        if not sources:
            print(f"⚠️ No sources found in notebook {self.notebook_id}")
            return
        
        print(f"📚 Indexing {len(sources)} sources in notebook {self.notebook_id}")
        
        for source in sources:
            self.index_source(source.id)
        
        print(f"✅ Completed indexing notebook {self.notebook_id}")
        print(f"   Total chunks: {self.vector_store.collection.count()}")
    
    def ask(self, question: str, top_k: int = 8) -> Dict[str, Any]:
        """Ask a question about the notebook sources."""
        if self.vector_store.collection.count() == 0:
            return {
                'answer': "No sources have been indexed yet. Please add and index some sources first.",
                'sources': [],
                'chunks': []
            }
        
        results = self.vector_store.search(question, top_k=top_k)
        
        if not results:
            return {
                'answer': "I couldn't find any relevant information in the sources for your question.",
                'sources': [],
                'chunks': []
            }
        
        # Build context from all retrieved chunks
        context = ""
        source_titles = set()
        
        for i, result in enumerate(results):
            # Add chunk with source attribution
            source_title = result['metadata'].get('source_title', 'Unknown') if result['metadata'] else 'Unknown'
            context += f"\n--- Source: {source_title} (Chunk {i+1}) ---\n"
            context += result['document']
            context += "\n"
            source_titles.add(source_title)
        
        if self.gemini:
            try:
                # Use a more detailed prompt for better answers
                prompt = f"""You are an AI assistant that answers questions based on the provided context.

CONTEXT (from the notebook sources):
{context}

QUESTION: {question}

INSTRUCTIONS:
1. Answer based ONLY on the context provided above
2. Be specific and detailed - include model names, numbers, and specific findings
3. If the context contains multiple related pieces of information, combine them
4. If the context doesn't have the answer, say "I don't have enough information in the sources"
5. At the end, list the sources you used

ANSWER:"""
                
                answer = self.gemini.generate_response(prompt, None)
            except Exception as e:
                answer = f"Error generating response: {str(e)}"
        else:
            answer = "Gemini client is not available. Please check your API key."
        
        return {
            'answer': answer,
            'sources': list(source_titles),
            'chunks': results
        }