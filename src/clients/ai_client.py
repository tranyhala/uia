"""
Abstract base class for AI providers.
Allows the system to support multiple AI providers (DeepSeek, OpenAI, Anthropic, etc.)
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import json
import re
import os


class AIClient(ABC):
    """Abstract interface for AI chat completion providers."""
    
    @abstractmethod
    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1500,
    ) -> Dict[str, Any]:
        """
        Call AI chat completion endpoint.
        
        Args:
            messages: Conversation history per OpenAI/DeepSeek chat format
            temperature: Sampling temperature
            max_tokens: Max tokens for the response
            
        Returns:
            Parsed JSON response from AI API in standard format:
            {
                "choices": [
                    {
                        "message": {
                            "content": "..."
                        }
                    }
                ]
            }
        """
        pass

    @abstractmethod
    def generate_test_case(
        self,
        pve: Dict[str, Any],
        available_endpoints: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Generate test cases for a potentially vulnerable endpoint.

        Args:
            pve: Potentially Vulnerable Endpoint dict with keys:
                 method, path, requires_auth, issue_type, subtypes
            available_endpoints: List of all API endpoints for context

        Returns:
            Parsed test case file dict with "version" and "test_cases" keys.
        """
        pass
    
    @staticmethod
    def extract_json_from_content(content: str) -> Dict[str, Any]:
        """
        Try to parse JSON from model output (handles code fences).
        This is a shared utility that works for most AI providers.
        
        Args:
            content: Raw content string from AI response
            
        Returns:
            Parsed JSON dictionary or list
        """
        if not content:
            raise ValueError("Empty response from AI")
        
        # Try code fence first (```json ... ```)
        fence_match = re.search(r"```(?:json)?\s*(.*?)```", content, re.DOTALL | re.IGNORECASE)
        if fence_match:
            payload = fence_match.group(1).strip()
            return json.loads(payload)
        
        stripped = content.strip()
        # Try raw JSON
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            # Attempt to extract substring between first '{' and last '}'
            start = stripped.find('{')
            end = stripped.rfind('}')
            if start != -1 and end != -1 and end > start:
                return json.loads(stripped[start : end + 1])
            raise


def get_default_ai_client() -> AIClient:
    """
    Factory function to get the default AI client based on configuration.
    
    Defaults to DeepSeek, but can be configured via AI_PROVIDER environment variable
    to support other providers (openai, anthropic, etc.)
    
    Returns:
        AIClient instance configured based on settings
    """
    provider = os.getenv("AI_PROVIDER", "deepseek").lower()
    
    if provider == "deepseek":
        from .deepseek_client import DeepSeekClient
        return DeepSeekClient()
    elif provider == "gemini":
        from .gemini_client import GeminiClient
        return GeminiClient()
    elif provider == "openai":
        # Future: OpenAI client
        # from .openai_client import OpenAIClient
        # return OpenAIClient()
        raise ValueError(f"AI provider '{provider}' not yet implemented. Please use 'deepseek' or 'gemini' for now.")
    else:
        raise ValueError(f"Unknown AI provider: {provider}. Supported: deepseek, gemini")

