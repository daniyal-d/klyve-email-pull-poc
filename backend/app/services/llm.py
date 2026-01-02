"""Ollama LLM service for email classification and data extraction"""
import json
from typing import Dict, Optional
import ollama
from ..config import get_settings


class LLMService:
    """Service for interacting with local Ollama LLM"""
    
    def __init__(self):
        settings = get_settings()
        self.model = settings.ollama_model
        self.client = ollama.Client(host=settings.ollama_host)
    
    def _parse_json_response(self, response: str) -> Dict:
        """Parse JSON from LLM response, handling markdown code blocks"""
        # Try to extract JSON from code blocks
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            response = response[start:end].strip()
        elif "```" in response:
            start = response.find("```") + 3
            end = response.find("```", start)
            response = response[start:end].strip()
        
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to find JSON object in response
            start = response.find("{")
            end = response.rfind("}") + 1
            if start != -1 and end > start:
                try:
                    return json.loads(response[start:end])
                except json.JSONDecodeError:
                    pass
            return {}
    
    async def classify_thread(
        self,
        user_email: str,
        thread_context: str,
    ) -> Dict:
        """
        Use LLM to classify if an email thread is networking-related.
        """
        prompt = f"""You are an email classifier helping a student identify networking emails.

The user's email is: {user_email}

Analyze this email thread and determine if it's a networking email. Networking emails include:
- Informational interviews or coffee chats
- Job/internship outreach or applications
- Alumni connections
- Professional introductions
- Recruiter conversations
- Career advice requests
- Follow-ups on professional meetings

NOT networking emails:
- Marketing/promotional emails
- Automated notifications
- Order confirmations or receipts
- Calendar invites without personal context
- Group announcements or newsletters
- Personal/social conversations with friends/family

Email Thread:
{thread_context}

Respond with ONLY a JSON object:
{{
    "is_networking": true/false,
    "confidence": 0.0-1.0,
    "reason": "brief explanation"
}}"""

        try:
            response = self.client.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
            )
            
            result = self._parse_json_response(response["message"]["content"])
            
            return {
                "is_networking": result.get("is_networking", False),
                "confidence": float(result.get("confidence", 0.7)),
                "reason": result.get("reason", "LLM classification"),
            }
        except Exception as e:
            print(f"LLM classification error: {e}")
            return {
                "is_networking": False,
                "confidence": 0.5,
                "reason": f"LLM error: {str(e)}",
            }
    
    async def extract_metadata(
        self,
        user_email: str,
        thread_context: str,
    ) -> Dict:
        """
        Extract structured metadata from a networking email thread.
        """
        prompt = f"""You are extracting structured data from a networking email thread.

The user's email is: {user_email}

Analyze this email thread and extract the following information:

Email Thread:
{thread_context}

Respond with ONLY a JSON object:
{{
    "counterparty_email": "the other person's email (not {user_email})",
    "counterparty_name": "their name if mentioned",
    "firm": "company/organization name if mentioned, or null",
    "role": "job title/role if mentioned, or null",
    "meeting_happened": true/false (did they actually meet?),
    "status": "one of: initial_outreach, awaiting_response, in_conversation, meeting_scheduled, meeting_completed, follow_up_needed, closed",
    "next_steps": "brief description of next steps if any, or null",
    "topics_discussed": ["list", "of", "topics"],
    "sentiment": "positive/neutral/negative"
}}"""

        try:
            response = self.client.chat(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
            )
            
            return self._parse_json_response(response["message"]["content"])
        except Exception as e:
            print(f"LLM extraction error: {e}")
            return {}
    
    def is_available(self) -> bool:
        """Check if Ollama is available and model is loaded"""
        try:
            response = self.client.list()
            # Handle different response formats from ollama library
            if hasattr(response, 'models'):
                # Newer ollama library returns object with .models attribute
                models = response.models
                model_names = [m.model if hasattr(m, 'model') else m.get('model', m.get('name', '')) for m in models]
            elif isinstance(response, dict):
                # Older format returns dict
                models = response.get("models", [])
                model_names = [m.get("name", m.get("model", "")) for m in models]
            else:
                return False
            
            # Check if our model is available (with or without :latest tag)
            return any(
                self.model in name or name.startswith(self.model)
                for name in model_names
            )
        except Exception as e:
            print(f"Ollama availability check error: {e}")
            return False

