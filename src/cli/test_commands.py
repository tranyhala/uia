"""Unit tests for cli/commands.py module"""

import unittest
import os
import json
import tempfile
from unittest.mock import Mock, patch, MagicMock, mock_open
from typing import Dict, Any

from .commands import (
    handle_load_and_run,
    handle_generate_from_http_request,
    handle_generate_from_swagger,
    save_test_cases,
    save_report
)


class TestHandleLoadAndRun(unittest.TestCase):
    """Test handle_load_and_run function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_case_data = {
            "version": "1.0",
            "test_cases": [
                {
                    "id": "test1",
                    "method": "GET",
                    "path": "/api/users/1"
                }
            ],
            "metadata": {
                "base_url": "http://api.example.com"
            }
        }
    
    @patch('src.cli.commands.Runner')
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_success_with_cli_base_url(self, mock_json_load, mock_exists, mock_file, mock_runner_class):
        """Test loading and running test cases successfully with base_url from CLI"""
        mock_exists.return_value = True
        mock_json_load.return_value = self.test_case_data
        
        mock_runner = Mock()
        mock_runner.run_tests.return_value = []
        mock_runner.generate_report.return_value = {
            'vulnerable': 0,
            'total': 1,
            'passed': 1,
            'errors': 0
        }
        mock_runner_class.return_value = mock_runner
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token="token1",
            user2_token="token2",
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        mock_runner_class.assert_called_once()
        mock_runner.run_tests.assert_called_once()
        mock_runner.generate_report.assert_called_once()
    
    @patch('src.cli.commands.Runner')
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_success_with_metadata_base_url(self, mock_json_load, mock_exists, mock_file, mock_runner_class):
        """Test loading and running with base_url from metadata"""
        mock_exists.return_value = True
        mock_json_load.return_value = self.test_case_data
        
        mock_runner = Mock()
        mock_runner.run_tests.return_value = []
        mock_runner.generate_report.return_value = {
            'vulnerable': 0,
            'total': 1,
            'passed': 1,
            'errors': 0
        }
        mock_runner_class.return_value = mock_runner
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url=None,
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        # Should use base_url from metadata
        mock_runner_class.assert_called_once()
    
    @patch('os.path.exists')
    def test_load_and_run_file_not_found(self, mock_exists):
        """Test loading test cases when file doesn't exist"""
        mock_exists.return_value = False
        
        result = handle_load_and_run(
            test_cases_path="nonexistent.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_invalid_format_not_dict(self, mock_json_load, mock_exists, mock_file):
        """Test loading test cases with invalid format (not a dict)"""
        mock_exists.return_value = True
        mock_json_load.return_value = []  # Not a dict
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_missing_test_cases_field(self, mock_json_load, mock_exists, mock_file):
        """Test loading test cases with missing 'test_cases' field"""
        mock_exists.return_value = True
        mock_json_load.return_value = {"version": "1.0"}  # Missing test_cases
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_test_cases_not_list(self, mock_json_load, mock_exists, mock_file):
        """Test loading test cases where 'test_cases' is not a list"""
        mock_exists.return_value = True
        mock_json_load.return_value = {
            "version": "1.0",
            "test_cases": "not a list"  # Should be a list
        }
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path=None,
            quiet=False
        )
        
        self.assertEqual(result, 1)
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_missing_base_url(self, mock_json_load, mock_exists, mock_file):
        """Test loading test cases without base_url"""
        test_data = {
            "version": "1.0",
            "test_cases": []
        }
        mock_exists.return_value = True
        mock_json_load.return_value = test_data
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url=None,
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('src.cli.commands.Runner')
    @patch('src.cli.commands.save_report')
    @patch('builtins.open', new_callable=mock_open)
    @patch('os.path.exists')
    @patch('json.load')
    def test_load_and_run_vulnerable_endpoints(self, mock_json_load, mock_exists, mock_file, mock_save_report, mock_runner_class):
        """Test loading and running with vulnerable endpoints"""
        mock_exists.return_value = True
        mock_json_load.return_value = self.test_case_data
        
        mock_runner = Mock()
        mock_runner.run_tests.return_value = []
        mock_runner.generate_report.return_value = {
            'vulnerable': 1,
            'total': 1,
            'passed': 0,
            'errors': 0
        }
        mock_runner_class.return_value = mock_runner
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path="report.json",
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
        mock_save_report.assert_called_once()
    
    @patch('os.path.dirname')
    @patch('os.path.exists')
    def test_load_and_run_try_res_directory(self, mock_exists, mock_dirname):
        """Test that it tries res/ directory if file doesn't exist in current path"""
        mock_dirname.return_value = ""  # No directory in path
        mock_exists.side_effect = [False, False]  # Both paths don't exist
        
        result = handle_load_and_run(
            test_cases_path="test.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            report_path=None,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
        # Should check res/ path
        self.assertGreater(mock_exists.call_count, 1)


class TestHandleGenerateFromHttpRequest(unittest.TestCase):
    """Test handle_generate_from_http_request function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_case_result = {
            "version": "1.0",
            "test_cases": [
                {"id": "test1", "method": "GET", "path": "/api/users/1"}
            ]
        }
    
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    @patch('src.cli.commands._handle_test_case_result')
    def test_generate_from_http_request_file(self, mock_handle_result, mock_service_class, mock_get_settings):
        """Test generating from HTTP request file"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_handle_result.return_value = 0
        
        with patch('builtins.open', mock_open(read_data="GET /api/users HTTP/1.1")):
            with patch('os.path.exists', return_value=True):
                result = handle_generate_from_http_request(
                    http_request_file="request.txt",
                    http_request=None,
                    base_url="http://api.example.com",
                    user1_token="token1",
                    user2_token="token2",
                    output_path=None,
                    generate_only=False,
                    vuln_type="idor",
                    quiet=False,
                )
        
        self.assertEqual(result, 0)
        mock_service.generate_from_http_request.assert_called_once()
    
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    @patch('src.cli.commands._handle_test_case_result')
    def test_generate_from_http_request_string(self, mock_handle_result, mock_service_class, mock_get_settings):
        """Test generating from raw HTTP request string"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_handle_result.return_value = 0
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        mock_service.generate_from_http_request.assert_called_once()
    
    @patch('os.path.exists')
    def test_generate_from_http_request_file_not_found(self, mock_exists):
        """Test generating from HTTP request file that doesn't exist"""
        mock_exists.return_value = False
        
        result = handle_generate_from_http_request(
            http_request_file="nonexistent.txt",
            http_request=None,
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    @patch('src.cli.commands._handle_test_case_result')
    def test_generate_from_http_request_uses_default_base_url(self, mock_handle_result, mock_service_class, mock_get_settings):
        """Test that it uses default base_url from settings if not provided"""
        mock_settings = Mock()
        mock_settings.base_url = "http://default.example.com"
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_handle_result.return_value = 0
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url=None,
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        # Should use default base_url
        mock_service_class.assert_called_once_with(
            base_url="http://default.example.com",
            user1_token=None,
            user2_token=None
        )


class TestHandleGenerateFromSwagger(unittest.TestCase):
    """Test handle_generate_from_swagger function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_case_result = {
            "version": "1.0",
            "test_cases": [
                {"id": "test1", "method": "GET", "path": "/api/users/1"}
            ]
        }
    
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    @patch('src.cli.commands._handle_test_case_result')
    def test_generate_from_swagger_file(self, mock_handle_result, mock_service_class, mock_get_settings):
        """Test generating from Swagger file"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_swagger.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_handle_result.return_value = 0
        
        result = handle_generate_from_swagger(
            swagger_file="swagger.json",
            swagger_url=None,
            base_url="http://api.example.com",
            user1_token="token1",
            user2_token="token2",
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        mock_service.generate_from_swagger.assert_called_once_with(
            swagger_file="swagger.json",
            swagger_url=None,
            verbose=True
        )
    
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    @patch('src.cli.commands._handle_test_case_result')
    def test_generate_from_swagger_url(self, mock_handle_result, mock_service_class, mock_get_settings):
        """Test generating from Swagger URL"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_swagger.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_handle_result.return_value = 0
        
        result = handle_generate_from_swagger(
            swagger_file=None,
            swagger_url="http://api.example.com/swagger.json",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        mock_service.generate_from_swagger.assert_called_once_with(
            swagger_file=None,
            swagger_url="http://api.example.com/swagger.json",
            verbose=True
        )


class TestHandleTestCaseResult(unittest.TestCase):
    """Test _handle_test_case_result function (indirectly through other functions)"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_case_result = {
            "version": "1.0",
            "test_cases": [
                {"id": "test1", "method": "GET", "path": "/api/users/1"}
            ],
            "metadata": {"key": "value"}
        }
    
    @patch('src.cli.commands.Runner')
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    def test_handle_test_case_result_invalid_format(self, mock_service_class, mock_get_settings, mock_runner_class):
        """Test handling invalid test case result format"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = []  # Not a dict
        mock_service_class.return_value = mock_service
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)
    
    @patch('src.cli.commands.Runner')
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    def test_handle_test_case_result_empty_test_cases(self, mock_service_class, mock_get_settings, mock_runner_class):
        """Test handling empty test cases"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = {
            "version": "1.0",
            "test_cases": []
        }
        mock_service_class.return_value = mock_service
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
    
    @patch('src.cli.commands.save_test_cases')
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    def test_handle_test_case_result_generate_only(self, mock_service_class, mock_get_settings, mock_save_test_cases):
        """Test generate_only mode"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path="output.json",
            generate_only=True,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 0)
        mock_save_test_cases.assert_called_once()
    
    @patch('src.cli.commands.Runner')
    @patch('src.cli.commands.get_settings')
    @patch('src.cli.commands.IdorService')
    def test_handle_test_case_result_execute_vulnerable(self, mock_service_class, mock_get_settings, mock_runner_class):
        """Test executing test cases with vulnerable endpoints"""
        mock_settings = Mock()
        mock_settings.base_url = None
        mock_get_settings.return_value = mock_settings
        
        mock_service = Mock()
        mock_service.generate_from_http_request.return_value = self.test_case_result
        mock_service_class.return_value = mock_service
        
        mock_runner = Mock()
        mock_runner.run_tests.return_value = []
        mock_runner.generate_report.return_value = {
            'vulnerable': 1,
            'total': 1,
            'passed': 0,
            'errors': 0
        }
        mock_runner_class.return_value = mock_runner
        
        result = handle_generate_from_http_request(
            http_request_file=None,
            http_request="GET /api/users HTTP/1.1",
            base_url="http://api.example.com",
            user1_token=None,
            user2_token=None,
            output_path=None,
            generate_only=False,
            vuln_type="idor",
            quiet=False,
        )
        
        self.assertEqual(result, 1)


class TestSaveTestCases(unittest.TestCase):
    """Test save_test_cases function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.test_case_result = {
            "version": "1.0",
            "test_cases": [{"id": "test1"}]
        }
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')
    @patch('os.path.dirname')
    @patch('os.makedirs')
    def test_save_test_cases_relative_path(self, mock_makedirs, mock_dirname, mock_json_dump, mock_file):
        """Test saving test cases with relative path (should save to res/)"""
        mock_dirname.return_value = ""  # No directory in path
        
        save_test_cases(self.test_case_result, "output.json", quiet=False)
        
        mock_makedirs.assert_called_once_with('res', exist_ok=True)
        mock_file.assert_called_once()
        mock_json_dump.assert_called_once()
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')
    @patch('os.path.dirname')
    @patch('os.makedirs')
    def test_save_test_cases_absolute_path(self, mock_makedirs, mock_dirname, mock_json_dump, mock_file):
        """Test saving test cases with absolute path"""
        mock_dirname.return_value = "/absolute/path"
        
        save_test_cases(self.test_case_result, "/absolute/path/output.json", quiet=False)
        
        # Should not create res/ directory for absolute paths
        mock_makedirs.assert_not_called()
        mock_file.assert_called_once()


class TestSaveReport(unittest.TestCase):
    """Test save_report function"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.report = {
            "total": 1,
            "vulnerable": 0,
            "passed": 1,
            "errors": 0
        }
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')
    @patch('os.path.dirname')
    @patch('os.makedirs')
    def test_save_report_relative_path(self, mock_makedirs, mock_dirname, mock_json_dump, mock_file):
        """Test saving report with relative path (should save to res/)"""
        mock_dirname.return_value = ""  # No directory in path
        
        save_report(self.report, "report.json", quiet=False)
        
        mock_makedirs.assert_called_once_with('res', exist_ok=True)
        mock_file.assert_called_once()
        mock_json_dump.assert_called_once()
    
    @patch('builtins.open', new_callable=mock_open)
    @patch('json.dump')
    @patch('os.path.dirname')
    @patch('os.makedirs')
    def test_save_report_absolute_path(self, mock_makedirs, mock_dirname, mock_json_dump, mock_file):
        """Test saving report with absolute path"""
        mock_dirname.return_value = "/absolute/path"
        
        save_report(self.report, "/absolute/path/report.json", quiet=False)
        
        # Should not create res/ directory for absolute paths
        mock_makedirs.assert_not_called()
        mock_file.assert_called_once()


if __name__ == '__main__':
    unittest.main()

