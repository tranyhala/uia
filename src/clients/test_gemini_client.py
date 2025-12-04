"""Unit tests for gemini_client.py"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import requests

from .gemini_client import GeminiClient


class TestGeminiClientInit(unittest.TestCase):
    """Test GeminiClient initialization"""
    
    @patch('src.clients.gemini_client.get_settings')
    def test_init_with_all_parameters(self, mock_get_settings):
        """Test initialization with all parameters provided"""
        mock_settings = Mock()
        mock_settings.gemini_api_key = "default_key"
        mock_settings.gemini_model = "gemini-2.5-flash"
        mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
        mock_settings.gemini_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        client = GeminiClient(
            api_key="custom_key",
            model="custom_model",
            api_base="https://custom.api.com",
            timeout=60.0
        )
        
        self.assertEqual(client.api_key, "custom_key")
        self.assertEqual(client.model, "custom_model")
        self.assertEqual(client.api_base, "https://custom.api.com")
        self.assertEqual(client.timeout, 60.0)
    
    @patch('src.clients.gemini_client.get_settings')
    def test_init_with_defaults_from_settings(self, mock_get_settings):
        """Test initialization using defaults from settings"""
        mock_settings = Mock()
        mock_settings.gemini_api_key = "default_key"
        mock_settings.gemini_model = "gemini-2.5-flash"
        mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
        mock_settings.gemini_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        client = GeminiClient()
        
        self.assertEqual(client.api_key, "default_key")
        self.assertEqual(client.model, "gemini-2.5-flash")
        self.assertEqual(client.api_base, "https://generativelanguage.googleapis.com/v1beta")
        self.assertEqual(client.timeout, 30.0)
    
    @patch('src.clients.gemini_client.get_settings')
    def test_init_without_api_key_raises_error(self, mock_get_settings):
        """Test that initialization without API key raises ValueError"""
        mock_settings = Mock()
        mock_settings.gemini_api_key = None
        mock_settings.gemini_model = "gemini-2.5-flash"
        mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
        mock_settings.gemini_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        with self.assertRaises(ValueError) as context:
            GeminiClient()
        
        self.assertIn("GEMINI_API_KEY is not set", str(context.exception))
    
    @patch('src.clients.gemini_client.get_settings')
    def test_init_with_empty_api_key_raises_error(self, mock_get_settings):
        """Test that initialization with empty API key raises ValueError"""
        mock_settings = Mock()
        mock_settings.gemini_api_key = ""
        mock_settings.gemini_model = "gemini-2.5-flash"
        mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
        mock_settings.gemini_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        with self.assertRaises(ValueError) as context:
            GeminiClient()
        
        self.assertIn("GEMINI_API_KEY is not set", str(context.exception))


class TestConvertMessagesToGeminiFormat(unittest.TestCase):
    """Test _convert_messages_to_gemini_format method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.gemini_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.gemini_api_key = "test_key"
            mock_settings.gemini_model = "gemini-2.5-flash"
            mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
            mock_settings.gemini_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = GeminiClient()
    
    def test_convert_system_message(self):
        """Test conversion of system message"""
        messages = [
            {"role": "system", "content": "You are a helpful assistant"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertEqual(system_instruction, "You are a helpful assistant")
        self.assertEqual(len(gemini_messages), 0)
    
    def test_convert_user_message(self):
        """Test conversion of user message"""
        messages = [
            {"role": "user", "content": "Hello"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertIsNone(system_instruction)
        self.assertEqual(len(gemini_messages), 1)
        self.assertEqual(gemini_messages[0]["role"], "user")
        self.assertEqual(gemini_messages[0]["parts"][0]["text"], "Hello")
    
    def test_convert_assistant_message(self):
        """Test conversion of assistant message (mapped to model role)"""
        messages = [
            {"role": "assistant", "content": "Hi there"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertIsNone(system_instruction)
        self.assertEqual(len(gemini_messages), 1)
        self.assertEqual(gemini_messages[0]["role"], "model")
        self.assertEqual(gemini_messages[0]["parts"][0]["text"], "Hi there")
    
    def test_convert_multiple_system_messages(self):
        """Test conversion of multiple system messages (should be concatenated)"""
        messages = [
            {"role": "system", "content": "First instruction"},
            {"role": "system", "content": "Second instruction"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertIn("First instruction", system_instruction)
        self.assertIn("Second instruction", system_instruction)
        self.assertIn("\n\n", system_instruction)
        self.assertEqual(len(gemini_messages), 0)
    
    def test_convert_conversation_with_system(self):
        """Test conversion of full conversation with system message"""
        messages = [
            {"role": "system", "content": "You are helpful"},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
            {"role": "user", "content": "How are you?"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertEqual(system_instruction, "You are helpful")
        self.assertEqual(len(gemini_messages), 3)
        self.assertEqual(gemini_messages[0]["role"], "user")
        self.assertEqual(gemini_messages[1]["role"], "model")
        self.assertEqual(gemini_messages[2]["role"], "user")
    
    def test_convert_empty_messages(self):
        """Test conversion of empty messages list"""
        messages = []
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertIsNone(system_instruction)
        self.assertEqual(len(gemini_messages), 0)
    
    def test_convert_message_without_role(self):
        """Test conversion of message without role (defaults to user)"""
        messages = [
            {"content": "Test message"}
        ]
        gemini_messages, system_instruction = self.client._convert_messages_to_gemini_format(messages)
        
        self.assertEqual(len(gemini_messages), 1)
        self.assertEqual(gemini_messages[0]["role"], "user")


class TestConvertGeminiResponseToStandardFormat(unittest.TestCase):
    """Test _convert_gemini_response_to_standard_format method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.gemini_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.gemini_api_key = "test_key"
            mock_settings.gemini_model = "gemini-2.5-flash"
            mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
            mock_settings.gemini_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = GeminiClient()
    
    def test_convert_valid_response(self):
        """Test conversion of valid Gemini response"""
        gemini_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Hello"}
                        ]
                    }
                }
            ]
        }
        result = self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertIn("choices", result)
        self.assertEqual(len(result["choices"]), 1)
        self.assertEqual(result["choices"][0]["message"]["content"], "Hello")
    
    def test_convert_response_with_multiple_text_parts(self):
        """Test conversion with multiple text parts"""
        gemini_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Hello "},
                            {"text": "world"}
                        ]
                    }
                }
            ]
        }
        result = self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertEqual(result["choices"][0]["message"]["content"], "Hello world")
    
    def test_convert_response_missing_candidates(self):
        """Test error handling when candidates is missing"""
        gemini_response = {}
        
        with self.assertRaises(ValueError) as context:
            self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertIn("missing 'candidates'", str(context.exception))
    
    def test_convert_response_empty_candidates(self):
        """Test error handling when candidates is empty"""
        gemini_response = {"candidates": []}
        
        with self.assertRaises(ValueError) as context:
            self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertIn("missing 'candidates'", str(context.exception))
    
    def test_convert_response_missing_parts(self):
        """Test error handling when parts is missing"""
        gemini_response = {
            "candidates": [
                {
                    "content": {}
                }
            ]
        }
        
        with self.assertRaises(ValueError) as context:
            self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertIn("missing content parts", str(context.exception))
    
    def test_convert_response_empty_parts(self):
        """Test error handling when parts is empty"""
        gemini_response = {
            "candidates": [
                {
                    "content": {
                        "parts": []
                    }
                }
            ]
        }
        
        with self.assertRaises(ValueError) as context:
            self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertIn("missing content parts", str(context.exception))
    
    def test_convert_response_with_non_text_parts(self):
        """Test conversion with parts that don't have text (should be skipped)"""
        gemini_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Hello"},
                            {"some_other_field": "value"},
                            {"text": " world"}
                        ]
                    }
                }
            ]
        }
        result = self.client._convert_gemini_response_to_standard_format(gemini_response)
        
        self.assertEqual(result["choices"][0]["message"]["content"], "Hello world")


class TestGeminiClientChatCompletion(unittest.TestCase):
    """Test chat_completion method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.gemini_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.gemini_api_key = "test_key"
            mock_settings.gemini_model = "gemini-2.5-flash"
            mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
            mock_settings.gemini_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = GeminiClient()
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_success(self, mock_post):
        """Test successful chat completion"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": "Response text"}
                        ]
                    }
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [
            {"role": "user", "content": "Test message"}
        ]
        
        result = self.client.chat_completion(messages)
        
        self.assertEqual(result["choices"][0]["message"]["content"], "Response text")
        mock_post.assert_called_once()
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_with_system_message(self, mock_post):
        """Test chat completion with system message"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": "Response"}]
                    }
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [
            {"role": "system", "content": "You are helpful"},
            {"role": "user", "content": "Hello"}
        ]
        
        result = self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        payload = call_args.kwargs["json"]
        self.assertIn("systemInstruction", payload)
        self.assertEqual(payload["systemInstruction"]["parts"][0]["text"], "You are helpful")
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_url_construction(self, mock_post):
        """Test that URL is constructed correctly"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Response"}]}}]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        expected_url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
        self.assertEqual(call_args.args[0], expected_url)
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_api_key_in_params(self, mock_post):
        """Test that API key is passed as query parameter"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Response"}]}}]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        params = call_args.kwargs["params"]
        self.assertEqual(params["key"], "test_key")
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_payload_structure(self, mock_post):
        """Test that payload has correct structure"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Response"}]}}]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages, temperature=0.7, max_tokens=2000)
        
        call_args = mock_post.call_args
        payload = call_args.kwargs["json"]
        self.assertIn("contents", payload)
        self.assertIn("generationConfig", payload)
        self.assertEqual(payload["generationConfig"]["temperature"], 0.7)
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"], 2000)
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_http_error_with_json_response(self, mock_post):
        """Test error handling with HTTP error and JSON error response"""
        mock_response = Mock()
        mock_response.json.return_value = {"error": {"message": "Invalid API key"}}
        mock_response.status_code = 401
        mock_response.text = "Unauthorized"
        
        error = requests.exceptions.HTTPError("401 Unauthorized")
        error.response = mock_response
        mock_response.raise_for_status.side_effect = error
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(ValueError) as context:
            self.client.chat_completion(messages)
        
        self.assertIn("Failed to call Gemini API", str(context.exception))
        self.assertIn("Gemini API error", str(context.exception))
    
    @patch('src.clients.gemini_client.requests.post')
    def test_chat_completion_http_error_with_text_response(self, mock_post):
        """Test error handling with HTTP error and text error response"""
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        error = requests.exceptions.HTTPError("500 Internal Server Error")
        error.response = mock_response
        # Make json() raise exception (not valid JSON)
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.raise_for_status.side_effect = error
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(ValueError) as context:
            self.client.chat_completion(messages)
        
        self.assertIn("Failed to call Gemini API", str(context.exception))
        self.assertIn("HTTP 500", str(context.exception))


class TestGeminiClientGenerateTestCase(unittest.TestCase):
    """Test generate_test_case method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.gemini_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.gemini_api_key = "test_key"
            mock_settings.gemini_model = "gemini-2.5-flash"
            mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
            mock_settings.gemini_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = GeminiClient()
    
    @patch('src.clients.gemini_client.build_test_case_prompt')
    @patch.object(GeminiClient, 'chat_completion')
    @patch.object(GeminiClient, '_extract_json_from_content')
    def test_generate_test_case_success(self, mock_extract, mock_chat, mock_prompt):
        """Test successful test case generation"""
        mock_prompt.return_value = {
            "system": "System prompt",
            "user": "User prompt"
        }
        mock_chat.return_value = {
            "choices": [
                {
                    "message": {
                        "content": '{"version": "1.0", "test_cases": [{"id": "test_1"}]}'
                    }
                }
            ]
        }
        mock_extract.return_value = {"version": "1.0", "test_cases": [{"id": "test_1", "name": "Test Case"}]}
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": ["PATH_PARAMETER"]}
        endpoints = [{"method": "POST", "path": "/api/login", "operation": {}}]
        result = self.client.generate_test_case(pve, endpoints)
        
        self.assertEqual(result["version"], "1.0")
        self.assertIn("test_cases", result)
        mock_prompt.assert_called_once_with(pve, endpoints)
        mock_chat.assert_called_once()
        # Check that max_tokens=4000 is used
        call_args = mock_chat.call_args
        self.assertEqual(call_args.kwargs.get("max_tokens"), 4000)
    
    @patch('src.clients.gemini_client.build_test_case_prompt')
    @patch.object(GeminiClient, 'chat_completion')
    def test_generate_test_case_with_missing_choices(self, mock_chat, mock_prompt):
        """Test error handling when response is missing choices"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {}  # Missing choices
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("missing 'choices'", str(context_error.exception))
    
    @patch('src.clients.gemini_client.build_test_case_prompt')
    @patch.object(GeminiClient, 'chat_completion')
    @patch.object(GeminiClient, '_extract_json_from_content')
    def test_generate_test_case_with_json_parse_error(self, mock_extract, mock_chat, mock_prompt):
        """Test error handling when JSON parsing fails"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {
            "choices": [
                {
                    "message": {
                        "content": "Invalid JSON content"
                    }
                }
            ]
        }
        mock_extract.side_effect = Exception("JSON parse error")
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("Failed to parse Gemini JSON", str(context_error.exception))


class TestGeminiClientExtractJson(unittest.TestCase):
    """Test _extract_json_from_content method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.gemini_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.gemini_api_key = "test_key"
            mock_settings.gemini_model = "gemini-2.5-flash"
            mock_settings.gemini_api_base = "https://generativelanguage.googleapis.com/v1beta"
            mock_settings.gemini_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = GeminiClient()
    
    def test_extract_json_delegates_to_base_class(self):
        """Test that extract_json delegates to AIClient"""
        content = '{"id": "test", "name": "Test Case"}'
        result = self.client._extract_json_from_content(content)
        
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["name"], "Test Case")
