"""Execute IDOR test cases - Generic format only"""

import requests
import json
import re
from typing import Dict, Any, List, Optional
from colorama import init, Fore, Style

from .config import get_settings

init(autoreset=True)


class Runner:
    """Execute generic format test cases"""
    
    def __init__(self, base_url: str, user1_token: Optional[str] = None, 
                 user2_token: Optional[str] = None, verbose: bool = True):
        """
        Initialize test runner
        
        Args:
            base_url: Base URL of the API
            user1_token: Authentication token for user 1
            user2_token: Authentication token for user 2
            verbose: Print detailed output
        """
        if not base_url:
            base_url = get_settings().base_url
        self.base_url = base_url.rstrip('/')
        self.user1_token = user1_token
        self.user2_token = user2_token
        self.verbose = verbose
        self.results = []
        self.variables = {}
    
    def run_tests(self, test_cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Execute all test cases
        
        Args:
            test_cases: List of test case dictionaries in new format
            
        Returns:
            List of test results
        """
        results = []
        
        if self.verbose:
            print(f"\n{Fore.CYAN}{'='*70}")
            print(f"{Fore.CYAN}Running {len(test_cases)} IDOR test cases...")
            print(f"{Fore.CYAN}{'='*70}\n")
        
        for i, test_case in enumerate(test_cases, 1):
            if not test_case.get('enabled', True):
                if self.verbose:
                    print(f"{Fore.YELLOW}[{i}/{len(test_cases)}] {test_case.get('id', 'UNKNOWN')} - SKIPPED (disabled)")
                continue
            
            if self.verbose:
                test_id = test_case.get('id', 'UNKNOWN')
                print(f"{Fore.YELLOW}[{i}/{len(test_cases)}] {test_id}")
                name = test_case.get('name', 'N/A')
                print(f"{Fore.WHITE}  {name}")
            
            result = self._execute_test_case(test_case)
            results.append(result)
            
            if self.verbose:
                self._print_test_result(result)
        
        self.results = results
        return results
    
    def _resolve_variables(self, text: str, test_case_vars: Dict[str, Any]) -> str:
        """
        Resolve {{variable}} placeholders in text
        
        Args:
            text: Text with {{variable}} placeholders
            test_case_vars: Variables from test case
            
        Returns:
            Resolved text
        """
        if not isinstance(text, str):
            return text
        
        def replace_var(match):
            var_name = match.group(1)
            # Priority: CLI args > runtime variables (from setup) > test case variables
            if var_name == 'baseUrl':
                return self.base_url
            elif var_name == 'user1_token' and self.user1_token:
                return self.user1_token
            elif var_name == 'user2_token' and self.user2_token:
                return self.user2_token
            elif var_name in self.variables:
                return str(self.variables[var_name])
            elif var_name in test_case_vars:
                value = test_case_vars[var_name]
                if value:  # Use if not empty
                    return str(value)
            # Return original if not found
            return match.group(0)
        
        return re.sub(r'\{\{(\w+)\}\}', replace_var, text)
    
    def _resolve_dict(self, data: Dict[str, Any], test_case_vars: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively resolve variables in dictionary"""
        if not isinstance(data, dict):
            return data
        
        resolved = {}
        for key, value in data.items():
            if isinstance(value, str):
                resolved_value = self._resolve_variables(value, test_case_vars)
                # Skip headers with unresolved token placeholders (when token is None/not provided)
                # Check if placeholder still exists after resolution (means token was not available)
                if key.lower() == 'authorization' and ('{{user1_token}}' in resolved_value or '{{user2_token}}' in resolved_value):
                    # Token not available, skip this header
                    continue
                # Only add non-empty values
                if resolved_value and resolved_value.strip() and '{{' not in resolved_value:
                    resolved[key] = resolved_value
            elif isinstance(value, dict):
                resolved[key] = self._resolve_dict(value, test_case_vars)
            elif isinstance(value, list):
                resolved[key] = [self._resolve_variables(item, test_case_vars) if isinstance(item, str) else item for item in value]
            else:
                resolved[key] = value
        return resolved
    
    def _execute_setup(self, setup: List[Dict[str, Any]], test_case_vars: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute setup steps
        
        Args:
            setup: List of setup step dictionaries
            test_case_vars: Variables from test case
            
        Returns:
            Dictionary of extracted variables
        """
        extracted_vars = {}
        
        for step in setup:
            step_type = step.get('type')
            step_name = step.get('name', 'Setup step')
            
            if self.verbose:
                print(f"{Fore.CYAN}    → {step_name}")
            
            if step_type == 'http_request':
                # Execute HTTP request
                request_data = step.get('request', {})
                method = request_data.get('method', 'GET').upper()
                url = self._resolve_variables(request_data.get('url', ''), test_case_vars)
                headers = self._resolve_dict(request_data.get('headers', {}), test_case_vars)
                query = self._resolve_dict(request_data.get('query', {}), test_case_vars) if request_data.get('query') else None
                body = self._resolve_dict(request_data.get('body', {}), test_case_vars) if request_data.get('body') else None
                
                try:
                    if method == 'GET':
                        response = requests.get(url, headers=headers, params=query, timeout=10)
                    elif method == 'POST':
                        response = requests.post(url, json=body, headers=headers, params=query, timeout=10)
                    elif method == 'PUT':
                        response = requests.put(url, json=body, headers=headers, params=query, timeout=10)
                    elif method == 'PATCH':
                        response = requests.patch(url, json=body, headers=headers, params=query, timeout=10)
                    elif method == 'DELETE':
                        response = requests.delete(url, headers=headers, params=query, timeout=10)
                    else:
                        if self.verbose:
                            print(f"{Fore.YELLOW}      ⚠ Unsupported method: {method}")
                        continue
                    
                    if response.status_code == 200:
                        # Extract variable if specified
                        extract = step.get('extract')
                        if extract:
                            json_path = extract.get('json_path')
                            var_name = extract.get('variable')
                            
                            if json_path and var_name:
                                try:
                                    response_data = response.json()
                                    # Simple JSONPath: $[0].id or $.id
                                    if json_path.startswith('$['):
                                        # Array access: $[0].id
                                        match = re.match(r'\$\[(\d+)\](?:\.(.+))?', json_path)
                                        if match:
                                            index = int(match.group(1))
                                            field = match.group(2) if match.group(2) else None
                                            if isinstance(response_data, list) and index < len(response_data):
                                                value = response_data[index]
                                                if field:
                                                    value = value.get(field)
                                                extracted_vars[var_name] = str(value) if value else ''
                                                self.variables[var_name] = extracted_vars[var_name]
                                                if self.verbose:
                                                    print(f"{Fore.GREEN}      ✓ Extracted {var_name} = {extracted_vars[var_name]}")
                                    elif json_path.startswith('$.'):
                                        # Object access: $.id
                                        field = json_path[2:]
                                        if isinstance(response_data, dict):
                                            value = response_data.get(field)
                                            extracted_vars[var_name] = str(value) if value else ''
                                            self.variables[var_name] = extracted_vars[var_name]
                                            if self.verbose:
                                                print(f"{Fore.GREEN}      ✓ Extracted {var_name} = {extracted_vars[var_name]}")
                                except Exception as e:
                                    if self.verbose:
                                        print(f"{Fore.YELLOW}      ⚠ Failed to extract variable: {str(e)}")
                    else:
                        if self.verbose:
                            print(f"{Fore.YELLOW}      ⚠ Setup request failed with status {response.status_code}")
                except Exception as e:
                    if self.verbose:
                        print(f"{Fore.YELLOW}      ⚠ Setup request error: {str(e)}")
        
        return extracted_vars
    
    def _execute_test_case(self, test_case: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a single test case
        
        Args:
            test_case: Test case dictionary in new format
            
        Returns:
            Test result dictionary
        """
        test_id = test_case.get('id', 'UNKNOWN')
        test_case_vars = test_case.get('variables', {})
        
        # Initialize variables from test case
        for key, value in test_case_vars.items():
            if value:  # Only set if not empty
                self.variables[key] = value
        
        # Execute setup steps
        setup = test_case.get('setup', [])
        if setup:
            self._execute_setup(setup, test_case_vars)
        
        # Execute main request
        request_data = test_case.get('request', {})
        if not request_data:
            return {
                'id': test_id,
                'status': 'ERROR',
                'error': 'No request found in test case',
                'vulnerable': False
            }
        
        method = request_data.get('method', 'GET').upper()
        url = self._resolve_variables(request_data.get('url', ''), test_case_vars)
        headers = self._resolve_dict(request_data.get('headers', {}), test_case_vars)
        query = self._resolve_dict(request_data.get('query', {}), test_case_vars) if request_data.get('query') else None
        body = self._resolve_dict(request_data.get('body', {}), test_case_vars) if request_data.get('body') else None
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, params=query, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=body, headers=headers, params=query, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=body, headers=headers, params=query, timeout=10)
            elif method == 'PATCH':
                response = requests.patch(url, json=body, headers=headers, params=query, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, params=query, timeout=10)
            else:
                return {
                    'id': test_id,
                    'status': 'ERROR',
                    'error': f'Unsupported HTTP method: {method}',
                    'vulnerable': False
                }
            
            # Validate assertions
            assertions = test_case.get('assertions', [])
            is_vulnerable = False
            failed_assertions = []
            
            for assertion in assertions:
                assert_type = assertion.get('type')
                operator = assertion.get('operator')
                expected = assertion.get('expected')
                message = assertion.get('message', '')
                
                if assert_type == 'status_code':
                    if operator == 'not_equals':
                        if response.status_code == expected:
                            is_vulnerable = True
                            failed_assertions.append(message)
                    elif operator == 'equals':
                        if response.status_code != expected:
                            failed_assertions.append(message)
                    elif operator == 'in':
                        if response.status_code not in expected:
                            failed_assertions.append(message)
                    elif operator == 'not_in':
                        if response.status_code in expected:
                            is_vulnerable = True
                            failed_assertions.append(message)
                elif assert_type == 'json_path':
                    # TODO: Implement JSON path assertions
                    pass
            
            return {
                'id': test_id,
                'status': 'VULNERABLE' if is_vulnerable else 'PASS',
                'vulnerable': is_vulnerable,
                'http_status': response.status_code,
                'url': url,
                'method': method,
                'failed_assertions': failed_assertions,
                'response_preview': response.text[:200] if response.text else None
            }
        
        except requests.exceptions.RequestException as e:
            return {
                'id': test_id,
                'status': 'ERROR',
                'error': str(e),
                'vulnerable': False,
                'url': url
            }
    
    def _print_test_result(self, result: Dict[str, Any]):
        """Print test result with colors"""
        if result['status'] == 'VULNERABLE':
            print(f"{Fore.RED}  ✗ VULNERABLE - HTTP {result.get('http_status', 'N/A')}")
            print(f"{Fore.RED}    This endpoint may be vulnerable to IDOR!")
            if result.get('failed_assertions'):
                for msg in result['failed_assertions']:
                    print(f"{Fore.RED}    - {msg}")
        elif result['status'] == 'PASS':
            print(f"{Fore.GREEN}  ✓ PASS - HTTP {result.get('http_status', 'N/A')}")
        elif result['status'] == 'ERROR':
            print(f"{Fore.YELLOW}  ⚠ ERROR - {result.get('error', 'Unknown error')}")
        
        if self.verbose and 'url' in result:
            print(f"{Fore.WHITE}    URL: {result['url']}")
        
        print()
    
    def generate_report(self) -> Dict[str, Any]:
        """
        Generate summary report
        
        Returns:
            Report dictionary
        """
        total = len(self.results)
        vulnerable = sum(1 for r in self.results if r.get('vulnerable', False))
        passed = sum(1 for r in self.results if r.get('status') == 'PASS')
        errors = sum(1 for r in self.results if r.get('status') == 'ERROR')
        
        report = {
            'total_tests': total,
            'vulnerable': vulnerable,
            'passed': passed,
            'errors': errors,
            'results': self.results
        }
        
        if self.verbose:
            print(f"\n{Fore.CYAN}{'='*70}")
            print(f"{Fore.CYAN}Test Summary Report")
            print(f"{Fore.CYAN}{'='*70}")
            print(f"{Fore.WHITE}Total Tests: {total}")
            print(f"{Fore.RED}Vulnerable: {vulnerable}")
            print(f"{Fore.GREEN}Passed: {passed}")
            print(f"{Fore.YELLOW}Errors: {errors}")
            print(f"{Fore.CYAN}{'='*70}\n")
        
        return report
