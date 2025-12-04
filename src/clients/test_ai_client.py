"""Unit tests for AIClient base class and factory function"""

import unittest
import os
from unittest.mock import patch, Mock
import json

from .ai_client import AIClient, get_default_ai_client


class TestExtractJSONFromContent(unittest.TestCase):
    """Test extract_json_from_content static method"""
    
    def test_extract_raw_json(self):
        """Test extracting JSON from raw JSON string"""
        content = '{"id": "test", "name": "Test Case"}'
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["name"], "Test Case")
    
    def test_extract_json_with_whitespace(self):
        """Test extracting JSON with whitespace"""
        content = '\n  {"id": "test", "value": 123}  \n'
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["value"], 123)
    
    def test_extract_json_from_code_fence(self):
        """Test extracting JSON from markdown code fence"""
        content = '''
        Here is some text.
        ```json
        {"id": "test", "name": "Test Case"}
        ```
        More text here.
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["name"], "Test Case")
    
    def test_extract_json_from_code_fence_no_lang(self):
        """Test extracting JSON from code fence without language tag"""
        content = '''
        ``` 
        {"id": "test", "value": 456}
        ```
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["value"], 456)
    
    def test_extract_json_from_code_fence_multiline(self):
        """Test extracting JSON from code fence with multiline JSON"""
        content = '''
        Some explanation text.
        ```json
        {
          "id": "test",
          "items": ["item1", "item2"],
          "metadata": {
            "count": 2
          }
        }
        ```
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["items"], ["item1", "item2"])
        self.assertEqual(result["metadata"]["count"], 2)
    
    def test_extract_json_array(self):
        """Test extracting JSON array"""
        content = '[{"id": "1"}, {"id": "2"}]'
        result = AIClient.extract_json_from_content(content)
        self.assertIsInstance(result, list)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["id"], "1")
    
    def test_extract_json_from_text_with_prefix_suffix(self):
        """Test extracting JSON from text with prefix and suffix"""
        content = 'Some text before {"id": "test", "value": 789} some text after'
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["value"], 789)
    
    def test_extract_json_nested_objects(self):
        """Test extracting nested JSON objects"""
        content = '''
        Explanation:
        {
          "user": {
            "id": "123",
            "profile": {
              "name": "John",
              "email": "john@example.com"
            }
          }
        }
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["user"]["id"], "123")
        self.assertEqual(result["user"]["profile"]["name"], "John")
        self.assertEqual(result["user"]["profile"]["email"], "john@example.com")
    
    def test_extract_json_empty_content_raises_error(self):
        """Test that empty content raises ValueError"""
        with self.assertRaises(ValueError) as context:
            AIClient.extract_json_from_content("")
        self.assertIn("Empty response", str(context.exception))
        
        with self.assertRaises(ValueError):
            AIClient.extract_json_from_content(None)
    
    def test_extract_json_invalid_json_raises_error(self):
        """Test that invalid JSON raises JSONDecodeError"""
        with self.assertRaises(json.JSONDecodeError):
            AIClient.extract_json_from_content("not valid json")
        
        with self.assertRaises(json.JSONDecodeError):
            AIClient.extract_json_from_content('{"id": "test", invalid}')
    
    def test_extract_json_no_json_in_text(self):
        """Test extracting JSON when no valid JSON exists in text"""
        content = 'This is just plain text with no JSON at all'
        with self.assertRaises(json.JSONDecodeError):
            AIClient.extract_json_from_content(content)
    
    def test_extract_json_partial_json_in_text(self):
        """Test extracting partial JSON (missing closing brace)"""
        content = 'Some text {"id": "test", "value": 123'
        with self.assertRaises(json.JSONDecodeError):
            AIClient.extract_json_from_content(content)
    
    def test_extract_json_multiple_braces(self):
        """Test extracting JSON when multiple braces exist"""
        content = 'Text {"id": "test", "value": 456} more text'
        result = AIClient.extract_json_from_content(content)
        # Should extract the complete JSON object
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["value"], 456)
    
    def test_extract_json_case_insensitive_code_fence(self):
        """Test extracting JSON from code fence (case insensitive)"""
        content = '''
        ```JSON
        {"id": "test", "case": "insensitive"}
        ```
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")
        self.assertEqual(result["case"], "insensitive")
    
    def test_extract_json_from_code_fence_with_extra_content(self):
        """Test extracting JSON from code fence with extra content"""
        content = '''
        Before:
        ```json
        {"id": "test"}
        ```
        After: Some explanation
        '''
        result = AIClient.extract_json_from_content(content)
        self.assertEqual(result["id"], "test")


class TestGetDefaultAIClient(unittest.TestCase):
    """Test get_default_ai_client factory function"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Save original env vars
        self.original_provider = os.environ.get("AI_PROVIDER")
    
    def tearDown(self):
        """Clean up after tests"""
        # Restore original env vars
        if self.original_provider is not None:
            os.environ["AI_PROVIDER"] = self.original_provider
        elif "AI_PROVIDER" in os.environ:
            del os.environ["AI_PROVIDER"]
    
    @patch.dict(os.environ, {}, clear=True)
    @patch('src.clients.deepseek_client.DeepSeekClient')
    def test_get_default_ai_client_deepseek(self, mock_deepseek_class):
        """Test getting DeepSeek client as default"""
        mock_instance = Mock()
        mock_deepseek_class.return_value = mock_instance
        
        # Clear AI_PROVIDER to use default
        if "AI_PROVIDER" in os.environ:
            del os.environ["AI_PROVIDER"]
        
        client = get_default_ai_client()
        
        mock_deepseek_class.assert_called_once()
        self.assertIsNotNone(client)
    
    @patch.dict(os.environ, {"AI_PROVIDER": "deepseek"}, clear=False)
    @patch('src.clients.deepseek_client.DeepSeekClient')
    def test_get_default_ai_client_explicit_deepseek(self, mock_deepseek_class):
        """Test getting DeepSeek client when explicitly set"""
        mock_instance = Mock()
        mock_deepseek_class.return_value = mock_instance
        
        client = get_default_ai_client()
        
        mock_deepseek_class.assert_called_once()
    
    @patch.dict(os.environ, {"AI_PROVIDER": "gemini"}, clear=False)
    @patch('src.clients.gemini_client.GeminiClient')
    def test_get_default_ai_client_gemini(self, mock_gemini_class):
        """Test getting Gemini client"""
        mock_instance = Mock()
        mock_gemini_class.return_value = mock_instance
        
        client = get_default_ai_client()
        
        mock_gemini_class.assert_called_once()
        self.assertIsNotNone(client)
    
    @patch.dict(os.environ, {"AI_PROVIDER": "GEMINI"}, clear=False)
    @patch('src.clients.gemini_client.GeminiClient')
    def test_get_default_ai_client_case_insensitive(self, mock_gemini_class):
        """Test that provider name is case insensitive"""
        mock_instance = Mock()
        mock_gemini_class.return_value = mock_instance
        
        client = get_default_ai_client()
        
        mock_gemini_class.assert_called_once()
    
    @patch.dict(os.environ, {"AI_PROVIDER": "openai"})
    def test_get_default_ai_client_openai_not_implemented(self):
        """Test that OpenAI provider raises error (not implemented)"""
        with self.assertRaises(ValueError) as context:
            get_default_ai_client()
        self.assertIn("not yet implemented", str(context.exception).lower())
        self.assertIn("openai", str(context.exception).lower())
    
    @patch.dict(os.environ, {"AI_PROVIDER": "unknown"})
    def test_get_default_ai_client_unknown_provider(self):
        """Test that unknown provider raises error"""
        with self.assertRaises(ValueError) as context:
            get_default_ai_client()
        self.assertIn("Unknown AI provider", str(context.exception))
        self.assertIn("unknown", str(context.exception).lower())
    
    @patch.dict(os.environ, {"AI_PROVIDER": "anthropic"})
    def test_get_default_ai_client_unsupported_provider(self):
        """Test that unsupported provider raises error"""
        with self.assertRaises(ValueError) as context:
            get_default_ai_client()
        self.assertIn("Unknown AI provider", str(context.exception))


class TestAIClientAbstract(unittest.TestCase):
    """Test AIClient abstract class behavior"""
    
    def test_ai_client_is_abstract(self):
        """Test that AIClient cannot be instantiated directly"""
        with self.assertRaises(TypeError):
            AIClient()
    
    def test_ai_client_has_chat_completion_abstract_method(self):
        """Test that AIClient has abstract chat_completion method"""
        # Check that chat_completion is abstract
        self.assertTrue(hasattr(AIClient, 'chat_completion'))
        
        # Try to call it on abstract class should fail
        self.assertTrue(getattr(AIClient.chat_completion, '__isabstractmethod__', False))


if __name__ == '__main__':
    unittest.main()

