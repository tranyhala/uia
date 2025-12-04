"""Unit tests for prompts.py"""

import unittest
from .prompts import (
    build_test_case_prompt,
    build_http_to_endpoint_context,
    build_swagger_idor_detection_prompt,
    _format_parameters,
)


class TestBuildTestCasePrompt(unittest.TestCase):
    """Test build_test_case_prompt function"""
    
    def test_basic_prompt_structure(self):
        """Test that prompt has correct structure"""
        pve = {
            "method": "GET",
            "path": "/api/users/{userId}",
            "requires_auth": True,
            "issue_type": "IDOR",
            "subtypes": ["PATH_PARAMETER"],
        }
        endpoints = [
            {"method": "POST", "path": "/api/login", "operation": {"summary": "Login"}},
        ]
        result = build_test_case_prompt(pve, endpoints)
        
        self.assertIn('system', result)
        self.assertIn('user', result)
        self.assertIsInstance(result['system'], str)
        self.assertIsInstance(result['user'], str)
    
    def test_pve_included_in_prompt(self):
        """Test that PVE details are included in user prompt"""
        pve = {
            "method": "GET",
            "path": "/api/users/{userId}",
            "requires_auth": True,
            "issue_type": "IDOR",
            "subtypes": ["PATH_PARAMETER"],
        }
        result = build_test_case_prompt(pve, [])
        
        self.assertIn('METHOD: GET', result['user'])
        self.assertIn('/api/users/{userId}', result['user'])
        self.assertIn('REQUIRES_AUTH: True', result['user'])
        self.assertIn('SUBTYPES: PATH_PARAMETER', result['user'])
    
    def test_available_endpoints_included(self):
        """Test that available endpoints are included"""
        pve = {
            "method": "GET",
            "path": "/api/users/{userId}",
            "requires_auth": True,
            "issue_type": "IDOR",
            "subtypes": ["PATH_PARAMETER"],
        }
        endpoints = [
            {"method": "POST", "path": "/api/login", "operation": {"summary": "Login"}},
            {"method": "GET", "path": "/api/orders", "operation": {"summary": "List orders"}},
        ]
        result = build_test_case_prompt(pve, endpoints)
        
        self.assertIn('AVAILABLE ENDPOINTS', result['user'])
        self.assertIn('POST /api/login', result['user'])
        self.assertIn('GET /api/orders', result['user'])
    
    def test_system_prompt_content(self):
        """Test system prompt content"""
        pve = {"method": "GET", "path": "/test", "requires_auth": False, "issue_type": "IDOR", "subtypes": []}
        result = build_test_case_prompt(pve, [])
        
        self.assertIn('json', result['system'].lower())
    
    def test_user_prompt_contains_json_schema(self):
        """Test that user prompt contains JSON schema"""
        pve = {"method": "GET", "path": "/test", "requires_auth": False, "issue_type": "IDOR", "subtypes": []}
        result = build_test_case_prompt(pve, [])
        
        self.assertIn('"version": "1.0"', result['user'])
        self.assertIn('"test_cases"', result['user'])
        self.assertIn('"setup":', result['user'])
        self.assertIn('"request":', result['user'])
        self.assertIn('"assertions":', result['user'])
    
    def test_user_prompt_contains_variables(self):
        """Test that user prompt mentions variable placeholders"""
        pve = {"method": "GET", "path": "/test", "requires_auth": False, "issue_type": "IDOR", "subtypes": []}
        result = build_test_case_prompt(pve, [])
        
        self.assertIn('{{baseUrl}}', result['user'])
        self.assertIn('user1_token', result['user'])
        self.assertIn('user2_token', result['user'])
    
    def test_unsupported_vuln_type_raises_error(self):
        """Test that unsupported vuln_type raises ValueError"""
        pve = {"method": "GET", "path": "/test", "requires_auth": False, "issue_type": "OTHER", "subtypes": []}
        
        with self.assertRaises(ValueError) as context:
            build_test_case_prompt(pve, [], vuln_type="sqli")
        
        self.assertIn("Unsupported vuln_type", str(context.exception))
    
    def test_empty_endpoints_list(self):
        """Test with empty endpoints list"""
        pve = {"method": "GET", "path": "/test", "requires_auth": False, "issue_type": "IDOR", "subtypes": []}
        result = build_test_case_prompt(pve, [])
        
        self.assertIn('system', result)
        self.assertIn('user', result)
        self.assertIn('(none)', result['user'])


class TestBuildHttpToEndpointContext(unittest.TestCase):
    """Test build_http_to_endpoint_context function"""
    
    def test_basic_structure(self):
        """Test that function returns correct structure"""
        raw_text = "GET /api/users HTTP/1.1\nHost: api.example.com"
        result = build_http_to_endpoint_context(raw_text)
        
        self.assertIn('system', result)
        self.assertIn('user', result)
    
    def test_raw_text_included(self):
        """Test that raw HTTP request text is included"""
        raw_text = "GET /api/users/123 HTTP/1.1\nHost: api.example.com"
        result = build_http_to_endpoint_context(raw_text)
        
        self.assertIn('GET /api/users/123', result['user'])
        self.assertIn('HTTP Request:', result['user'])
    
    def test_with_response_dict(self):
        """Test with response data as dictionary"""
        raw_text = "GET /api/users HTTP/1.1"
        response_data = {
            'status_code': 200,
            'headers': [{'key': 'Content-Type', 'value': 'application/json'}],
            'body': '{"id": "123", "name": "John"}'
        }
        result = build_http_to_endpoint_context(raw_text, response_data)
        
        self.assertIn('HTTP Response:', result['user'])
        self.assertIn('Status: 200', result['user'])
        self.assertIn('Content-Type: application/json', result['user'])
        self.assertIn('{"id": "123"', result['user'])
    
    def test_with_response_dict_status_key(self):
        """Test with response dict using 'status' key instead of 'status_code'"""
        raw_text = "GET /api/users HTTP/1.1"
        response_data = {
            'status': 404,
            'headers': [],
            'body': 'Not found'
        }
        result = build_http_to_endpoint_context(raw_text, response_data)
        
        self.assertIn('Status: 404', result['user'])
    
    def test_with_response_dict_string_headers(self):
        """Test with response dict having string headers"""
        raw_text = "GET /api/users HTTP/1.1"
        response_data = {
            'status_code': 200,
            'headers': 'Content-Type: application/json',
            'body': '{}'
        }
        result = build_http_to_endpoint_context(raw_text, response_data)
        
        self.assertIn('HTTP Response:', result['user'])
    
    def test_with_response_string(self):
        """Test with response data as string"""
        raw_text = "GET /api/users HTTP/1.1"
        response_data = "HTTP/1.1 200 OK\nContent-Type: application/json\n\n{}"
        result = build_http_to_endpoint_context(raw_text, response_data)
        
        self.assertIn('HTTP Response:', result['user'])
        self.assertIn('HTTP/1.1 200 OK', result['user'])
    
    def test_without_response(self):
        """Test without response data"""
        raw_text = "GET /api/users HTTP/1.1"
        result = build_http_to_endpoint_context(raw_text)
        
        self.assertNotIn('HTTP Response:', result['user'])
        self.assertIn('HTTP Request:', result['user'])
    
    def test_system_prompt_content(self):
        """Test system prompt content"""
        raw_text = "GET /api/users HTTP/1.1"
        result = build_http_to_endpoint_context(raw_text)
        
        system_lower = result['system'].lower()
        self.assertIn('api security expert', system_lower)
        self.assertIn('swagger', system_lower)
        self.assertIn('openapi', system_lower)
        self.assertIn('json', system_lower)
    
    def test_user_prompt_contains_json_template(self):
        """Test that user prompt contains JSON template"""
        raw_text = "GET /api/users HTTP/1.1"
        result = build_http_to_endpoint_context(raw_text)
        
        self.assertIn('"endpoint":', result['user'])
        self.assertIn('"detection":', result['user'])
        self.assertIn('"has_idor_potential"', result['user'])
        self.assertIn('"idor_types"', result['user'])
    
    def test_user_prompt_contains_rules(self):
        """Test that user prompt contains conversion rules"""
        raw_text = "GET /api/users HTTP/1.1"
        result = build_http_to_endpoint_context(raw_text)
        
        self.assertIn('Rules:', result['user'])
        self.assertIn('PATH_PARAMETER', result['user'])
        self.assertIn('QUERY_PARAMETER', result['user'])
        self.assertIn('BODY_PARAMETER', result['user'])


class TestBuildSwaggerIdorDetectionPrompt(unittest.TestCase):
    """Test build_swagger_idor_detection_prompt function"""
    
    def test_basic_structure(self):
        """Test that function returns correct structure"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('system', result)
        self.assertIn('user', result)
    
    def test_single_endpoint(self):
        """Test with single endpoint"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {
                    'summary': 'Get user',
                    'description': 'Get user by ID',
                    'parameters': []
                }
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Method: GET', result['user'])
        self.assertIn('Path: /api/users/{userId}', result['user'])
        self.assertIn('Summary: Get user', result['user'])
    
    def test_multiple_endpoints(self):
        """Test with multiple endpoints"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {'summary': 'Get user'}
            },
            {
                'method': 'POST',
                'path': '/api/orders',
                'operation': {'summary': 'Create order'}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Method: GET', result['user'])
        self.assertIn('Method: POST', result['user'])
        self.assertIn('---', result['user'])  # Separator between endpoints
    
    def test_endpoint_with_parameters(self):
        """Test endpoint with parameters"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {
                    'parameters': [
                        {'name': 'userId', 'in': 'path', 'type': 'string', 'required': True},
                        {'name': 'include', 'in': 'query', 'type': 'string', 'required': False}
                    ]
                }
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Parameters:', result['user'])
        self.assertIn('userId', result['user'])
        self.assertIn('include', result['user'])
    
    def test_endpoint_with_security(self):
        """Test endpoint with security requirement"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {},
                'security': [{'bearerAuth': []}]
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Security: Required', result['user'])
    
    def test_endpoint_without_security(self):
        """Test endpoint without security"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/public',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Security: Not specified', result['user'])
    
    def test_with_base_path(self):
        """Test with base path"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/users/{userId}',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints, base_path='/api/v1')
        
        # Base path might be in the prompt somewhere
        self.assertIn('system', result)
        self.assertIn('user', result)
    
    def test_empty_endpoints_list(self):
        """Test with empty endpoints list"""
        result = build_swagger_idor_detection_prompt([])
        
        self.assertIn('system', result)
        self.assertIn('user', result)
        self.assertIn('Endpoints to analyze:', result['user'])
    
    def test_system_prompt_content(self):
        """Test system prompt content"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        system_lower = result['system'].lower()
        self.assertIn('api security expert', system_lower)
        self.assertIn('idor', system_lower)
        self.assertIn('json', system_lower)
    
    def test_user_prompt_contains_json_template(self):
        """Test that user prompt contains JSON template"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('"endpoint":', result['user'])
        self.assertIn('"detection":', result['user'])
        self.assertIn('"has_idor_potential"', result['user'])
    
    def test_user_prompt_contains_rules(self):
        """Test that user prompt contains detection rules"""
        endpoints = [
            {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {}
            }
        ]
        result = build_swagger_idor_detection_prompt(endpoints)
        
        self.assertIn('Rules:', result['user'])
        self.assertIn('PATH_PARAMETER', result['user'])
        self.assertIn('QUERY_PARAMETER', result['user'])
        self.assertIn('BODY_PARAMETER', result['user'])
        self.assertIn('NESTED_RESOURCE', result['user'])


class TestFormatParameters(unittest.TestCase):
    """Test _format_parameters function"""
    
    def test_empty_parameters(self):
        """Test with empty parameters list"""
        result = _format_parameters([])
        self.assertEqual(result, "  (none)")
    
    def test_single_parameter(self):
        """Test with single parameter"""
        parameters = [
            {
                'name': 'userId',
                'in': 'path',
                'type': 'string',
                'required': True
            }
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('userId', result)
        self.assertIn('path', result)
        self.assertIn('string', result)
        self.assertIn('required', result)
    
    def test_multiple_parameters(self):
        """Test with multiple parameters"""
        parameters = [
            {'name': 'userId', 'in': 'path', 'type': 'string', 'required': True},
            {'name': 'page', 'in': 'query', 'type': 'integer', 'required': False}
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('userId', result)
        self.assertIn('page', result)
        self.assertIn('path', result)
        self.assertIn('query', result)
    
    def test_optional_parameter(self):
        """Test with optional parameter"""
        parameters = [
            {
                'name': 'filter',
                'in': 'query',
                'type': 'string',
                'required': False
            }
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('filter', result)
        self.assertIn('optional', result)
    
    def test_parameter_with_schema_type(self):
        """Test parameter with type from schema"""
        parameters = [
            {
                'name': 'userId',
                'in': 'path',
                'schema': {'type': 'integer'},
                'required': True
            }
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('userId', result)
        self.assertIn('integer', result)
    
    def test_more_than_10_parameters(self):
        """Test that only first 10 parameters are shown"""
        parameters = [
            {'name': f'param{i}', 'in': 'query', 'type': 'string', 'required': False}
            for i in range(15)
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('param0', result)
        self.assertIn('param9', result)
        self.assertNotIn('param10', result)
        self.assertIn('... and 5 more', result)
    
    def test_parameter_without_type(self):
        """Test parameter without explicit type"""
        parameters = [
            {
                'name': 'userId',
                'in': 'path',
                'required': True
            }
        ]
        result = _format_parameters(parameters)
        
        self.assertIn('userId', result)
        # Should default to 'string' or handle gracefully
        self.assertIn('path', result)
    
    def test_parameter_with_none_values(self):
        """Test parameter with None values"""
        parameters = [
            {
                'name': None,
                'in': 'path',
                'type': 'string',
                'required': True
            }
        ]
        result = _format_parameters(parameters)
        
        # Should handle None gracefully
        self.assertIsInstance(result, str)
