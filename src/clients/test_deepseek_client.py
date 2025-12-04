"""Unit tests for deepseek_client.py"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import requests

from .deepseek_client import DeepSeekClient


class TestDeepSeekClientInit(unittest.TestCase):
    """Test DeepSeekClient initialization"""
    
    @patch('src.clients.deepseek_client.get_settings')
    def test_init_with_all_parameters(self, mock_get_settings):
        """Test initialization with all parameters provided"""
        mock_settings = Mock()
        mock_settings.deepseek_api_key = "default_key"
        mock_settings.deepseek_model = "default_model"
        mock_settings.deepseek_api_base = "https://api.deepseek.com"
        mock_settings.deepseek_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        client = DeepSeekClient(
            api_key="custom_key",
            model="custom_model",
            api_base="https://custom.api.com",
            timeout=60.0
        )
        
        self.assertEqual(client.api_key, "custom_key")
        self.assertEqual(client.model, "custom_model")
        self.assertEqual(client.api_base, "https://custom.api.com")
        self.assertEqual(client.timeout, 60.0)
    
    @patch('src.clients.deepseek_client.get_settings')
    def test_init_with_defaults_from_settings(self, mock_get_settings):
        """Test initialization using defaults from settings"""
        mock_settings = Mock()
        mock_settings.deepseek_api_key = "default_key"
        mock_settings.deepseek_model = "deepseek-chat"
        mock_settings.deepseek_api_base = "https://api.deepseek.com"
        mock_settings.deepseek_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        client = DeepSeekClient()
        
        self.assertEqual(client.api_key, "default_key")
        self.assertEqual(client.model, "deepseek-chat")
        self.assertEqual(client.api_base, "https://api.deepseek.com")
        self.assertEqual(client.timeout, 30.0)
    
    @patch('src.clients.deepseek_client.get_settings')
    def test_init_with_partial_parameters(self, mock_get_settings):
        """Test initialization with some parameters provided"""
        mock_settings = Mock()
        mock_settings.deepseek_api_key = "default_key"
        mock_settings.deepseek_model = "default_model"
        mock_settings.deepseek_api_base = "https://api.deepseek.com"
        mock_settings.deepseek_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        client = DeepSeekClient(api_key="custom_key", timeout=60.0)
        
        self.assertEqual(client.api_key, "custom_key")
        self.assertEqual(client.model, "default_model")
        self.assertEqual(client.api_base, "https://api.deepseek.com")
        self.assertEqual(client.timeout, 60.0)
    
    @patch('src.clients.deepseek_client.get_settings')
    def test_init_without_api_key_raises_error(self, mock_get_settings):
        """Test that initialization without API key raises ValueError"""
        mock_settings = Mock()
        mock_settings.deepseek_api_key = None
        mock_settings.deepseek_model = "deepseek-chat"
        mock_settings.deepseek_api_base = "https://api.deepseek.com"
        mock_settings.deepseek_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        with self.assertRaises(ValueError) as context:
            DeepSeekClient()
        
        self.assertIn("DEEPSEEK_API_KEY is not set", str(context.exception))
    
    @patch('src.clients.deepseek_client.get_settings')
    def test_init_with_empty_api_key_raises_error(self, mock_get_settings):
        """Test that initialization with empty API key raises ValueError"""
        mock_settings = Mock()
        mock_settings.deepseek_api_key = ""
        mock_settings.deepseek_model = "deepseek-chat"
        mock_settings.deepseek_api_base = "https://api.deepseek.com"
        mock_settings.deepseek_timeout = 30.0
        mock_get_settings.return_value = mock_settings
        
        with self.assertRaises(ValueError) as context:
            DeepSeekClient()
        
        self.assertIn("DEEPSEEK_API_KEY is not set", str(context.exception))


class TestDeepSeekClientChatCompletion(unittest.TestCase):
    """Test chat_completion method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.deepseek_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.deepseek_api_key = "test_key"
            mock_settings.deepseek_model = "deepseek-chat"
            mock_settings.deepseek_api_base = "https://api.deepseek.com"
            mock_settings.deepseek_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = DeepSeekClient()
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_success(self, mock_post):
        """Test successful chat completion"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": '{"result": "test"}'
                    }
                }
            ]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [
            {"role": "system", "content": "You are a helpful assistant"},
            {"role": "user", "content": "Test message"}
        ]
        
        result = self.client.chat_completion(messages)
        
        self.assertEqual(result["choices"][0]["message"]["content"], '{"result": "test"}')
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        self.assertIn("json", call_args.kwargs)
        self.assertEqual(call_args.kwargs["json"]["model"], "deepseek-chat")
        self.assertEqual(call_args.kwargs["json"]["messages"], messages)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_with_custom_temperature(self, mock_post):
        """Test chat completion with custom temperature"""
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages, temperature=0.7)
        
        call_args = mock_post.call_args
        self.assertEqual(call_args.kwargs["json"]["temperature"], 0.7)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_with_custom_max_tokens(self, mock_post):
        """Test chat completion with custom max_tokens"""
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages, max_tokens=2000)
        
        call_args = mock_post.call_args
        self.assertEqual(call_args.kwargs["json"]["max_tokens"], 2000)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_url_construction(self, mock_post):
        """Test that URL is constructed correctly"""
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        expected_url = "https://api.deepseek.com/v1/chat/completions"
        self.assertEqual(call_args.args[0], expected_url)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_url_with_trailing_slash(self, mock_post):
        """Test URL construction with trailing slash in api_base"""
        with patch('src.clients.deepseek_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.deepseek_api_key = "test_key"
            mock_settings.deepseek_model = "deepseek-chat"
            mock_settings.deepseek_api_base = "https://api.deepseek.com/"
            mock_settings.deepseek_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            client = DeepSeekClient()
        
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        client.chat_completion(messages)
        
        call_args = mock_post.call_args
        expected_url = "https://api.deepseek.com/v1/chat/completions"
        self.assertEqual(call_args.args[0], expected_url)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_headers(self, mock_post):
        """Test that correct headers are sent"""
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        headers = call_args.kwargs["headers"]
        self.assertEqual(headers["Authorization"], "Bearer test_key")
        self.assertEqual(headers["Content-Type"], "application/json")
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_timeout(self, mock_post):
        """Test that timeout is passed to requests"""
        mock_response = Mock()
        mock_response.json.return_value = {"choices": []}
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        self.client.chat_completion(messages)
        
        call_args = mock_post.call_args
        self.assertEqual(call_args.kwargs["timeout"], 30.0)
    
    @patch('src.clients.deepseek_client.requests.post')
    def test_chat_completion_http_error(self, mock_post):
        """Test that HTTP errors are raised"""
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("401 Unauthorized")
        mock_post.return_value = mock_response
        
        messages = [{"role": "user", "content": "Test"}]
        
        with self.assertRaises(requests.exceptions.HTTPError):
            self.client.chat_completion(messages)


class TestDeepSeekClientGenerateTestCase(unittest.TestCase):
    """Test generate_test_case method"""
    
    def setUp(self):
        """Set up test fixtures"""
        with patch('src.clients.deepseek_client.get_settings') as mock_get_settings:
            mock_settings = Mock()
            mock_settings.deepseek_api_key = "test_key"
            mock_settings.deepseek_model = "deepseek-chat"
            mock_settings.deepseek_api_base = "https://api.deepseek.com"
            mock_settings.deepseek_timeout = 30.0
            mock_get_settings.return_value = mock_settings
            
            self.client = DeepSeekClient()
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    @patch.object(DeepSeekClient, '_extract_json_from_content')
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
        mock_extract.assert_called_once()
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    def test_generate_test_case_with_missing_choices(self, mock_chat, mock_prompt):
        """Test error handling when response is missing choices"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {}  # Missing choices
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("missing 'choices'", str(context_error.exception))
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    def test_generate_test_case_with_empty_choices(self, mock_chat, mock_prompt):
        """Test error handling when choices is empty"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {"choices": []}
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("missing 'choices'", str(context_error.exception))
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    def test_generate_test_case_with_missing_content(self, mock_chat, mock_prompt):
        """Test error handling when message content is missing"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {
            "choices": [
                {
                    "message": {}  # Missing content
                }
            ]
        }
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("Unexpected DeepSeek response format", str(context_error.exception))
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    @patch.object(DeepSeekClient, '_extract_json_from_content')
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
        
        self.assertIn("Failed to parse DeepSeek JSON", str(context_error.exception))
        self.assertIn("Invalid JSON content", str(context_error.exception))
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    @patch.object(DeepSeekClient, '_extract_json_from_content')
    def test_generate_test_case_with_long_content_truncation(self, mock_extract, mock_chat, mock_prompt):
        """Test that long content is truncated in error message"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        long_content = "x" * 600
        mock_chat.return_value = {
            "choices": [
                {
                    "message": {
                        "content": long_content
                    }
                }
            ]
        }
        mock_extract.side_effect = Exception("JSON parse error")
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        error_msg = str(context_error.exception)
        self.assertIn("Failed to parse DeepSeek JSON", error_msg)
        # Check that preview is truncated to 500 chars
        self.assertLess(len([line for line in error_msg.split('\n') if 'Raw content:' in line][0] if 'Raw content:' in error_msg else ''), 550)
    
    @patch('src.clients.deepseek_client.build_test_case_prompt')
    @patch.object(DeepSeekClient, 'chat_completion')
    @patch.object(DeepSeekClient, '_extract_json_from_content')
    def test_generate_test_case_with_empty_content(self, mock_extract, mock_chat, mock_prompt):
        """Test error handling with empty content"""
        mock_prompt.return_value = {"system": "System", "user": "User"}
        mock_chat.return_value = {
            "choices": [
                {
                    "message": {
                        "content": ""
                    }
                }
            ]
        }
        mock_extract.side_effect = Exception("JSON parse error")
        
        pve = {"method": "GET", "path": "/api/users/{userId}", "requires_auth": True, "issue_type": "IDOR", "subtypes": []}
        
        with self.assertRaises(ValueError) as context_error:
            self.client.generate_test_case(pve, [])
        
        self.assertIn("EMPTY_CONTENT", str(context_error.exception))


class TestDeepSeekClientExtractJson(unittest.TestCase):
    """Test _extract_json_from_content static method"""
    
    def test_extract_json_delegates_to_base_class(self):
        """Test that extract_json delegates to AIClient"""
        content = '{"id": "test", "name": "Test Case"}'
        result = DeepSeekClient._extract_json_from_content(content)
        
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["name"], "Test Case")
