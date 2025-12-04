"""Unit tests for idor_service.py"""

import unittest
from unittest.mock import Mock, patch
import json

from .idor_service import (
    convert_http_request_to_idor_endpoints_with_ai,
    IdorService,
    IdorAnalyzer,
)


class TestDetectIdorFromSwaggerEndpoints(unittest.TestCase):
    """Test IdorAnalyzer detection from Swagger endpoints"""
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_detect_idor_endpoints_success(self, mock_extract_json, mock_get_client):
        """Test successful IDOR detection from Swagger endpoints"""
        # Mock AI response
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'some json content'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        # Mock JSON extraction
        mock_extract_json.return_value = [
            {
                'endpoint': {
                    'method': 'GET',
                    'path': '/users/{userId}'
                },
                'detection': {
                    'has_idor_potential': True,
                    'idor_types': ['PATH_PARAMETER'],
                    'requires_auth': True
                }
            }
        ]
        
        endpoints = [
            {
                'method': 'GET',
                'path': '/users/{userId}',
                'operation': {}
            }
        ]

        analyzer = IdorAnalyzer()
        result = analyzer._detect_idor_dicts_from_swagger(endpoints, '/api/v1')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['endpoint']['method'], 'GET')
        self.assertEqual(result[0]['endpoint']['path'], '/users/{userId}')
        self.assertTrue(result[0]['detection']['has_idor_potential'])
        self.assertEqual(result[0]['base_path'], '/api/v1')
        mock_client.chat_completion.assert_called_once()
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_detect_idor_endpoints_empty_list(self, mock_extract_json, mock_get_client):
        """Test detection with empty endpoints list"""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'some content'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        mock_extract_json.return_value = []
        
        analyzer = IdorAnalyzer()
        result = analyzer._detect_idor_dicts_from_swagger([], '/api/v1')
        self.assertEqual(len(result), 0)
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_detect_idor_endpoints_single_dict_response(self, mock_extract_json, mock_get_client):
        """Test detection when AI returns single dict instead of list"""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'some content'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        mock_extract_json.return_value = {
            'endpoint': {
                'method': 'GET',
                'path': '/users/{userId}'
            },
            'detection': {
                'has_idor_potential': True,
                'idor_types': ['PATH_PARAMETER']
            }
        }
        
        endpoints = [
            {
                'method': 'GET',
                'path': '/users/{userId}',
                'operation': {}
            }
        ]

        analyzer = IdorAnalyzer()
        result = analyzer._detect_idor_dicts_from_swagger(endpoints, '/api/v1')

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['base_path'], '/api/v1')


class TestConvertHttpRequestToIdorEndpoints(unittest.TestCase):
    """Test convert_http_request_to_idor_endpoints_with_ai function"""
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_convert_from_raw_request(self, mock_extract_json, mock_get_client):
        """Test converting from raw HTTP request"""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'some content'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        mock_extract_json.return_value = [
            {
                'endpoint': {
                    'method': 'GET',
                    'path': '/users/{userId}'
                },
                'detection': {
                    'has_idor_potential': True,
                    'idor_types': ['PATH_PARAMETER']
                }
            }
        ]
        
        raw_request = """GET /api/users/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer token123"""

        result = convert_http_request_to_idor_endpoints_with_ai(raw_request=raw_request)
        
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['endpoint']['method'], 'GET')
        mock_client.chat_completion.assert_called_once()
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_convert_from_parsed_request(self, mock_extract_json, mock_get_client):
        """Test converting from parsed request dict"""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'some content'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        mock_extract_json.return_value = [{
            'endpoint': {'method': 'GET', 'path': '/users/{userId}'},
            'detection': {'has_idor_potential': True}
        }]
        
        parsed_request = {
            'method': 'GET',
            'path': '/api/users/123',
            'headers': [],
            'body': '',
            'raw': 'GET /api/users/123 HTTP/1.1\nHost: api.example.com'
        }
        
        result = convert_http_request_to_idor_endpoints_with_ai(parsed_request=parsed_request)
        
        self.assertEqual(len(result), 1)
    
    def test_convert_requires_input(self):
        """Test that function requires at least one input parameter"""
        with self.assertRaises(ValueError) as context:
            convert_http_request_to_idor_endpoints_with_ai()
        self.assertIn("Must provide one of", str(context.exception))
    
    @patch('src.clients.ai_client.get_default_ai_client')
    @patch('src.clients.ai_client.AIClient.extract_json_from_content')
    def test_convert_invalid_response_format(self, mock_extract_json, mock_get_client):
        """Test handling of invalid AI response format"""
        mock_client = Mock()
        mock_get_client.return_value = mock_client
        
        mock_response = {
            'choices': [{
                'message': {
                    'content': 'invalid json response'
                }
            }]
        }
        mock_client.chat_completion.return_value = mock_response
        
        # Mock extract_json to return invalid format (not list or dict)
        mock_extract_json.return_value = "invalid format"
        
        raw_request = "GET /api/users/123 HTTP/1.1"
        
        # Should raise ValueError for invalid response
        with self.assertRaises(ValueError) as context:
            convert_http_request_to_idor_endpoints_with_ai(raw_request=raw_request)
        self.assertIn("Invalid response format", str(context.exception))


class TestIdorService(unittest.TestCase):
    """Test IdorService class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.service = IdorService(
            base_url="http://api.example.com",
            user1_token="token1",
            user2_token="token2"
        )
    
    def test_init(self):
        """Test IdorService initialization"""
        self.assertEqual(self.service.base_url, "http://api.example.com")
        self.assertEqual(self.service.user1_token, "token1")
        self.assertEqual(self.service.user2_token, "token2")
    
    def test_init_strips_trailing_slash(self):
        """Test that base_url trailing slash is stripped"""
        service = IdorService(base_url="http://api.example.com/")
        self.assertEqual(service.base_url, "http://api.example.com")
    
    def test_init_optional_tokens(self):
        """Test initialization with optional tokens"""
        service = IdorService(base_url="http://api.example.com")
        self.assertIsNone(service.user1_token)
        self.assertIsNone(service.user2_token)
    
    @patch('src.services.idor_service.load_swagger_spec')
    @patch('src.services.idor_service.SwaggerParser')
    def test_generate_from_swagger_success(
        self,
        mock_parser_class,
        mock_load_spec,
    ):
        """Test successful test case generation from Swagger"""
        # Mock Swagger loading
        mock_load_spec.return_value = {"swagger": "2.0", "paths": {}}

        # Mock parser
        mock_parser = Mock()
        mock_parser_class.return_value = mock_parser
        mock_parser.get_all_endpoints.return_value = [
            {'method': 'GET', 'path': '/users/{userId}'}
        ]
        mock_parser.get_base_path.return_value = '/api/v1'

        # Mock underlying vulnerability test generation service
        mock_test_service = Mock()
        mock_test_service.generate_from_swagger_endpoints.return_value = {
            'version': '1.0',
            'test_cases': [
                {
                    'id': 'test1',
                    'name': 'Test Case 1',
                }
            ],
            'metadata': {
                'vulnerable_endpoints': 1,
            },
        }
        self.service._test_service = mock_test_service

        result = self.service.generate_from_swagger(
            swagger_file="example.json",
            verbose=False,
        )

        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 1)
        self.assertEqual(result['metadata']['source'], 'swagger')
        self.assertEqual(result['metadata']['idor_endpoints'], 1)
        mock_load_spec.assert_called_once()
        mock_test_service.generate_from_swagger_endpoints.assert_called_once()
    
    @patch('src.services.idor_service.load_swagger_spec')
    @patch('src.services.idor_service.SwaggerParser')
    def test_generate_from_swagger_no_idor_endpoints(
        self,
        mock_parser_class,
        mock_load_spec,
    ):
        """Test Swagger generation with no IDOR endpoints"""
        mock_load_spec.return_value = {"swagger": "2.0", "paths": {}}

        mock_parser = Mock()
        mock_parser_class.return_value = mock_parser
        mock_parser.get_all_endpoints.return_value = [
            {'method': 'GET', 'path': '/users'}
        ]
        mock_parser.get_base_path.return_value = '/api/v1'

        mock_test_service = Mock()
        mock_test_service.generate_from_swagger_endpoints.return_value = {
            'version': '1.0',
            'test_cases': [],
            'metadata': {
                'vulnerable_endpoints': 0,
            },
        }
        self.service._test_service = mock_test_service

        result = self.service.generate_from_swagger(
            swagger_file="example.json",
            verbose=False,
        )

        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 0)
        self.assertEqual(result['metadata']['idor_endpoints'], 0)
    
    @patch('src.services.idor_service.parse_multiple_http_requests')
    @patch('src.services.idor_service.parse_raw_http_request')
    @patch('src.services.idor_service.convert_http_request_to_idor_endpoints_with_ai')
    def test_generate_from_http_request_single(
        self,
        mock_convert,
        mock_parse,
        mock_parse_multiple,
    ):
        """Test generating test cases from single HTTP request"""
        # Mock parsing
        mock_parse_multiple.return_value = [
            "GET /api/users/123 HTTP/1.1\nHost: api.example.com"
        ]

        mock_parse.return_value = {
            'method': 'GET',
            'path': '/api/users/123',
            'headers': [{'key': 'Host', 'value': 'api.example.com'}],
            'version': 'HTTP/1.1',
        }

        # Mock conversion to endpoints (content not used directly in this test)
        mock_convert.return_value = [
            {
                'endpoint': {'method': 'GET', 'path': '/users/{userId}'},
                'detection': {
                    'has_idor_potential': True,
                    'idor_types': ['PATH_PARAMETER'],
                },
            }
        ]

        mock_test_service = Mock()
        mock_test_service.generate_from_http_requests.return_value = {
            'version': '1.0',
            'test_cases': [{'id': 'test1'}],
            'metadata': {
                'vulnerable_endpoints': 1,
            },
        }
        self.service._test_service = mock_test_service

        raw_request = "GET /api/users/123 HTTP/1.1\nHost: api.example.com"
        result = self.service.generate_from_http_request(
            raw_request=raw_request,
            verbose=False,
        )

        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 1)
        mock_parse_multiple.assert_called_once()
        mock_test_service.generate_from_http_requests.assert_called_once()
    
    @patch('src.services.idor_service.parse_multiple_http_requests')
    @patch('src.services.idor_service.parse_raw_http_request')
    @patch('src.services.idor_service.convert_http_request_to_idor_endpoints_with_ai')
    def test_generate_from_http_request_no_idor(
        self,
        mock_convert,
        mock_parse,
        mock_parse_multiple,
    ):
        """Test HTTP request generation with no IDOR endpoints"""
        mock_parse_multiple.return_value = [
            "GET /api/users HTTP/1.1\nHost: api.example.com"
        ]

        mock_parse.return_value = {
            'method': 'GET',
            'path': '/api/users',
            'headers': [{'key': 'Host', 'value': 'api.example.com'}],
            'version': 'HTTP/1.1',
        }

        # No IDOR endpoints found (content unused directly in this test)
        mock_convert.return_value = [
            {
                'endpoint': {'method': 'GET', 'path': '/users'},
                'detection': {'has_idor_potential': False},
            }
        ]

        mock_test_service = Mock()
        mock_test_service.generate_from_http_requests.return_value = {
            'version': '1.0',
            'test_cases': [],
            'metadata': {
                'vulnerable_endpoints': 0,
            },
        }
        self.service._test_service = mock_test_service

        raw_request = "GET /api/users HTTP/1.1\nHost: api.example.com"
        result = self.service.generate_from_http_request(
            raw_request=raw_request,
            verbose=False,
        )

        self.assertEqual(len(result['test_cases']), 0)
        self.assertEqual(result['metadata']['idor_endpoints'], 0)
    
    def test_generate_from_http_request_requires_input(self):
        """Test that generate_from_http_request requires input"""
        with self.assertRaises(ValueError) as context:
            self.service.generate_from_http_request()
        self.assertIn("Must provide one of", str(context.exception))
    
    @patch('src.services.idor_service.parse_raw_http_request')
    @patch('src.services.idor_service.convert_http_request_to_idor_endpoints_with_ai')
    def test_generate_from_http_request_extracts_base_url(
        self,
        mock_convert,
        mock_parse,
    ):
        """Test that base_url is extracted from Host header"""
        mock_parse.return_value = {
            'method': 'GET',
            'path': '/api/users/123',
            'headers': [{'key': 'Host', 'value': 'api.example.com'}],
            'version': 'HTTP/1.1',
        }

        mock_convert.return_value = []  # No IDOR endpoints

        mock_test_service = Mock()
        mock_test_service.generate_from_http_requests.return_value = {
            'version': '1.0',
            'test_cases': [],
            'metadata': {},
        }
        self.service._test_service = mock_test_service

        raw_request = "GET /api/users/123 HTTP/1.1\nHost: api.example.com"
        result = self.service.generate_from_http_request(
            raw_request=raw_request,
            verbose=False,
        )

        # base_url should be extracted from Host header
        self.assertIn('base_url', result['metadata'])
        # Protocol should be https for HTTP/1.1
        self.assertEqual(result['metadata']['base_url'], 'https://api.example.com')

    @patch('src.services.idor_service.parse_raw_http_request')
    @patch('src.services.idor_service.convert_http_request_to_idor_endpoints_with_ai')
    def test_generate_from_multiple_http_requests(
        self,
        mock_convert,
        mock_parse,
    ):
        """Test generating test cases from multiple HTTP requests"""
        requests_list = [
            "GET /api/users/1 HTTP/1.1\nHost: api.example.com",
            "GET /api/users/2 HTTP/1.1\nHost: api.example.com",
        ]

        mock_parse.return_value = {
            'method': 'GET',
            'path': '/api/users/1',
            'headers': [{'key': 'Host', 'value': 'api.example.com'}],
            'version': 'HTTP/1.1',
        }

        mock_convert.return_value = [
            {
                'endpoint': {'method': 'GET', 'path': '/users/{userId}'},
                'detection': {'has_idor_potential': True},
            }
        ]

        mock_test_service = Mock()
        mock_test_service.generate_from_http_requests.return_value = {
            'version': '1.0',
            'test_cases': [{'id': 'test1'}],
            'metadata': {
                'vulnerable_endpoints': 2,
            },
        }
        self.service._test_service = mock_test_service

        result = self.service.generate_from_multiple_http_requests(
            requests_list,
            verbose=False,
        )

        self.assertEqual(result['metadata']['total_requests'], 2)
        self.assertEqual(result['metadata']['total_endpoints'], 2)
        self.assertEqual(result['metadata']['idor_endpoints'], 2)


if __name__ == '__main__':
    unittest.main()
