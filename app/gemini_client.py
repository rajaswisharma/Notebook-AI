# app/gemini_client.py
# =============================================================================
# GEMINI API CLIENT - Optimized for Structured Answers
# =============================================================================

from google import genai
from flask import current_app
import time


class GeminiClient:
    """
    Wrapper for Google Gemini API with structured answer formatting.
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
    
    def generate_response(self, prompt, context=None, max_retries=3):
        """
        Generate a response from Gemini with clean formatting.
        
        Args:
            prompt: The user's question
            context: Optional context from notebook sources
            max_retries: Number of retry attempts for rate limits
        
        Returns:
            str: The generated response with clean formatting
        """
        for attempt in range(max_retries):
            try:
                if context:
                    full_prompt = f"""You are a helpful AI assistant that provides detailed, well-structured answers based ONLY on the provided context.

CONTEXT (from the notebook sources):
{context}

QUESTION: {prompt}

FORMATTING REQUIREMENTS - FOLLOW EXACTLY:
1. Start with a brief 1-2 sentence introduction
2. Use **bold** for section headings (e.g., **Traditional Models:**, **Deep Learning Models:**)
3. Use bullet points (•) for listing items
4. Each bullet point on its own line
5. Use blank lines between sections
6. Include specific numbers and details from the context
7. End with a brief conclusion or summary

EXAMPLE FORMAT:
**Section Heading:**
• Item 1 with specific details and numbers
• Item 2 with specific details and numbers

**Another Section:**
• Item 3 with specific details and numbers

**Summary:**
Brief conclusion.

INSTRUCTIONS:
- Answer based ONLY on the context provided
- If the context doesn't have the answer, say "I don't have enough information in the sources"
- Be specific - include numbers, names, and concrete details
- At the end, list the sources you used

ANSWER:"""
                else:
                    full_prompt = prompt
                
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=full_prompt
                )
                
                return response.text
                
            except Exception as e:
                error_msg = str(e)
                if "503" in error_msg and attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 3
                    print(f"⏳ Rate limited, waiting {wait_time}s... (attempt {attempt+1}/{max_retries})")
                    time.sleep(wait_time)
                else:
                    print(f"❌ Error generating Gemini response: {e}")
                    return f"Error: Could not generate response. Please check your API key."
        
        return "Error: Max retries exceeded. Please try again later."
    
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