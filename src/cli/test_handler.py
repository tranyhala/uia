"""Unit tests for cli/handler.py module"""

import unittest
import os
import json
import tempfile
from unittest.mock import Mock, patch, MagicMock, mock_open
import argparse

from .handler import load_config_file, merge_config_to_args


class TestLoadConfigFile(unittest.TestCase):
    """Test load_config_file function"""
    
    def test_load_config_file_valid_json(self):
        """Test loading valid JSON config file"""
        config_data = {
            "input": {
                "swagger": "example.json"
            },
            "base_url": "http://api.example.com",
            "authentication": {
                "user1": {
                    "token": "token1"
                }
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = f.name
        
        try:
            result = load_config_file(temp_path)
            self.assertEqual(result, config_data)
            self.assertEqual(result["base_url"], "http://api.example.com")
        finally:
            os.unlink(temp_path)
    
    def test_load_config_file_not_found(self):
        """Test loading non-existent config file"""
        with self.assertRaises(FileNotFoundError) as context:
            load_config_file("non_existent_file.json")
        self.assertIn("Config file not found", str(context.exception))
    
    def test_load_config_file_invalid_json(self):
        """Test loading invalid JSON file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("invalid json content {")
            temp_path = f.name
        
        try:
            with self.assertRaises(json.JSONDecodeError):
                load_config_file(temp_path)
        finally:
            os.unlink(temp_path)
    
    def test_load_config_file_empty_file(self):
        """Test loading empty config file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{}")
            temp_path = f.name
        
        try:
            result = load_config_file(temp_path)
            self.assertEqual(result, {})
        finally:
            os.unlink(temp_path)


class TestMergeConfigToArgs(unittest.TestCase):
    """Test merge_config_to_args function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.args = argparse.Namespace()
        self.args.swagger = None
        self.args.swagger_url = None
        self.args.http_request = None
        self.args.http_request_file = None
        self.args.load_test_cases = None
        self.args.base_url = None
        self.args.user1_token = None
        self.args.user2_token = None
        self.args.output = None
        self.args.report = None
        self.args.generate_only = False
        self.args.quiet = False
    
    def test_merge_config_swagger(self):
        """Test merging swagger from config"""
        config = {
            "input": {
                "swagger": "example.json"
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.swagger, "example.json")
    
    def test_merge_config_cli_overrides_config(self):
        """Test that CLI args override config values"""
        self.args.swagger = "cli_swagger.json"
        config = {
            "input": {
                "swagger": "config_swagger.json"
            }
        }
        
        result = merge_config_to_args(self.args, config)
        # CLI value should be preserved
        self.assertEqual(result.swagger, "cli_swagger.json")
    
    def test_merge_config_base_url(self):
        """Test merging base_url from config"""
        config = {
            "base_url": "http://api.example.com"
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.base_url, "http://api.example.com")
    
    def test_merge_config_authentication_user1_token(self):
        """Test merging user1 token from config"""
        config = {
            "authentication": {
                "user1": {
                    "token": "token1"
                }
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.user1_token, "token1")
    
    def test_merge_config_authentication_user2(self):
        """Test merging user2 authentication from config"""
        config = {
            "authentication": {
                "user2": {
                    "token": "token2"
                }
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.user2_token, "token2")
    
    def test_merge_config_output_options(self):
        """Test merging output options from config"""
        config = {
            "output": {
                "output_file": "test_output.json",
                "report_file": "test_report.json",
                "generate_only": True,
                "quiet": True
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.output, "test_output.json")
        self.assertEqual(result.report, "test_report.json")
        self.assertTrue(result.generate_only)
        self.assertTrue(result.quiet)
    
    def test_merge_config_output_generate_only_preserves_existing(self):
        """Test that existing generate_only flag is preserved"""
        self.args.generate_only = True
        config = {
            "output": {
                "generate_only": False
            }
        }
        
        result = merge_config_to_args(self.args, config)
        # Existing True should be preserved
        self.assertTrue(result.generate_only)
    
    def test_merge_config_all_input_options(self):
        """Test merging all input options from config"""
        config = {
            "input": {
                "swagger": "swagger.json",
                "swagger_url": "http://api.example.com/swagger.json",
                "http_request": "GET /api/users HTTP/1.1",
                "http_request_file": "request.txt",
                "load_test_cases": "test_cases.json"
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.swagger, "swagger.json")
        self.assertEqual(result.swagger_url, "http://api.example.com/swagger.json")
        self.assertEqual(result.http_request, "GET /api/users HTTP/1.1")
        self.assertEqual(result.http_request_file, "request.txt")
        self.assertEqual(result.load_test_cases, "test_cases.json")
    
    def test_merge_config_empty_config(self):
        """Test merging empty config"""
        config = {}
        result = merge_config_to_args(self.args, config)
        # Should not raise exception
        self.assertIsNotNone(result)
    
    def test_merge_config_partial_config(self):
        """Test merging partial config (only some fields)"""
        config = {
            "base_url": "http://api.example.com"
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.base_url, "http://api.example.com")
        # Other fields should remain None
        self.assertIsNone(result.swagger)
    
    def test_merge_config_no_output_section(self):
        """Test merging config without output section"""
        config = {
            "base_url": "http://api.example.com"
        }
        
        result = merge_config_to_args(self.args, config)
        # Should not crash
        self.assertIsNotNone(result)
        self.assertEqual(result.base_url, "http://api.example.com")
    
    def test_merge_config_no_authentication_section(self):
        """Test merging config without authentication section"""
        config = {
            "base_url": "http://api.example.com"
        }
        
        result = merge_config_to_args(self.args, config)
        # Should not crash
        self.assertIsNotNone(result)
    
    def test_merge_config_swagger_url(self):
        """Test merging swagger_url from config"""
        config = {
            "input": {
                "swagger_url": "https://api.example.com/swagger.json"
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.swagger_url, "https://api.example.com/swagger.json")
    
    def test_merge_config_http_request_file(self):
        """Test merging http_request_file from config"""
        config = {
            "input": {
                "http_request_file": "request.txt"
            }
        }
        
        result = merge_config_to_args(self.args, config)
        self.assertEqual(result.http_request_file, "request.txt")


if __name__ == '__main__':
    unittest.main()

