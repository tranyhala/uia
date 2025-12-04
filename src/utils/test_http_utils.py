"""Unit tests for http_utils.py"""

import unittest

from .http_utils import parse_raw_http_request, parse_multiple_http_requests


class TestParseRawHttpRequest(unittest.TestCase):
    """Test parsing of single HTTP requests"""

    def test_simple_get_request(self):
        """Test parsing a simple GET request without body"""
        raw = """GET /api/users HTTP/1.1
Host: api.example.com
Authorization: Bearer token123
Accept: application/json"""

        result = parse_raw_http_request(raw)

        self.assertEqual(result["method"], "GET")
        self.assertEqual(result["path"], "/api/users")
        self.assertEqual(result["version"], "HTTP/1.1")
        self.assertEqual(len(result["headers"]), 3)
        self.assertEqual(result["body"], "")
        self.assertIsNone(result["response"])

        # Check headers
        headers_dict = {h["key"]: h["value"] for h in result["headers"]}
        self.assertEqual(headers_dict["Host"], "api.example.com")
        self.assertEqual(headers_dict["Authorization"], "Bearer token123")

    def test_post_request_with_body(self):
        """Test parsing POST request with JSON body"""
        raw = """POST /api/users HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 45

{"name": "John", "email": "john@example.com"}"""

        result = parse_raw_http_request(raw)

        self.assertEqual(result["method"], "POST")
        self.assertEqual(result["path"], "/api/users")
        self.assertEqual(
            result["body"], '{"name": "John", "email": "john@example.com"}'
        )

        headers_dict = {h["key"]: h["value"] for h in result["headers"]}
        self.assertEqual(headers_dict["Content-Type"], "application/json")

    def test_request_with_query_parameters(self):
        """Test parsing request with query parameters"""
        raw = """GET /api/users?userId=123&status=active HTTP/1.1
Host: api.example.com"""

        result = parse_raw_http_request(raw)
        self.assertEqual(result["path"], "/api/users?userId=123&status=active")

    def test_request_with_response(self):
        """Test parsing request with response using --- delimiter"""
        raw = """GET /api/users/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer token123

---
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 42

{"id": 123, "name": "John", "email": "john@example.com"}"""

        result = parse_raw_http_request(raw)

        # Check request part
        self.assertEqual(result["method"], "GET")
        self.assertEqual(result["path"], "/api/users/123")
        self.assertIsNotNone(result["response"])

        # Check response part
        response = result["response"]
        self.assertEqual(response["status_code"], 200)
        self.assertEqual(len(response["headers"]), 2)
        self.assertIn('{"id": 123', response["body"])

        response_headers = {h["key"]: h["value"] for h in response["headers"]}
        self.assertEqual(response_headers["Content-Type"], "application/json")

    def test_request_with_crlf_line_endings(self):
        """Test parsing request with Windows line endings (CRLF)"""
        raw = "GET /api/users HTTP/1.1\r\nHost: api.example.com\r\n\r\n"

        result = parse_raw_http_request(raw)

        self.assertEqual(result["method"], "GET")
        self.assertEqual(result["path"], "/api/users")
        self.assertEqual(len(result["headers"]), 1)

    def test_request_with_empty_body(self):
        """Test parsing request with empty body but blank line"""
        raw = """DELETE /api/users/123 HTTP/1.1
Host: api.example.com

"""

        result = parse_raw_http_request(raw)

        self.assertEqual(result["method"], "DELETE")
        self.assertEqual(result["body"], "")

    def test_request_minimal_format(self):
        """Test parsing minimal valid HTTP request"""
        raw = "GET / HTTP/1.1"

        result = parse_raw_http_request(raw)

        self.assertEqual(result["method"], "GET")
        self.assertEqual(result["path"], "/")
        self.assertEqual(result["version"], "HTTP/1.1")
        self.assertEqual(len(result["headers"]), 0)

    def test_request_with_host_header_for_base_url(self):
        """Test parsing request with Host header (used for base_url extraction)"""
        raw = """GET /api/users/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer token123"""

        result = parse_raw_http_request(raw)

        headers_dict = {h["key"]: h["value"] for h in result["headers"]}
        self.assertEqual(headers_dict["Host"], "api.example.com")

    def test_response_with_different_status_codes(self):
        """Test parsing responses with different status codes"""
        raw = """GET /api/users/123 HTTP/1.1
Host: api.example.com

---
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error": "Not found"}"""

        result = parse_raw_http_request(raw)
        self.assertEqual(result["response"]["status_code"], 404)

        raw2 = """GET /api/users/123 HTTP/1.1
Host: api.example.com

---
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error": "Forbidden"}"""

        result2 = parse_raw_http_request(raw2)
        self.assertEqual(result2["response"]["status_code"], 403)


class TestParseMultipleHttpRequests(unittest.TestCase):
    """Test parsing of multiple HTTP requests from a single file"""

    def test_single_request(self):
        """Test parsing single request (no delimiter)"""
        raw = """GET /api/users HTTP/1.1
Host: api.example.com"""

        results = parse_multiple_http_requests(raw)

        self.assertEqual(len(results), 1)
        self.assertIn("GET /api/users", results[0])

    def test_multiple_requests_with_equals_delimiter(self):
        """Test parsing multiple requests separated by ==="""
        raw = """GET /api/users/1 HTTP/1.1
Host: api.example.com

===
POST /api/users HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name": "John"}"""

        results = parse_multiple_http_requests(raw)

        self.assertEqual(len(results), 2)
        self.assertIn("GET /api/users/1", results[0])
        self.assertIn("POST /api/users", results[1])

    def test_multiple_requests_with_responses(self):
        """Test parsing multiple request-response pairs"""
        raw = """GET /api/users/1 HTTP/1.1
Host: api.example.com
---
HTTP/1.1 200 OK
Content-Type: application/json

{"id": 1}
===
POST /api/users HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name": "John"}
---
HTTP/1.1 201 Created
Content-Type: application/json

{"id": 2}"""

        results = parse_multiple_http_requests(raw)

        self.assertEqual(len(results), 2)
        self.assertIn("GET /api/users/1", results[0])
        self.assertIn("POST /api/users", results[1])

    def test_multiple_delimiters_handling(self):
        """Test that multiple === don't cause issues"""
        raw = """GET /api/users/1 HTTP/1.1
Host: api.example.com
====
POST /api/users HTTP/1.1
Host: api.example.com"""

        results = parse_multiple_http_requests(raw)

        self.assertEqual(len(results), 2)

    def test_empty_lines_between_requests(self):
        """Test handling of empty lines between requests"""
        raw = """GET /api/users/1 HTTP/1.1
Host: api.example.com


===
POST /api/users HTTP/1.1
Host: api.example.com"""

        results = parse_multiple_http_requests(raw)

        self.assertEqual(len(results), 2)

    def test_filters_invalid_requests(self):
        """Test that invalid requests are filtered out"""
        raw = """GET /api/users/1 HTTP/1.1
Host: api.example.com
===
Not a valid HTTP request
===
POST /api/users HTTP/1.1
Host: api.example.com"""

        results = parse_multiple_http_requests(raw)

        # Should only return valid HTTP requests
        self.assertEqual(len(results), 2)


