"""Unit tests for ai_test_case_generator.py"""

import unittest
from unittest.mock import Mock, patch, MagicMock

from .ai_test_case_generator import AITestCaseGenerator


class TestAITestCaseGeneratorInit(unittest.TestCase):
    """Test AITestCaseGenerator initialization"""
    
    def test_init_with_client_only(self):
        """Test initialization with only client"""
        mock_client = Mock()
        generator = AITestCaseGenerator(mock_client)
        
        self.assertEqual(generator.client, mock_client)
        self.assertEqual(generator.available_endpoints, [])
    
    def test_init_with_client_and_endpoints(self):
        """Test initialization with client and available endpoints"""
        mock_client = Mock()
        endpoints = [
            {'method': 'GET', 'path': '/api/users'},
            {'method': 'POST', 'path': '/api/login'}
        ]
        generator = AITestCaseGenerator(mock_client, available_endpoints=endpoints)
        
        self.assertEqual(generator.client, mock_client)
        self.assertEqual(len(generator.available_endpoints), 2)
        self.assertEqual(generator.available_endpoints, endpoints)
    
    def test_init_with_none_endpoints(self):
        """Test initialization with None endpoints defaults to empty list"""
        mock_client = Mock()
        generator = AITestCaseGenerator(mock_client, available_endpoints=None)
        
        self.assertEqual(generator.client, mock_client)
        self.assertEqual(generator.available_endpoints, [])


class TestBuildPve(unittest.TestCase):
    """Test _build_pve method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_client = Mock()
        self.generator = AITestCaseGenerator(self.mock_client)
    
    def test_basic_pve_from_endpoint_and_detection(self):
        """Test building PVE from basic endpoint and detection"""
        endpoint = {
            'method': 'GET',
            'path': '/api/users/{userId}',
            'operation': {}
        }
        detection = {
            'requires_auth': True,
            'idor_types': ['PATH_PARAMETER']
        }
        
        pve = self.generator._build_pve(endpoint, detection)
        
        self.assertEqual(pve['method'], 'GET')
        self.assertEqual(pve['path'], '/api/users/{userId}')
        self.assertEqual(pve['requires_auth'], True)
        self.assertEqual(pve['issue_type'], 'IDOR')  # Default
        self.assertEqual(pve['subtypes'], ['PATH_PARAMETER'])
    
    def test_pve_with_explicit_issue_type(self):
        """Test building PVE with explicit issue_type in detection"""
        endpoint = {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}}
        detection = {
            'requires_auth': False,
            'issue_type': 'BOLA',
            'subtypes': ['PATH_PARAMETER']
        }
        
        pve = self.generator._build_pve(endpoint, detection)
        
        self.assertEqual(pve['issue_type'], 'BOLA')
        self.assertEqual(pve['subtypes'], ['PATH_PARAMETER'])
    
    def test_pve_with_no_idor_types(self):
        """Test building PVE when idor_types is missing"""
        endpoint = {'method': 'GET', 'path': '/api/users', 'operation': {}}
        detection = {'requires_auth': False}
        
        pve = self.generator._build_pve(endpoint, detection)
        
        self.assertEqual(pve['subtypes'], [])
        self.assertEqual(pve['issue_type'], 'IDOR')
    
    def test_pve_prefers_subtypes_over_idor_types(self):
        """Test that subtypes is preferred over idor_types"""
        endpoint = {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}}
        detection = {
            'requires_auth': True,
            'subtypes': ['SUBTYPES_VALUE'],
            'idor_types': ['IDOR_TYPES_VALUE']
        }
        
        pve = self.generator._build_pve(endpoint, detection)
        
        self.assertEqual(pve['subtypes'], ['SUBTYPES_VALUE'])


class TestGenerateTestCases(unittest.TestCase):
    """Test generate_test_cases method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.mock_client = Mock()
        self.generator = AITestCaseGenerator(self.mock_client)
    
    def test_generate_single_test_case(self):
        """Test generating a single test case"""
        ai_response = {
            'version': '1.0',
            'test_cases': [
                {
                    'id': 'test_1',
                    'name': 'Test Case 1',
                    'request': {'method': 'GET', 'url': '/api/users/{{userId}}'}
                }
            ]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {
                    'method': 'GET',
                    'path': '/api/users/{userId}',
                    'operation': {}
                },
                'detection': {
                    'idor_types': ['PATH_PARAMETER'],
                    'requires_auth': True
                },
                'base_path': '/api/v1'
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 1)
        self.assertEqual(result['test_cases'][0]['id'], 'test_1')
        self.assertEqual(result['test_cases'][0]['metadata']['idor_type'], 'PATH_PARAMETER')
        self.assertEqual(result['test_cases'][0]['metadata']['endpoint']['method'], 'GET')
        self.mock_client.generate_test_case.assert_called_once()
        
        # Verify that the client was called with PVE and available_endpoints
        call_args = self.mock_client.generate_test_case.call_args
        pve_arg = call_args[0][0]
        endpoints_arg = call_args[0][1]
        self.assertEqual(pve_arg['method'], 'GET')
        self.assertEqual(pve_arg['path'], '/api/users/{userId}')
        self.assertEqual(endpoints_arg, [])  # No available_endpoints set in generator
    
    def test_generate_multiple_test_cases(self):
        """Test generating multiple test cases"""
        self.mock_client.generate_test_case.side_effect = [
            {'version': '1.0', 'test_cases': [{'id': 'test_1', 'name': 'Test 1'}]},
            {'version': '1.0', 'test_cases': [{'id': 'test_2', 'name': 'Test 2'}]}
        ]
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False},
                'base_path': '/api'
            },
            {
                'endpoint': {'method': 'POST', 'path': '/api/orders', 'operation': {}},
                'detection': {'idor_types': ['BODY_PARAMETER'], 'requires_auth': True}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        self.assertEqual(len(result['test_cases']), 2)
        self.assertEqual(self.mock_client.generate_test_case.call_count, 2)
    
    def test_generate_test_case_missing_metadata(self):
        """Test generating test case when AI response is missing metadata"""
        ai_response = {
            'version': '1.0',
            'test_cases': [
                {'id': 'test_1', 'name': 'Test Case'}
            ]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        self.assertIn('metadata', result['test_cases'][0])
        self.assertEqual(result['test_cases'][0]['metadata']['idor_type'], 'PATH_PARAMETER')
        self.assertEqual(result['test_cases'][0]['metadata']['endpoint']['method'], 'GET')
    
    def test_generate_test_case_ai_error_handling(self):
        """Test that AI errors are handled gracefully"""
        self.mock_client.generate_test_case.side_effect = Exception("AI API error")
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        # Should return empty test cases list, not crash
        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 0)
    
    def test_generate_test_case_partial_failure(self):
        """Test that partial failures don't stop other test case generation"""
        self.mock_client.generate_test_case.side_effect = [
            Exception("AI API error"),
            {'version': '1.0', 'test_cases': [{'id': 'test_2', 'name': 'Test 2'}]}
        ]
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False}
            },
            {
                'endpoint': {'method': 'POST', 'path': '/api/orders', 'operation': {}},
                'detection': {'idor_types': ['BODY_PARAMETER'], 'requires_auth': True}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        # Should have one successful test case
        self.assertEqual(len(result['test_cases']), 1)
        self.assertEqual(result['test_cases'][0]['id'], 'test_2')
    
    def test_generate_empty_endpoints_list(self):
        """Test generating test cases from empty list"""
        result = self.generator.generate_test_cases([])
        
        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 0)
        self.mock_client.generate_test_case.assert_not_called()
    
    def test_generate_test_case_with_default_idor_type(self):
        """Test generating test case with default IDOR type when missing"""
        ai_response = {
            'version': '1.0',
            'test_cases': [{'id': 'test_1'}]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'requires_auth': False}  # Missing idor_types
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        self.assertEqual(result['test_cases'][0]['metadata']['idor_type'], 'UNKNOWN')
    
    def test_generate_test_case_preserves_existing_metadata(self):
        """Test that existing metadata is preserved"""
        ai_response = {
            'version': '1.0',
            'test_cases': [
                {
                    'id': 'test_1',
                    'metadata': {
                        'custom_field': 'custom_value',
                        'idor_type': 'CUSTOM_TYPE'  # This should be preserved (setdefault won't overwrite)
                    }
                }
            ]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        # Custom field should be preserved
        self.assertEqual(result['test_cases'][0]['metadata']['custom_field'], 'custom_value')
        # idor_type from AI response should be preserved (setdefault only sets if missing)
        self.assertEqual(result['test_cases'][0]['metadata']['idor_type'], 'CUSTOM_TYPE')
    
    def test_generate_test_case_with_available_endpoints(self):
        """Test that available_endpoints are passed to AI client"""
        available_endpoints = [
            {'method': 'POST', 'path': '/api/login', 'operation': {'summary': 'Login'}},
            {'method': 'GET', 'path': '/api/orders', 'operation': {'summary': 'List orders'}},
        ]
        generator = AITestCaseGenerator(self.mock_client, available_endpoints=available_endpoints)
        
        ai_response = {
            'version': '1.0',
            'test_cases': [{'id': 'test_1'}]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': True}
            }
        ]
        
        result = generator.generate_test_cases(idor_endpoints)
        
        # Verify that the client was called with PVE and available_endpoints
        call_args = self.mock_client.generate_test_case.call_args
        endpoints_arg = call_args[0][1]
        self.assertEqual(len(endpoints_arg), 2)
        self.assertEqual(endpoints_arg[0]['path'], '/api/login')
    
    def test_generate_test_case_with_empty_test_cases_array(self):
        """Test handling when AI returns empty test_cases array"""
        ai_response = {
            'version': '1.0',
            'test_cases': []
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'idor_types': ['PATH_PARAMETER'], 'requires_auth': False}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        self.assertEqual(result['version'], '1.0')
        self.assertEqual(len(result['test_cases']), 0)
    
    def test_generate_test_case_generic_metadata(self):
        """Test that generic vulnerability metadata is set"""
        ai_response = {
            'version': '1.0',
            'test_cases': [{'id': 'test_1'}]
        }
        self.mock_client.generate_test_case.return_value = ai_response
        
        idor_endpoints = [
            {
                'endpoint': {'method': 'GET', 'path': '/api/users/{userId}', 'operation': {}},
                'detection': {'issue_type': 'BOLA', 'subtypes': ['PATH_PARAMETER'], 'requires_auth': True}
            }
        ]
        
        result = self.generator.generate_test_cases(idor_endpoints)
        
        metadata = result['test_cases'][0]['metadata']
        self.assertEqual(metadata['vulnerability_type'], 'BOLA')
        self.assertEqual(metadata['vulnerability_subtype'], 'PATH_PARAMETER')
        # Backward-compatible idor_type should also be set
        self.assertEqual(metadata['idor_type'], 'PATH_PARAMETER')
