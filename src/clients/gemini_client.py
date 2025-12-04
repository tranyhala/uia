"""
Google Gemini API client helper.

Centralizes authentication, payload formatting, and common helpers so the rest
of the codebase can call Gemini without duplicating HTTP logic.
"""

import os
import json
from typing import List, Dict, Any, Optional, Tuple

import requests
from ..config import get_settings
from .prompts import build_test_case_prompt
from .ai_client import AIClient


class GeminiClient(AIClient):
    """Minimal wrapper around Google Gemini chat completion API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.gemini_api_key
        self.model = model or settings.gemini_model
        self.api_base = api_base or settings.gemini_api_base
        self.timeout = timeout or settings.gemini_timeout

        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is not set. Please configure it in .env or environment variables.")

    def _convert_messages_to_gemini_format(self, messages: List[Dict[str, str]]) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """
        Convert OpenAI/DeepSeek format messages to Gemini format.
        
        Returns:
            Tuple of (gemini_messages, system_instruction)
            
        Gemini format:
        [
            {"role": "user", "parts": [{"text": "..."}]},
            {"role": "model", "parts": [{"text": "..."}]},
            ...
        ]
        """
        gemini_messages = []
        system_instruction = None
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            # Map OpenAI roles to Gemini roles
            if role == "system":
                # Store system message separately (Gemini supports systemInstruction)
                if system_instruction is None:
                    system_instruction = content
                else:
                    system_instruction += "\n\n" + content
            elif role == "user":
                gemini_messages.append({
                    "role": "user",
                    "parts": [{"text": content}]
                })
            elif role == "assistant":
                gemini_messages.append({
                    "role": "model",
                    "parts": [{"text": content}]
                })
        
        return gemini_messages, system_instruction

    def _convert_gemini_response_to_standard_format(self, gemini_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert Gemini response format to standard OpenAI/DeepSeek format.
        
        Standard format:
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
        try:
            candidates = gemini_response.get("candidates", [])
            if not candidates:
                raise ValueError("Gemini response missing 'candidates'")
            
            candidate = candidates[0]
            content_parts = candidate.get("content", {}).get("parts", [])
            if not content_parts:
                raise ValueError("Gemini response missing content parts")
            
            # Extract text from parts
            text_content = ""
            for part in content_parts:
                if "text" in part:
                    text_content += part["text"]
            
            return {
                "choices": [
                    {
                        "message": {
                            "content": text_content
                        }
                    }
                ]
            }
        except Exception as exc:
            raise ValueError(f"Failed to parse Gemini response: {exc}. Response: {gemini_response}") from exc

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1500,
    ) -> Dict[str, Any]:
        """
        Call Gemini chat completion endpoint.
        
        Args:
            messages: Conversation history per OpenAI/DeepSeek chat format
            temperature: Sampling temperature (0.0-2.0)
            max_tokens: Max output tokens
            
        Returns:
            Parsed JSON response in standard format (compatible with OpenAI/DeepSeek format)
        """
        # Convert messages to Gemini format
        gemini_messages, system_instruction = self._convert_messages_to_gemini_format(messages)
        
        url = f"{self.api_base.rstrip('/')}/models/{self.model}:generateContent"
        params = {
            "key": self.api_key
        }
        
        payload = {
            "contents": gemini_messages,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            }
        }
        
        # Add system instruction if available (Gemini supports this)
        if system_instruction:
            payload["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }
        
        headers = {
            "Content-Type": "application/json",
        }
        
        try:
            response = requests.post(url, json=payload, headers=headers, params=params, timeout=self.timeout)
            response.raise_for_status()
            gemini_response = response.json()
            
            # Convert to standard format
            return self._convert_gemini_response_to_standard_format(gemini_response)
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            try:
                error_json = e.response.json()
                error_detail = f" Gemini API error: {error_json}"
            except:
                error_detail = f" HTTP {e.response.status_code}: {e.response.text[:200]}"
            raise ValueError(f"Failed to call Gemini API ({url}): {str(e)}{error_detail}") from e

    def generate_test_case(
        self,
        pve: Dict[str, Any],
        available_endpoints: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Ask Gemini to produce test cases for the given PVE.

        Args:
            pve: Potentially Vulnerable Endpoint dict with keys:
                 method, path, requires_auth, issue_type, subtypes
            available_endpoints: List of all API endpoints for context

        Returns:
            Parsed test case file dict with "version" and "test_cases" keys.
        """
        prompts = build_test_case_prompt(pve, available_endpoints)
        messages = [
            {"role": "system", "content": prompts["system"]},
            {"role": "user", "content": prompts["user"]},
        ]
        
        # Increase max_tokens for test case generation as it may include authentication setup steps
        result = self.chat_completion(messages, max_tokens=4000)
        try:
            choices = result.get("choices", [])
            if not choices:
                raise ValueError("Gemini response missing 'choices'")
            content = choices[0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ValueError(f"Unexpected Gemini response format: {result}") from exc
        
        try:
            return self._extract_json_from_content(content)
        except Exception as exc:
            preview = content[:500] if content else "EMPTY_CONTENT"
            raise ValueError(f"Failed to parse Gemini JSON. Raw content:\n{preview}") from exc
    
    def _extract_json_from_content(self, content: str) -> Dict[str, Any]:
        """Try to parse JSON from model output (handles code fences). Delegates to base class."""
        return AIClient.extract_json_from_content(content)
