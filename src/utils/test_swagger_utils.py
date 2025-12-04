"""Unit tests for swagger_utils.py"""

import unittest
import json
import tempfile
import os
from unittest.mock import Mock, patch
import yaml

from .swagger_utils import load_swagger_spec


class TestLoadSwaggerSpec(unittest.TestCase):
    """Test load_swagger_spec function"""

    def test_load_json_file(self):
        """Test loading JSON Swagger file"""
        spec_data = {
            "swagger": "2.0",
            "info": {"title": "Test API", "version": "1.0.0"},
            "paths": {},
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(spec_data, f)
            temp_path = f.name

        try:
            result = load_swagger_spec(file_path=temp_path)
            self.assertEqual(result["swagger"], "2.0")
            self.assertEqual(result["info"]["title"], "Test API")
        finally:
            os.unlink(temp_path)

    def test_load_yaml_file(self):
        """Test loading YAML Swagger file"""
        spec_data = {
            "swagger": "2.0",
            "info": {"title": "Test API", "version": "1.0.0"},
            "paths": {},
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(spec_data, f)
            temp_path = f.name

        try:
            result = load_swagger_spec(file_path=temp_path)
            self.assertEqual(result["swagger"], "2.0")
            self.assertEqual(result["info"]["title"], "Test API")
        finally:
            os.unlink(temp_path)

    def test_load_yml_file(self):
        """Test loading .yml file"""
        spec_data = {
            "openapi": "3.0.0",
            "info": {"title": "Test API"},
            "paths": {},
        }

        with tempfile.NamedTemporaryFile(mode="w", suffix=".yml", delete=False) as f:
            yaml.dump(spec_data, f)
            temp_path = f.name

        try:
            result = load_swagger_spec(file_path=temp_path)
            self.assertEqual(result["openapi"], "3.0.0")
        finally:
            os.unlink(temp_path)

    def test_load_url_json(self):
        """Test loading Swagger spec from URL (JSON)"""
        spec_data = {
            "swagger": "2.0",
            "info": {"title": "Test API"},
        }
        mock_response = Mock()
        mock_response.headers = {"content-type": "application/json"}
        mock_response.text = json.dumps(spec_data)
        mock_response.json.return_value = spec_data
        mock_response.raise_for_status = Mock()

        with patch("src.utils.swagger_utils.requests.get", return_value=mock_response):
            result = load_swagger_spec(url="http://example.com/swagger.json")
            self.assertEqual(result["swagger"], "2.0")
            self.assertEqual(result["info"]["title"], "Test API")

    def test_load_url_yaml(self):
        """Test loading Swagger spec from URL (YAML)"""
        spec_data = {
            "swagger": "2.0",
            "info": {"title": "Test API"},
        }
        mock_response = Mock()
        mock_response.headers = {"content-type": "application/x-yaml"}
        mock_response.text = yaml.dump(spec_data)
        mock_response.raise_for_status = Mock()

        with patch("src.utils.swagger_utils.requests.get", return_value=mock_response):
            result = load_swagger_spec(url="http://example.com/swagger.yaml")
            self.assertEqual(result["swagger"], "2.0")
            self.assertEqual(result["info"]["title"], "Test API")

    def test_load_url_yml_content_type(self):
        """Test loading from URL with yml in content-type"""
        spec_data = {"openapi": "3.0.0"}
        mock_response = Mock()
        mock_response.headers = {"content-type": "text/x-yml"}
        mock_response.text = yaml.dump(spec_data)
        mock_response.raise_for_status = Mock()

        with patch("src.utils.swagger_utils.requests.get", return_value=mock_response):
            result = load_swagger_spec(url="http://example.com/spec")
            self.assertEqual(result["openapi"], "3.0.0")

    def test_load_url_defaults_to_json(self):
        """Test loading from URL defaults to JSON if content-type doesn't have yaml/yml"""
        spec_data = {"swagger": "2.0"}
        mock_response = Mock()
        mock_response.headers = {"content-type": "text/plain"}
        mock_response.text = json.dumps(spec_data)
        mock_response.json.return_value = spec_data
        mock_response.raise_for_status = Mock()

        with patch("src.utils.swagger_utils.requests.get", return_value=mock_response):
            result = load_swagger_spec(url="http://example.com/spec")
            self.assertEqual(result["swagger"], "2.0")

    def test_load_no_file_or_url(self):
        """Test loading without file_path or url raises ValueError"""
        with self.assertRaises(ValueError) as context:
            load_swagger_spec()
        self.assertIn("Either file_path or url must be provided", str(context.exception))


