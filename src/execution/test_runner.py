"""Unit tests for Runner - executing test cases from JSON"""

import unittest
from unittest.mock import Mock, patch

from .runner import Runner


class TestVariableResolution(unittest.TestCase):
    """Test variable resolution in URLs, headers, and bodies"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            user2_token='token_user2',
            verbose=False
        )
    
    def test_resolve_base_url(self):
        """Test resolving {{baseUrl}} variable"""
        url = '{{baseUrl}}/api/users'
        resolved = self.runner._resolve_variables(url, {})
        self.assertEqual(resolved, 'http://api.example.com/api/users')
    
    def test_resolve_user_tokens(self):
        """Test resolving user token variables"""
        url = '{{baseUrl}}/api/users/{{user1_token}}'
        resolved = self.runner._resolve_variables(url, {})
        self.assertIn('token_user1', resolved)
        
        header = 'Bearer {{user2_token}}'
        resolved_header = self.runner._resolve_variables(header, {})
        self.assertEqual(resolved_header, 'Bearer token_user2')
    
    def test_resolve_runtime_variables(self):
        """Test resolving variables extracted from setup steps"""
        self.runner.variables['orderId'] = 'order_789'
        url = '{{baseUrl}}/api/orders/{{orderId}}'
        resolved = self.runner._resolve_variables(url, {})
        self.assertIn('order_789', resolved)
    
    def test_resolve_test_case_variables(self):
        """Test resolving variables from test case variables dict"""
        test_vars = {'orderId': 'order_999'}
        url = '{{baseUrl}}/api/orders/{{orderId}}'
        resolved = self.runner._resolve_variables(url, test_vars)
        self.assertIn('order_999', resolved)
    
    def test_resolve_variable_priority(self):
        """Test that CLI args > runtime vars > test case vars"""
        # Runtime variable should override test case variable
        self.runner.variables['orderId'] = 'runtime_order'
        test_vars = {'orderId': 'test_order'}
        url = '{{baseUrl}}/api/orders/{{orderId}}'
        resolved = self.runner._resolve_variables(url, test_vars)
        self.assertIn('runtime_order', resolved)
        self.assertNotIn('test_order', resolved)
    
    def test_resolve_dict(self):
        """Test resolving variables in dictionary"""
        headers = {
            'Authorization': 'Bearer {{user1_token}}',
            'Accept': 'application/json'
        }
        resolved = self.runner._resolve_dict(headers, {})
        self.assertEqual(resolved['Authorization'], 'Bearer token_user1')
        self.assertEqual(resolved['Accept'], 'application/json')
    
    def test_resolve_nested_dict(self):
        """Test resolving variables in nested dictionary"""
        body = {
            'user': {
                'token': '{{user1_token}}',
                'name': 'test_user'
            }
        }
        resolved = self.runner._resolve_dict(body, {})
        self.assertEqual(resolved['user']['token'], 'token_user1')
        self.assertEqual(resolved['user']['name'], 'test_user')
    
    def test_resolve_unresolved_variable(self):
        """Test that unresolved variables remain unchanged"""
        url = '{{baseUrl}}/api/orders/{{unknownVar}}'
        resolved = self.runner._resolve_variables(url, {})
        self.assertIn('{{unknownVar}}', resolved)


class TestSetupExecution(unittest.TestCase):
    """Test setup step execution"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_from_array(self, mock_get):
        """Test extracting variable from array response"""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {'id': 'order_123', 'name': 'Order 1'},
            {'id': 'order_456', 'name': 'Order 2'}
        ]
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get user orders',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders',
                'headers': {'Authorization': 'Bearer {{user1_token}}'}
            },
            'extract': {
                'json_path': '$[0].id',
                'variable': 'orderId'
            }
        }]
        
        self.runner._execute_setup(setup, {})
        
        self.assertIn('orderId', self.runner.variables)
        self.assertEqual(self.runner.variables['orderId'], 'order_123')
        mock_get.assert_called_once()
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_from_object(self, mock_get):
        """Test extracting variable from object response"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'user_789', 'name': 'John'}
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Create user',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/users/me',
                'headers': {'Authorization': 'Bearer {{user1_token}}'}
            },
            'extract': {
                'json_path': '$.id',
                'variable': 'userId'
            }
        }]
        
        self.runner._execute_setup(setup, {})
        
        self.assertIn('userId', self.runner.variables)
        self.assertEqual(self.runner.variables['userId'], 'user_789')
    
    @patch('src.execution.runner.requests.post')
    def test_setup_post_request(self, mock_post):
        """Test POST request in setup"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'new_order_123'}
        mock_post.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Create order',
            'request': {
                'method': 'POST',
                'url': '{{baseUrl}}/api/orders',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'name': 'Test Order'}
            },
            'extract': {
                'json_path': '$.id',
                'variable': 'orderId'
            }
        }]
        
        self.runner._execute_setup(setup, {})
        
        # Verify POST was called with correct parameters
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        self.assertIn('json', call_args.kwargs)
        self.assertEqual(call_args.kwargs['json']['name'], 'Test Order')
    
    @patch('src.execution.runner.requests.get')
    def test_setup_non_200_response(self, mock_get):
        """Test setup handling non-200 responses"""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/999'
            }
        }]
        
        # Should not raise exception
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)


class TestTestCaseExecution(unittest.TestCase):
    """Test test case execution"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            user2_token='token_user2',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.get')
    def test_execute_test_case_vulnerable(self, mock_get):
        """Test executing a test case that finds vulnerability"""
        # Mock response indicating vulnerability (200 when should be 403)
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"id": "order_123", "userId": "456"}'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_1',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/{{orderId}}',
                'headers': {'Authorization': 'Bearer {{user2_token}}'}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'not_equals',
                    'expected': 200
                }
            ]
        }
        
        # Set up variable from previous setup
        self.runner.variables['orderId'] = 'order_123'
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'VULNERABLE')
        self.assertTrue(result['vulnerable'])
        self.assertEqual(result['http_status'], 200)
        mock_get.assert_called_once()
    
    @patch('src.execution.runner.requests.get')
    def test_execute_test_case_pass(self, mock_get):
        """Test executing a test case that passes"""
        # Mock response indicating security (403 when accessing other user's resource)
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.text = 'Forbidden'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_2',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/{{orderId}}',
                'headers': {'Authorization': 'Bearer {{user2_token}}'}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'not_equals',
                    'expected': 200
                }
            ]
        }
        
        self.runner.variables['orderId'] = 'order_123'
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'PASS')
        self.assertFalse(result['vulnerable'])
        self.assertEqual(result['http_status'], 403)
    
    @patch('src.execution.runner.requests.get')
    def test_assertion_status_code_in(self, mock_get):
        """Test status code 'in' operator"""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.text = 'Not Found'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_3',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/999',
                'headers': {'Authorization': 'Bearer {{user2_token}}'}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'in',
                    'expected': [403, 404]
                }
            ]
        }
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(len(result['failed_assertions']), 0)
    
    @patch('src.execution.runner.requests.get')
    def test_assertion_status_code_not_in(self, mock_get):
        """Test status code 'not_in' operator (should be vulnerable if 200)"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = 'OK'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_4',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/999',
                'headers': {'Authorization': 'Bearer {{user2_token}}'}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'not_in',
                    'expected': [200, 201]
                }
            ]
        }
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'VULNERABLE')
        self.assertTrue(result['vulnerable'])
    
    @patch('src.execution.runner.requests.get')
    def test_execute_test_case_no_request(self, mock_get):
        """Test test case with no request data"""
        test_case = {
            'id': 'test_error',
            'request': None
        }
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'ERROR')
        self.assertIn('No request', result['error'])
        mock_get.assert_not_called()
    
    @patch('src.execution.runner.requests.get')
    def test_execute_test_case_with_query_params(self, mock_get):
        """Test test case with query parameters"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{}'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_query',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'query': {'status': 'active', 'page': '1'}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        
        # Verify query params were passed
        call_args = mock_get.call_args
        self.assertIn('params', call_args.kwargs)
        self.assertEqual(call_args.kwargs['params']['status'], 'active')
        self.assertEqual(call_args.kwargs['params']['page'], '1')
    
    @patch('src.execution.runner.requests.post')
    def test_execute_test_case_post_with_body(self, mock_post):
        """Test POST request with body"""
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.text = '{"id": "new_order"}'
        mock_post.return_value = mock_response
        
        test_case = {
            'id': 'test_post',
            'request': {
                'method': 'POST',
                'url': '{{baseUrl}}/api/orders',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'name': 'New Order', 'amount': 100}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        
        # Verify body was passed
        call_args = mock_post.call_args
        self.assertIn('json', call_args.kwargs)
        self.assertEqual(call_args.kwargs['json']['name'], 'New Order')
    
    @patch('src.execution.runner.requests.get')
    def test_execute_test_case_request_exception(self, mock_get):
        """Test handling request exceptions"""
        import requests
        mock_get.side_effect = requests.exceptions.RequestException('Connection error')
        
        test_case = {
            'id': 'test_error',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders',
                'headers': {}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        
        self.assertEqual(result['status'], 'ERROR')
        self.assertIn('error', result)
        self.assertFalse(result['vulnerable'])


class TestRunTests(unittest.TestCase):
    """Test running multiple test cases"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            user2_token='token_user2',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.get')
    def test_run_multiple_tests(self, mock_get):
        """Test running multiple test cases"""
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.text = 'Forbidden'
        mock_get.return_value = mock_response
        
        test_cases = [
            {
                'id': 'test_1',
                'enabled': True,
                'request': {
                    'method': 'GET',
                    'url': '{{baseUrl}}/api/orders/1',
                    'headers': {'Authorization': 'Bearer {{user2_token}}'}
                },
                'assertions': [
                    {
                        'type': 'status_code',
                        'operator': 'not_equals',
                        'expected': 200
                    }
                ]
            },
            {
                'id': 'test_2',
                'enabled': True,
                'request': {
                    'method': 'GET',
                    'url': '{{baseUrl}}/api/users/1',
                    'headers': {'Authorization': 'Bearer {{user2_token}}'}
                },
                'assertions': [
                    {
                        'type': 'status_code',
                        'operator': 'not_equals',
                        'expected': 200
                    }
                ]
            }
        ]
        
        results = self.runner.run_tests(test_cases)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(mock_get.call_count, 2)
        self.assertEqual(results[0]['id'], 'test_1')
        self.assertEqual(results[1]['id'], 'test_2')
    
    @patch('src.execution.runner.requests.get')
    def test_run_tests_skip_disabled(self, mock_get):
        """Test that disabled test cases are skipped"""
        test_cases = [
            {
                'id': 'test_1',
                'enabled': True,
                'request': {
                    'method': 'GET',
                    'url': '{{baseUrl}}/api/orders/1',
                    'headers': {}
                },
                'assertions': []
            },
            {
                'id': 'test_2',
                'enabled': False,
                'request': {
                    'method': 'GET',
                    'url': '{{baseUrl}}/api/users/1',
                    'headers': {}
                },
                'assertions': []
            }
        ]
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{}'
        mock_get.return_value = mock_response
        
        results = self.runner.run_tests(test_cases)
        
        # Only one test should run
        self.assertEqual(len(results), 1)
        self.assertEqual(mock_get.call_count, 1)
        self.assertEqual(results[0]['id'], 'test_1')


class TestReportGeneration(unittest.TestCase):
    """Test report generation"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            verbose=False
        )
    
    def test_generate_report(self):
        """Test generating summary report"""
        self.runner.results = [
            {'id': 'test_1', 'status': 'VULNERABLE', 'vulnerable': True},
            {'id': 'test_2', 'status': 'PASS', 'vulnerable': False},
            {'id': 'test_3', 'status': 'PASS', 'vulnerable': False},
            {'id': 'test_4', 'status': 'ERROR', 'vulnerable': False}
        ]
        
        report = self.runner.generate_report()
        
        self.assertEqual(report['total_tests'], 4)
        self.assertEqual(report['vulnerable'], 1)
        self.assertEqual(report['passed'], 2)
        self.assertEqual(report['errors'], 1)
        self.assertEqual(len(report['results']), 4)


class TestFullFlow(unittest.TestCase):
    """Test full flow: setup + test case execution"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            user2_token='token_user2',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.get')
    @patch('src.execution.runner.requests.post')
    def test_full_flow_with_setup(self, mock_post, mock_get):
        """Test full flow with setup step and main request"""
        # Mock setup request (POST to create order)
        mock_setup_response = Mock()
        mock_setup_response.status_code = 200
        mock_setup_response.json.return_value = {'id': 'order_123', 'name': 'Test Order'}
        mock_post.return_value = mock_setup_response
        
        # Mock main request (GET to access order)
        mock_main_response = Mock()
        mock_main_response.status_code = 200  # Vulnerable!
        mock_main_response.text = '{"id": "order_123"}'
        mock_get.return_value = mock_main_response
        
        test_case = {
            'id': 'test_full_flow',
            'setup': [
                {
                    'type': 'http_request',
                    'name': 'Create order for user1',
                    'request': {
                        'method': 'POST',
                        'url': '{{baseUrl}}/api/orders',
                        'headers': {'Authorization': 'Bearer {{user1_token}}'},
                        'body': {'name': 'Test Order'}
                    },
                    'extract': {
                        'json_path': '$.id',
                        'variable': 'orderId'
                    }
                }
            ],
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/{{orderId}}',
                'headers': {'Authorization': 'Bearer {{user2_token}}'}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'not_equals',
                    'expected': 200
                }
            ]
        }
        
        result = self.runner._execute_test_case(test_case)
        
        # Verify setup extracted variable
        self.assertIn('orderId', self.runner.variables)
        self.assertEqual(self.runner.variables['orderId'], 'order_123')
        
        # Verify main request used extracted variable
        call_args = mock_get.call_args
        self.assertIn('order_123', str(call_args))
        
        # Verify vulnerability detected
        self.assertEqual(result['status'], 'VULNERABLE')
        self.assertTrue(result['vulnerable'])


class TestAdditionalMethods(unittest.TestCase):
    """Test additional HTTP methods and edge cases"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            user1_token='token_user1',
            user2_token='token_user2',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.put')
    def test_setup_put_request(self, mock_put):
        """Test PUT request in setup"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'updated_order'}
        mock_put.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Update order',
            'request': {
                'method': 'PUT',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'status': 'completed'}
            }
        }]
        
        self.runner._execute_setup(setup, {})
        mock_put.assert_called_once()
    
    @patch('src.execution.runner.requests.patch')
    def test_setup_patch_request(self, mock_patch):
        """Test PATCH request in setup"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'patched_order'}
        mock_patch.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Patch order',
            'request': {
                'method': 'PATCH',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'status': 'pending'}
            }
        }]
        
        self.runner._execute_setup(setup, {})
        mock_patch.assert_called_once()
    
    @patch('src.execution.runner.requests.delete')
    def test_setup_delete_request(self, mock_delete):
        """Test DELETE request in setup"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_delete.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Delete order',
            'request': {
                'method': 'DELETE',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'}
            }
        }]
        
        self.runner._execute_setup(setup, {})
        mock_delete.assert_called_once()
    
    def test_setup_unsupported_method(self):
        """Test unsupported HTTP method in setup"""
        setup = [{
            'type': 'http_request',
            'name': 'Unsupported method',
            'request': {
                'method': 'HEAD',
                'url': '{{baseUrl}}/api/orders'
            }
        }]
        
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.put')
    def test_execute_test_case_put(self, mock_put):
        """Test PUT request in test case execution"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"id": "updated"}'
        mock_put.return_value = mock_response
        
        test_case = {
            'id': 'test_put',
            'request': {
                'method': 'PUT',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'status': 'completed'}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'PASS')
        mock_put.assert_called_once()
    
    @patch('src.execution.runner.requests.patch')
    def test_execute_test_case_patch(self, mock_patch):
        """Test PATCH request in test case execution"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"id": "patched"}'
        mock_patch.return_value = mock_response
        
        test_case = {
            'id': 'test_patch',
            'request': {
                'method': 'PATCH',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'},
                'body': {'status': 'pending'}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'PASS')
        mock_patch.assert_called_once()
    
    @patch('src.execution.runner.requests.delete')
    def test_execute_test_case_delete(self, mock_delete):
        """Test DELETE request in test case execution"""
        mock_response = Mock()
        mock_response.status_code = 204
        mock_response.text = ''
        mock_delete.return_value = mock_response
        
        test_case = {
            'id': 'test_delete',
            'request': {
                'method': 'DELETE',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {'Authorization': 'Bearer {{user1_token}}'}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'PASS')
        mock_delete.assert_called_once()
    
    def test_execute_test_case_unsupported_method(self):
        """Test unsupported HTTP method in test case execution"""
        test_case = {
            'id': 'test_unsupported',
            'request': {
                'method': 'HEAD',
                'url': '{{baseUrl}}/api/orders/1',
                'headers': {}
            },
            'assertions': []
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'ERROR')
        self.assertIn('Unsupported HTTP method', result['error'])


class TestAdditionalAssertions(unittest.TestCase):
    """Test additional assertion operators"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            verbose=False
        )
    
    @patch('src.execution.runner.requests.get')
    def test_assertion_status_code_equals(self, mock_get):
        """Test status code 'equals' operator"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = 'OK'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_equals',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders',
                'headers': {}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'equals',
                    'expected': 200
                }
            ]
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(len(result['failed_assertions']), 0)
    
    @patch('src.execution.runner.requests.get')
    def test_assertion_status_code_equals_fail(self, mock_get):
        """Test status code 'equals' operator when status doesn't match"""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.text = 'Not Found'
        mock_get.return_value = mock_response
        
        test_case = {
            'id': 'test_equals_fail',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/999',
                'headers': {}
            },
            'assertions': [
                {
                    'type': 'status_code',
                    'operator': 'equals',
                    'expected': 200,
                    'message': 'Should return 200'
                }
            ]
        }
        
        result = self.runner._execute_test_case(test_case)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(len(result['failed_assertions']), 1)


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and error handling"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.runner = Runner(
            base_url='http://api.example.com',
            verbose=False
        )
    
    def test_resolve_variables_non_string(self):
        """Test resolving variables with non-string input"""
        result = self.runner._resolve_variables(123, {})
        self.assertEqual(result, 123)
        
        result = self.runner._resolve_variables(None, {})
        self.assertIsNone(result)
    
    def test_resolve_dict_non_dict(self):
        """Test resolving dict with non-dict input"""
        result = self.runner._resolve_dict("not a dict", {})
        self.assertEqual(result, "not a dict")
        
        result = self.runner._resolve_dict(None, {})
        self.assertIsNone(result)
    
    def test_resolve_dict_with_list(self):
        """Test resolving dict with list values"""
        data = {
            'items': ['item1', '{{baseUrl}}/item2'],
            'count': 2
        }
        resolved = self.runner._resolve_dict(data, {})
        self.assertEqual(resolved['items'][0], 'item1')
        self.assertEqual(resolved['items'][1], 'http://api.example.com/item2')
        self.assertEqual(resolved['count'], 2)
    
    def test_resolve_dict_skip_empty_authorization(self):
        """Test that Authorization header is skipped when token is not available"""
        headers = {
            'Authorization': 'Bearer {{user1_token}}',
            'Accept': 'application/json'
        }
        # Create runner without tokens
        runner = Runner(base_url='http://api.example.com', verbose=False)
        resolved = runner._resolve_dict(headers, {})
        # Authorization should be skipped
        self.assertNotIn('Authorization', resolved)
        self.assertIn('Accept', resolved)
    
    def test_execute_test_case_with_variables(self):
        """Test test case with variables section"""
        test_case = {
            'id': 'test_with_vars',
            'variables': {
                'orderId': 'order_from_vars'
            },
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/{{orderId}}',
                'headers': {}
            },
            'assertions': []
        }
        
        # Variables should be initialized
        self.runner._execute_test_case(test_case)
        self.assertIn('orderId', self.runner.variables)
        self.assertEqual(self.runner.variables['orderId'], 'order_from_vars')
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_error_handling(self, mock_get):
        """Test error handling when extraction fails"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError('Invalid JSON')
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/1'
            },
            'extract': {
                'json_path': '$.id',
                'variable': 'orderId'
            }
        }]
        
        # Should not raise exception
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.get')
    def test_setup_request_exception(self, mock_get):
        """Test handling request exceptions in setup"""
        import requests
        mock_get.side_effect = requests.exceptions.RequestException('Network error')
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/1'
            }
        }]
        
        # Should not raise exception
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_array_with_field(self, mock_get):
        """Test extracting from array with field access"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [
            {'id': 'order_1', 'name': 'Order 1'},
            {'id': 'order_2', 'name': 'Order 2'}
        ]
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get orders',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders'
            },
            'extract': {
                'json_path': '$[0].name',
                'variable': 'orderName'
            }
        }]
        
        self.runner._execute_setup(setup, {})
        self.assertIn('orderName', self.runner.variables)
        self.assertEqual(self.runner.variables['orderName'], 'Order 1')
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_array_index_out_of_range(self, mock_get):
        """Test extracting from array when index is out of range"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = [{'id': 'order_1'}]
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get orders',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders'
            },
            'extract': {
                'json_path': '$[5].id',
                'variable': 'orderId'
            }
        }]
        
        # Should not crash, just not extract
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_response_not_list(self, mock_get):
        """Test extracting from array when response is not a list"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': 'order_1'}
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/1'
            },
            'extract': {
                'json_path': '$[0].id',
                'variable': 'orderId'
            }
        }]
        
        # Should not crash
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_response_not_dict(self, mock_get):
        """Test extracting from object when response is not a dict"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = ['not', 'a', 'dict']
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/1'
            },
            'extract': {
                'json_path': '$.id',
                'variable': 'orderId'
            }
        }]
        
        # Should not crash
        result = self.runner._execute_setup(setup, {})
        self.assertIsInstance(result, dict)
    
    @patch('src.execution.runner.requests.get')
    def test_setup_extract_empty_value(self, mock_get):
        """Test extracting empty/null value"""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'id': None}
        mock_get.return_value = mock_response
        
        setup = [{
            'type': 'http_request',
            'name': 'Get order',
            'request': {
                'method': 'GET',
                'url': '{{baseUrl}}/api/orders/1'
            },
            'extract': {
                'json_path': '$.id',
                'variable': 'orderId'
            }
        }]
        
        self.runner._execute_setup(setup, {})
        self.assertIn('orderId', self.runner.variables)
        self.assertEqual(self.runner.variables['orderId'], '')


class TestInitialization(unittest.TestCase):
    """Test Runner initialization"""
    
    def test_init_with_empty_base_url(self):
        """Test initialization with empty base_url uses settings"""
        runner = Runner(base_url='', verbose=False)
        # Should not crash, uses default from settings
        self.assertIsNotNone(runner.base_url)
    
    def test_init_base_url_stripping(self):
        """Test that base_url has trailing slash stripped"""
        runner = Runner(base_url='http://api.example.com/', verbose=False)
        self.assertEqual(runner.base_url, 'http://api.example.com')


if __name__ == '__main__':
    unittest.main()

