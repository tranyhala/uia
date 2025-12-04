"""Unit tests for SwaggerParser"""

import unittest
import os
import json
from .swagger_parser import SwaggerParser


class TestSwaggerParserInitialization(unittest.TestCase):
    """Test SwaggerParser initialization and version detection"""
    
    def test_init_swagger_2_0(self):
        """Test initialization with Swagger 2.0 spec"""
        spec = {
            "swagger": "2.0",
            "info": {"title": "Test API"},
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.openapi_version, "2.0")
        self.assertEqual(parser.spec, spec)
    
    def test_init_openapi_3_0(self):
        """Test initialization with OpenAPI 3.0 spec"""
        spec = {
            "openapi": "3.0.0",
            "info": {"title": "Test API"},
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.openapi_version, "3.0")
        self.assertEqual(parser.spec, spec)
    
    def test_init_unknown_version(self):
        """Test initialization with unknown version raises error"""
        spec = {
            "info": {"title": "Test API"},
            "paths": {}
        }
        with self.assertRaises(ValueError) as context:
            SwaggerParser(spec)
        self.assertIn("Unknown OpenAPI/Swagger version", str(context.exception))


class TestGetBasePath(unittest.TestCase):
    """Test get_base_path method"""
    
    def test_get_base_path_swagger_2_0(self):
        """Test getting base path from Swagger 2.0"""
        spec = {
            "swagger": "2.0",
            "basePath": "/api/v1",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.get_base_path(), "/api/v1")
    
    def test_get_base_path_swagger_2_0_empty(self):
        """Test getting empty base path from Swagger 2.0"""
        spec = {
            "swagger": "2.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.get_base_path(), "")
    
    def test_get_base_path_openapi_3_0(self):
        """Test getting base path from OpenAPI 3.0"""
        spec = {
            "openapi": "3.0.0",
            "servers": [
                {"url": "https://api.example.com/api/v1"}
            ],
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.get_base_path(), "/api/v1")
    
    def test_get_base_path_openapi_3_0_no_servers(self):
        """Test getting base path from OpenAPI 3.0 without servers"""
        spec = {
            "openapi": "3.0.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.get_base_path(), "")
    
    def test_get_base_path_openapi_3_0_empty_servers(self):
        """Test getting base path from OpenAPI 3.0 with empty servers"""
        spec = {
            "openapi": "3.0.0",
            "servers": [],
            "paths": {}
        }
        parser = SwaggerParser(spec)
        self.assertEqual(parser.get_base_path(), "")


class TestGetAllEndpoints(unittest.TestCase):
    """Test get_all_endpoints method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.spec_2_0 = {
            "swagger": "2.0",
            "paths": {
                "/users/{userId}": {
                    "get": {
                        "operationId": "getUser",
                        "summary": "Get user",
                        "parameters": [
                            {
                                "name": "userId",
                                "in": "path",
                                "required": True,
                                "type": "string"
                            }
                        ]
                    },
                    "put": {
                        "operationId": "updateUser",
                        "summary": "Update user"
                    }
                },
                "/orders": {
                    "get": {
                        "operationId": "getOrders",
                        "summary": "Get orders"
                    }
                }
            }
        }
    
    def test_get_all_endpoints_basic(self):
        """Test getting all endpoints"""
        parser = SwaggerParser(self.spec_2_0)
        endpoints = parser.get_all_endpoints()
        
        self.assertEqual(len(endpoints), 3)
        
        # Check GET /users/{userId}
        get_user = next(e for e in endpoints if e['method'] == 'GET' and e['path'] == '/users/{userId}')
        self.assertEqual(get_user['operation_id'], "getUser")
        self.assertEqual(get_user['summary'], "Get user")
        self.assertEqual(get_user['method'], "GET")
        
        # Check PUT /users/{userId}
        put_user = next(e for e in endpoints if e['method'] == 'PUT' and e['path'] == '/users/{userId}')
        self.assertEqual(put_user['operation_id'], "updateUser")
        
        # Check GET /orders
        get_orders = next(e for e in endpoints if e['method'] == 'GET' and e['path'] == '/orders')
        self.assertEqual(get_orders['operation_id'], "getOrders")
    
    def test_get_all_endpoints_empty_paths(self):
        """Test getting endpoints from empty paths"""
        spec = {
            "swagger": "2.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        endpoints = parser.get_all_endpoints()
        self.assertEqual(len(endpoints), 0)
    
    def test_get_all_endpoints_skip_ref(self):
        """Test that endpoints with $ref are skipped"""
        spec = {
            "swagger": "2.0",
            "paths": {
                "/test": {
                    "$ref": "#/components/pathItems/Test"
                },
                "/users": {
                    "get": {
                        "operationId": "getUsers"
                    }
                }
            }
        }
        parser = SwaggerParser(spec)
        endpoints = parser.get_all_endpoints()
        self.assertEqual(len(endpoints), 1)
        self.assertEqual(endpoints[0]['path'], "/users")
    
    def test_get_all_endpoints_openapi_3_0(self):
        """Test getting endpoints from OpenAPI 3.0"""
        spec = {
            "openapi": "3.0.0",
            "paths": {
                "/users/{id}": {
                    "get": {
                        "operationId": "getUser",
                        "requestBody": {
                            "content": {
                                "application/json": {
                                    "schema": {"type": "object"}
                                }
                            }
                        }
                    }
                }
            }
        }
        parser = SwaggerParser(spec)
        endpoints = parser.get_all_endpoints()
        self.assertEqual(len(endpoints), 1)
        self.assertIn('request_body', endpoints[0])


class TestGetPathParameters(unittest.TestCase):
    """Test get_path_parameters method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.spec = {
            "swagger": "2.0",
            "paths": {}
        }
        self.parser = SwaggerParser(self.spec)
    
    def test_get_path_parameters_single(self):
        """Test getting single path parameter"""
        endpoint = {
            "path": "/users/{userId}",
            "parameters": [
                {
                    "name": "userId",
                    "in": "path",
                    "required": True,
                    "type": "string"
                }
            ]
        }
        params = self.parser.get_path_parameters(endpoint)
        
        self.assertEqual(len(params), 1)
        self.assertEqual(params[0]['name'], "userId")
        self.assertEqual(params[0]['in'], "path")
        self.assertTrue(params[0]['required'])
    
    def test_get_path_parameters_multiple(self):
        """Test getting multiple path parameters"""
        endpoint = {
            "path": "/users/{userId}/orders/{orderId}",
            "parameters": [
                {
                    "name": "userId",
                    "in": "path",
                    "required": True
                },
                {
                    "name": "orderId",
                    "in": "path",
                    "required": True
                }
            ]
        }
        params = self.parser.get_path_parameters(endpoint)
        
        self.assertEqual(len(params), 2)
        param_names = [p['name'] for p in params]
        self.assertIn("userId", param_names)
        self.assertIn("orderId", param_names)
    
    def test_get_path_parameters_without_definition(self):
        """Test getting path parameters without parameter definition"""
        endpoint = {
            "path": "/users/{userId}",
            "parameters": []
        }
        params = self.parser.get_path_parameters(endpoint)
        
        self.assertEqual(len(params), 1)
        self.assertEqual(params[0]['name'], "userId")
        self.assertTrue(params[0]['required'])  # Default to required
    
    def test_get_path_parameters_no_params(self):
        """Test getting path parameters from path without params"""
        endpoint = {
            "path": "/users",
            "parameters": []
        }
        params = self.parser.get_path_parameters(endpoint)
        self.assertEqual(len(params), 0)


class TestGetQueryParameters(unittest.TestCase):
    """Test get_query_parameters method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.spec = {
            "swagger": "2.0",
            "paths": {}
        }
        self.parser = SwaggerParser(self.spec)
    
    def test_get_query_parameters_single(self):
        """Test getting single query parameter"""
        endpoint = {
            "parameters": [
                {
                    "name": "status",
                    "in": "query",
                    "required": False,
                    "type": "string"
                }
            ]
        }
        params = self.parser.get_query_parameters(endpoint)
        
        self.assertEqual(len(params), 1)
        self.assertEqual(params[0]['name'], "status")
        self.assertEqual(params[0]['in'], "query")
        self.assertFalse(params[0]['required'])
    
    def test_get_query_parameters_multiple(self):
        """Test getting multiple query parameters"""
        endpoint = {
            "parameters": [
                {
                    "name": "status",
                    "in": "query",
                    "required": False
                },
                {
                    "name": "userId",
                    "in": "query",
                    "required": True
                },
                {
                    "name": "orderId",
                    "in": "path",
                    "required": True
                }
            ]
        }
        params = self.parser.get_query_parameters(endpoint)
        
        self.assertEqual(len(params), 2)
        param_names = [p['name'] for p in params]
        self.assertIn("status", param_names)
        self.assertIn("userId", param_names)
        self.assertNotIn("orderId", param_names)  # path param not included
    
    def test_get_query_parameters_empty(self):
        """Test getting query parameters from endpoint without query params"""
        endpoint = {
            "parameters": [
                {
                    "name": "orderId",
                    "in": "path",
                    "required": True
                }
            ]
        }
        params = self.parser.get_query_parameters(endpoint)
        self.assertEqual(len(params), 0)


class TestGetRequestBodyIds(unittest.TestCase):
    """Test get_request_body_ids method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.spec_2_0 = {
            "swagger": "2.0",
            "definitions": {
                "Order": {
                    "type": "object",
                    "properties": {
                        "orderId": {"type": "string"},
                        "userId": {"type": "string"},
                        "items": {"type": "array"}
                    }
                }
            },
            "paths": {}
        }
        self.parser_2_0 = SwaggerParser(self.spec_2_0)
    
    def test_get_request_body_ids_swagger_2_0(self):
        """Test getting request body IDs from Swagger 2.0"""
        endpoint = {
            "parameters": [
                {
                    "name": "body",
                    "in": "body",
                    "schema": {
                        "type": "object",
                        "properties": {
                            "userId": {"type": "string"},
                            "orderId": {"type": "string"}
                        }
                    }
                }
            ]
        }
        ids = self.parser_2_0.get_request_body_ids(endpoint)
        # Should extract ID-like fields
        self.assertIsInstance(ids, list)
    
    def test_get_request_body_ids_swagger_2_0_with_ref(self):
        """Test getting request body IDs with $ref in Swagger 2.0"""
        endpoint = {
            "parameters": [
                {
                    "name": "body",
                    "in": "body",
                    "schema": {
                        "$ref": "#/definitions/Order"
                    }
                }
            ]
        }
        ids = self.parser_2_0.get_request_body_ids(endpoint)
        self.assertIsInstance(ids, list)
    
    def test_get_request_body_ids_openapi_3_0(self):
        """Test getting request body IDs from OpenAPI 3.0"""
        spec = {
            "openapi": "3.0.0",
            "components": {
                "schemas": {
                    "Order": {
                        "type": "object",
                        "properties": {
                            "orderId": {"type": "string"}
                        }
                    }
                }
            },
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        endpoint = {
            "request_body": {
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "properties": {
                                "userId": {"type": "string"}
                            }
                        }
                    }
                }
            }
        }
        ids = parser.get_request_body_ids(endpoint)
        self.assertIsInstance(ids, list)
    
    def test_get_request_body_ids_no_body(self):
        """Test getting request body IDs from endpoint without body"""
        endpoint = {
            "parameters": []
        }
        ids = self.parser_2_0.get_request_body_ids(endpoint)
        self.assertEqual(len(ids), 0)


class TestResolveReference(unittest.TestCase):
    """Test _resolve_reference method"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.spec = {
            "swagger": "2.0",
            "definitions": {
                "Order": {
                    "type": "object",
                    "properties": {
                        "orderId": {"type": "string"}
                    }
                }
            },
            "paths": {}
        }
        self.parser = SwaggerParser(self.spec)
    
    def test_resolve_reference_swagger_2_0(self):
        """Test resolving reference in Swagger 2.0"""
        resolved = self.parser._resolve_reference("#/definitions/Order")
        self.assertIsInstance(resolved, dict)
        self.assertEqual(resolved["type"], "object")
        self.assertIn("properties", resolved)
    
    def test_resolve_reference_openapi_3_0(self):
        """Test resolving reference in OpenAPI 3.0"""
        spec = {
            "openapi": "3.0.0",
            "components": {
                "schemas": {
                    "User": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"}
                        }
                    }
                }
            },
            "paths": {}
        }
        parser = SwaggerParser(spec)
        resolved = parser._resolve_reference("#/components/schemas/User")
        self.assertIsInstance(resolved, dict)
        self.assertEqual(resolved["type"], "object")
    
    def test_resolve_reference_invalid(self):
        """Test resolving invalid reference"""
        resolved = self.parser._resolve_reference("#/definitions/NonExistent")
        self.assertEqual(resolved, {})
    
    def test_resolve_reference_not_starting_with_hash(self):
        """Test resolving reference not starting with #"""
        resolved = self.parser._resolve_reference("definitions/Order")
        self.assertEqual(resolved, {})


class TestRequiresAuthentication(unittest.TestCase):
    """Test requires_authentication method"""
    
    def test_requires_auth_endpoint_level(self):
        """Test endpoint-level security requirement"""
        spec = {
            "swagger": "2.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        endpoint = {
            "security": [
                {"Bearer": []}
            ]
        }
        self.assertTrue(parser.requires_authentication(endpoint))
    
    def test_requires_auth_global_level(self):
        """Test global security requirement"""
        spec = {
            "swagger": "2.0",
            "security": [
                {"Bearer": []}
            ],
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        endpoint = {}
        self.assertTrue(parser.requires_authentication(endpoint))
    
    def test_requires_auth_endpoint_overrides(self):
        """Test endpoint-level security overrides global"""
        spec = {
            "swagger": "2.0",
            "security": [
                {"Bearer": []}
            ],
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        # Endpoint with security (overrides global)
        endpoint_with_auth = {
            "security": [
                {"Bearer": []}
            ]
        }
        self.assertTrue(parser.requires_authentication(endpoint_with_auth))
        
        # Endpoint without security (uses global)
        endpoint_no_auth = {}
        self.assertTrue(parser.requires_authentication(endpoint_no_auth))
    
    def test_no_auth_required(self):
        """Test endpoint without authentication requirement"""
        spec = {
            "swagger": "2.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        endpoint = {}
        self.assertFalse(parser.requires_authentication(endpoint))
    
    def test_empty_security_array(self):
        """Test endpoint with empty security array"""
        spec = {
            "swagger": "2.0",
            "paths": {}
        }
        parser = SwaggerParser(spec)
        
        endpoint = {
            "security": []
        }
        self.assertFalse(parser.requires_authentication(endpoint))


class TestSwaggerParserWithRealExample(unittest.TestCase):
    """Test SwaggerParser with real example file"""
    
    def setUp(self):
        """Set up test fixtures"""
        example_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            'examples', 'example_swagger.json'
        )
        with open(example_file, 'r', encoding='utf-8') as f:
            self.spec = json.load(f)
        self.parser = SwaggerParser(self.spec)
    
    def test_parse_example_swagger(self):
        """Test parsing example Swagger file"""
        self.assertEqual(self.parser.openapi_version, "2.0")
        self.assertEqual(self.parser.get_base_path(), "/api/v1")
    
    def test_get_endpoints_from_example(self):
        """Test getting endpoints from example file"""
        endpoints = self.parser.get_all_endpoints()
        self.assertGreater(len(endpoints), 0)
        
        # Check for expected endpoints
        endpoint_paths = [e['path'] for e in endpoints]
        self.assertIn('/auth/login', endpoint_paths)
        self.assertIn('/orders', endpoint_paths)
        self.assertIn('/orders/{orderId}', endpoint_paths)
    
    def test_get_path_parameters_from_example(self):
        """Test getting path parameters from example endpoints"""
        endpoints = self.parser.get_all_endpoints()
        order_endpoint = next(
            e for e in endpoints 
            if e['path'] == '/orders/{orderId}' and e['method'] == 'GET'
        )
        
        params = self.parser.get_path_parameters(order_endpoint)
        self.assertEqual(len(params), 1)
        self.assertEqual(params[0]['name'], 'orderId')
        self.assertTrue(params[0]['required'])
    
    def test_requires_auth_from_example(self):
        """Test authentication requirement from example"""
        endpoints = self.parser.get_all_endpoints()
        
        # All endpoints should require auth (global security)
        for endpoint in endpoints:
            self.assertTrue(self.parser.requires_authentication(endpoint))


if __name__ == '__main__':
    unittest.main()

