"""
DeepSeek API client helper.

Centralizes authentication, payload formatting, and common helpers so the rest
of the codebase can call DeepSeek without duplicating HTTP logic.
"""

import os
import json
import re
from typing import List, Dict, Any, Optional

import requests
from ..config import get_settings
from .prompts import build_test_case_prompt
from .ai_client import AIClient


class DeepSeekClient(AIClient):
    """Minimal wrapper around DeepSeek chat completion API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        api_base: Optional[str] = None,
        timeout: Optional[float] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.deepseek_api_key
        self.model = model or settings.deepseek_model
        self.api_base = api_base or settings.deepseek_api_base
        self.timeout = timeout or settings.deepseek_timeout

        if not self.api_key:
            raise ValueError("DEEPSEEK_API_KEY is not set. Please configure it in .env or environment variables.")

    def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1500,
    ) -> Dict[str, Any]:
        """
        Call DeepSeek chat completion endpoint.

        Args:
            messages: Conversation history per OpenAI/DeepSeek chat format.
            temperature: Sampling temperature.
            max_tokens: Max tokens for the response.

        Returns:
            Parsed JSON response from DeepSeek API.
        """
        url = f"{self.api_base.rstrip('/')}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        response = requests.post(url, json=payload, headers=headers, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    @staticmethod
    def _extract_json_from_content(content: str) -> Dict[str, Any]:
        """
        Try to parse JSON from model output (handles code fences).
        Delegates to base class shared utility.
        """
        return AIClient.extract_json_from_content(content)

    def generate_test_case(
        self,
        pve: Dict[str, Any],
        available_endpoints: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Ask DeepSeek to produce test cases for the given PVE.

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
                raise ValueError("DeepSeek response missing 'choices'")
            content = choices[0]["message"]["content"]
        except (KeyError, IndexError) as exc:
            raise ValueError(f"Unexpected DeepSeek response format: {result}") from exc

        try:
            return self._extract_json_from_content(content)
        except Exception as exc:
            preview = content[:500] if content else "EMPTY_CONTENT"
            raise ValueError(f"Failed to parse DeepSeek JSON. Raw content:\n{preview}") from exc
