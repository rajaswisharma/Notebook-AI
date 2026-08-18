# app/gemini_client.py
# =============================================================================
# GEMINI API CLIENT - Optimized for Speed
# =============================================================================

from google import genai
from flask import current_app


class GeminiClient:
    """
    Wrapper for Google Gemini API - Optimized for fast responses.
    """
    
    def __init__(self):
        """Initialize the Gemini client."""
        api_key = current_app.config.get('GEMINI_API_KEY')
        
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY not found! Please add it to your .env file.\n"
                "Get a free key from: https://aistudio.google.com/"
            )
        
        self.client = genai.Client(api_key=api_key)
        self.model = current_app.config.get('GEMINI_MODEL', 'gemini-3.6-flash')
        
        print(f"✅ Gemini client initialized with model: {self.model}")
    
    def generate_response(self, prompt, context=None):
        """
        Generate a response from Gemini - Optimized for speed.
        
        Args:
            prompt: The user's question
            context: Optional context from notebook sources
        
        Returns:
            str: The generated response
        """
        try:
            if context:
                # Simplified prompt for faster responses
                full_prompt = f"""Answer the question based ONLY on the context below.

CONTEXT:
{context}

QUESTION: {prompt}

INSTRUCTIONS:
- Answer based ONLY on the context
- Be concise and direct
- If the answer is not in the context, say "I don't have enough information"
- List sources at the end

ANSWER:"""
            else:
                full_prompt = prompt
            
            response = self.client.models.generate_content(
                model=self.model,
                contents=full_prompt
            )
            
            return response.text
            
        except Exception as e:
            print(f"❌ Error generating Gemini response: {e}")
            return f"Error: Could not generate response. Please check your API key."
    
    def test_connection(self):
        """Test if the Gemini API is working."""
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents="Say 'Hello, API is working!'"
            )
            return True, response.text
        except Exception as e:
            return False, str(e)