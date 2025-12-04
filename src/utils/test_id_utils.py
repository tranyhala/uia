"""Unit tests for id_utils.py"""

import unittest

from .id_utils import (
    extract_path_parameters,
    extract_query_parameters,
    extract_request_body_ids,
    generate_test_id,
)


class TestExtractPathParameters(unittest.TestCase):
    """Test extract_path_parameters function"""

    def test_single_parameter(self):
        """Test extracting single path parameter"""
        path = "/api/users/{userId}"
        result = extract_path_parameters(path)
        self.assertEqual(result, ["userId"])

    def test_multiple_parameters(self):
        """Test extracting multiple path parameters"""
        path = "/api/users/{userId}/orders/{orderId}"
        result = extract_path_parameters(path)
        self.assertEqual(result, ["userId", "orderId"])

    def test_nested_path_parameters(self):
        """Test extracting nested path parameters"""
        path = "/api/users/{userId}/orders/{orderId}/items/{itemId}"
        result = extract_path_parameters(path)
        self.assertEqual(result, ["userId", "orderId", "itemId"])

    def test_no_parameters(self):
        """Test path without parameters"""
        path = "/api/users"
        result = extract_path_parameters(path)
        self.assertEqual(result, [])

    def test_empty_path(self):
        """Test empty path"""
        path = ""
        result = extract_path_parameters(path)
        self.assertEqual(result, [])

    def test_parameter_with_different_names(self):
        """Test parameters with different naming conventions"""
        path = "/api/{resourceId}/sub/{subResourceUUID}/key/{apiKey}"
        result = extract_path_parameters(path)
        self.assertEqual(result, ["resourceId", "subResourceUUID", "apiKey"])

    def test_path_with_query_string(self):
        """Test path with query string (should not extract query params)"""
        path = "/api/users/{userId}?filter=active"
        result = extract_path_parameters(path)
        self.assertEqual(result, ["userId"])


class TestExtractQueryParameters(unittest.TestCase):
    """Test extract_query_parameters function"""

    def test_single_query_parameter(self):
        """Test extracting single query parameter"""
        parameters = [
            {
                "name": "page",
                "in": "query",
                "type": "integer",
            }
        ]
        result = extract_query_parameters(parameters)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["name"], "page")
        self.assertEqual(result[0]["in"], "query")

    def test_multiple_query_parameters(self):
        """Test extracting multiple query parameters"""
        parameters = [
            {
                "name": "page",
                "in": "query",
                "type": "integer",
            },
            {
                "name": "limit",
                "in": "query",
                "type": "integer",
            },
        ]
        result = extract_query_parameters(parameters)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["name"], "page")
        self.assertEqual(result[1]["name"], "limit")

    def test_mixed_parameters(self):
        """Test extracting query parameters from mixed parameter list"""
        parameters = [
            {
                "name": "userId",
                "in": "path",
                "required": True,
            },
            {
                "name": "page",
                "in": "query",
                "type": "integer",
            },
            {
                "name": "filter",
                "in": "query",
                "type": "string",
            },
            {
                "name": "body",
                "in": "body",
                "schema": {},
            },
        ]
        result = extract_query_parameters(parameters)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["name"], "page")
        self.assertEqual(result[1]["name"], "filter")

    def test_empty_parameters(self):
        """Test extracting from empty parameter list"""
        parameters = []
        result = extract_query_parameters(parameters)
        self.assertEqual(result, [])

    def test_none_parameters(self):
        """Test extracting from None parameters"""
        result = extract_query_parameters(None)
        self.assertEqual(result, [])

    def test_no_query_parameters(self):
        """Test extracting when no query parameters exist"""
        parameters = [
            {
                "name": "userId",
                "in": "path",
                "required": True,
            },
            {
                "name": "body",
                "in": "body",
                "schema": {},
            },
        ]
        result = extract_query_parameters(parameters)
        self.assertEqual(result, [])


class TestExtractRequestBodyIds(unittest.TestCase):
    """Test extract_request_body_ids function"""

    def test_simple_id_field(self):
        """Test extracting simple ID field"""
        body_schema = {
            "properties": {
                "userId": {
                    "type": "string",
                },
                "name": {
                    "type": "string",
                },
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertEqual(result, ["userId"])

    def test_multiple_id_fields(self):
        """Test extracting multiple ID fields"""
        body_schema = {
            "properties": {
                "userId": {
                    "type": "string",
                },
                "orderId": {
                    "type": "string",
                },
                "name": {
                    "type": "string",
                },
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertIn("userId", result)
        self.assertIn("orderId", result)
        self.assertEqual(len(result), 2)

    def test_id_in_field_name_case_insensitive(self):
        """Test that ID detection is case-insensitive"""
        body_schema = {
            "properties": {
                "UserID": {
                    "type": "string",
                },
                "UUID": {
                    "type": "string",
                },
                "product_id": {
                    "type": "string",
                },
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertIn("UserID", result)
        self.assertIn("UUID", result)
        self.assertIn("product_id", result)

    def test_ref_with_id(self):
        """Test extracting field with $ref containing ID"""
        body_schema = {
            "properties": {
                "order": {
                    "$ref": "#/definitions/OrderId",
                },
                "user": {
                    "$ref": "#/definitions/User",
                },
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertIn("order", result)
        self.assertNotIn("user", result)

    def test_ref_with_id_case_insensitive(self):
        """Test $ref ID detection is case-insensitive"""
        body_schema = {
            "properties": {
                "resource": {
                    "$ref": "#/definitions/ResourceUUID",
                }
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertIn("resource", result)

    def test_no_properties(self):
        """Test schema without properties"""
        body_schema = {}
        result = extract_request_body_ids(body_schema)
        self.assertEqual(result, [])

    def test_empty_properties(self):
        """Test schema with empty properties"""
        body_schema = {
            "properties": {},
        }
        result = extract_request_body_ids(body_schema)
        self.assertEqual(result, [])

    def test_no_id_fields(self):
        """Test schema without ID fields"""
        body_schema = {
            "properties": {
                "name": {
                    "type": "string",
                },
                "email": {
                    "type": "string",
                },
            }
        }
        result = extract_request_body_ids(body_schema)
        self.assertEqual(result, [])

    def test_both_id_and_ref(self):
        """Test field with both ID in name and $ref"""
        body_schema = {
            "properties": {
                "orderId": {
                    "$ref": "#/definitions/Order",
                }
            }
        }
        result = extract_request_body_ids(body_schema)
        # Should be added once (for ID in name)
        self.assertIn("orderId", result)


class TestGenerateTestId(unittest.TestCase):
    """Test generate_test_id function"""

    def test_simple_path(self):
        """Test generating test ID from simple path"""
        result = generate_test_id("/api/users", "GET", "IDOR")
        self.assertEqual(result, "GET_API_USERS_IDOR")

    def test_path_with_parameters(self):
        """Test generating test ID from path with parameters"""
        result = generate_test_id("/api/users/{userId}", "GET", "IDOR")
        self.assertEqual(result, "GET_API_USERS_USERID_IDOR")

    def test_path_with_multiple_parameters(self):
        """Test generating test ID from path with multiple parameters"""
        result = generate_test_id("/api/users/{userId}/orders/{orderId}", "POST", "IDOR")
        self.assertEqual(result, "POST_API_USERS_USERID_ORDERS_ORDERID_IDOR")

    def test_path_with_leading_slash(self):
        """Test path with leading slash"""
        result = generate_test_id("/api/test", "GET", "TEST")
        self.assertEqual(result, "GET_API_TEST_TEST")

    def test_path_without_leading_slash(self):
        """Test path without leading slash"""
        result = generate_test_id("api/test", "GET", "TEST")
        self.assertEqual(result, "GET_API_TEST_TEST")

    def test_path_with_trailing_slash(self):
        """Test path with trailing slash"""
        result = generate_test_id("/api/test/", "GET", "TEST")
        self.assertEqual(result, "GET_API_TEST_TEST")

    def test_different_http_methods(self):
        """Test different HTTP methods"""
        methods = ["GET", "POST", "PUT", "DELETE", "PATCH"]
        for method in methods:
            result = generate_test_id("/api/users", method, "IDOR")
            self.assertEqual(result, f"{method.upper()}_API_USERS_IDOR")

    def test_lowercase_method(self):
        """Test that method is converted to uppercase"""
        result = generate_test_id("/api/users", "get", "IDOR")
        self.assertEqual(result, "GET_API_USERS_IDOR")

    def test_different_test_types(self):
        """Test different test types"""
        test_types = ["IDOR", "AUTH", "TEST", "CUSTOM"]
        for test_type in test_types:
            result = generate_test_id("/api/users", "GET", test_type)
            self.assertEqual(result, f"GET_API_USERS_{test_type.upper()}")

    def test_complex_path(self):
        """Test complex path structure"""
        result = generate_test_id(
            "/api/v1/users/{userId}/orders/{orderId}/items/{itemId}",
            "PUT",
            "IDOR",
        )
        expected = "PUT_API_V1_USERS_USERID_ORDERS_ORDERID_ITEMS_ITEMID_IDOR"
        self.assertEqual(result, expected)

    def test_empty_path(self):
        """Test empty path"""
        result = generate_test_id("", "GET", "TEST")
        self.assertEqual(result, "GET__TEST")

    def test_root_path(self):
        """Test root path"""
        result = generate_test_id("/", "GET", "TEST")
        self.assertEqual(result, "GET__TEST")


