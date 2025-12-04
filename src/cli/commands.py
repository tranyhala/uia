#!/usr/bin/env python3
"""
Command handlers for the security test CLI.
Contains all command execution logic separated from argument parsing.
"""

import json
import os
from typing import Optional, Dict, Any, List
from colorama import Fore

from ..services.idor_service import IdorService
from ..execution.runner import Runner
from ..config import get_settings


def handle_load_and_run(
    test_cases_path: str,
    base_url: Optional[str],
    user1_token: Optional[str],
    user2_token: Optional[str],
    report_path: Optional[str],
    vuln_type: str = "idor",
    quiet: bool = False
) -> int:
    """
    Load test cases from file and execute them.
    
    Args:
        test_cases_path: Path to test cases JSON file
        base_url: Base URL for API testing
        user1_token: Authentication token for user 1
        user2_token: Authentication token for user 2
        report_path: Optional path to save report
        quiet: Quiet mode flag
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    # Try res/ directory if path doesn't exist
    if not os.path.dirname(test_cases_path) and not os.path.exists(test_cases_path):
        test_cases_path = os.path.join('res', test_cases_path)
    
    if not os.path.exists(test_cases_path):
        print(f"{Fore.RED}Error: Test cases file not found: {test_cases_path}")
        return 1
    
    print(f"{Fore.CYAN}Loading test cases from file...")
    with open(test_cases_path, 'r', encoding='utf-8') as f:
        test_case_data = json.load(f)
    
    # Validate format
    if not isinstance(test_case_data, dict):
        print(f"{Fore.RED}Error: Invalid test case format. Expected a JSON object with 'version' and 'test_cases' fields.")
        print(f"{Fore.YELLOW}Note: Array format is no longer supported. Please use the new format:")
        print(f"{Fore.YELLOW}{{")
        print(f'{Fore.YELLOW}  "version": "1.0",')
        print(f'{Fore.YELLOW}  "test_cases": [...]')
        print(f"{Fore.YELLOW}}}")
        return 1
    
    if 'test_cases' not in test_case_data:
        print(f"{Fore.RED}Error: Missing 'test_cases' field in test case file")
        print(f"{Fore.YELLOW}Expected format: {{'version': '1.0', 'test_cases': [...]}}")
        return 1
    
    test_cases = test_case_data['test_cases']
    
    if not isinstance(test_cases, list):
        print(f"{Fore.RED}Error: 'test_cases' must be an array")
        return 1
    
    print(f"{Fore.GREEN}✓ Loaded {len(test_cases)} test cases from {test_cases_path}")
    
    # Get base_url from metadata if not provided
    metadata = test_case_data.get('metadata', {})
    base_url_from_metadata = metadata.get('base_url')
    
    if not base_url and base_url_from_metadata:
        base_url = base_url_from_metadata
        if not quiet:
            print(f"{Fore.CYAN}Using base URL from test case metadata: {base_url_from_metadata}")
    
    if not base_url:
        print(f"{Fore.RED}Error: Base URL is required. Please provide --base-url or ensure test case metadata includes base_url.")
        return 1
    
    # Execute tests
    print(f"\n{Fore.CYAN}Executing test cases...")
    runner = Runner(
        base_url=base_url,
        user1_token=user1_token if user1_token else None,
        user2_token=user2_token if user2_token else None,
        verbose=not quiet
    )
    
    results = runner.run_tests(test_cases)
    report = runner.generate_report()
    
    # Save report if requested
    if report_path:
        save_report(report, report_path, quiet)
    
    # Exit code based on results
    if report['vulnerable'] > 0:
        print(f"\n{Fore.RED}⚠ WARNING: Found {report['vulnerable']} potentially vulnerable endpoints!")
        return 1

    print(f"\n{Fore.GREEN}✓ All tests passed - no vulnerabilities detected")
    return 0


def handle_generate_from_http_request(
    http_request_file: Optional[str],
    http_request: Optional[str],
    base_url: Optional[str],
    user1_token: Optional[str],
    user2_token: Optional[str],
    output_path: Optional[str],
    generate_only: bool,
    vuln_type: str = "idor",
    quiet: bool = False
) -> int:
    """
    Generate test cases from HTTP request.
    
    Args:
        http_request_file: Path to file containing HTTP request
        http_request: Raw HTTP request text
        base_url: Base URL for API testing
        user1_token: Authentication token for user 1
        user2_token: Authentication token for user 2
        output_path: Optional path to save test cases
        generate_only: If True, only generate without executing
        quiet: Quiet mode flag
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    # Currently only IDOR is supported. This guard makes the CLI extensible
    # without changing behavior today.
    if vuln_type.lower() != "idor":
        print(f"{Fore.RED}Error: Unsupported vulnerability type '{vuln_type}'. Currently only 'idor' is supported.")
        return 1

    settings = get_settings()
    default_base_url = settings.base_url or 'http://localhost:5000'
    base_url = base_url if base_url else default_base_url
    
    # Load HTTP request
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 1: Load HTTP Request")
    print(f"{Fore.CYAN}{'='*70}")
    
    if http_request_file:
        if not os.path.exists(http_request_file):
            print(f"{Fore.RED}Error: HTTP request file not found: {http_request_file}")
            return 1
        with open(http_request_file, 'r', encoding='utf-8') as f:
            raw_request = f.read()
        if not quiet:
            print(f"{Fore.CYAN}Loading HTTP request from file...")
        print(f"{Fore.GREEN}✓ Loaded from file: {http_request_file}")
    else:
        raw_request = http_request
        if not quiet:
            print(f"{Fore.CYAN}Processing HTTP request...")
        print(f"{Fore.GREEN}✓ HTTP request received")
    
    # Initialize service
    service = IdorService(
        base_url=base_url,
        user1_token=user1_token,
        user2_token=user2_token
    )
    
    # Generate test cases
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 2: Parse HTTP Request → Convert to Endpoint Format → Generate Test Cases")
    print(f"{Fore.CYAN}{'='*70}")
    
    print(f"{Fore.CYAN}Generating {vuln_type.upper()} test cases from HTTP request...")
    test_case_result = service.generate_from_http_request(
        raw_request=raw_request,
        verbose=not quiet
    )
    
    return _handle_test_case_result(
        test_case_result=test_case_result,
        base_url=base_url,
        user1_token=user1_token,
        user2_token=user2_token,
        output_path=output_path,
        generate_only=generate_only,
        quiet=quiet
    )


def handle_generate_from_swagger(
    swagger_file: Optional[str],
    swagger_url: Optional[str],
    base_url: Optional[str],
    user1_token: Optional[str],
    user2_token: Optional[str],
    output_path: Optional[str],
    generate_only: bool,
    vuln_type: str = "idor",
    quiet: bool = False
) -> int:
    """
    Generate test cases from Swagger/OpenAPI specification.
    
    Args:
        swagger_file: Path to Swagger/OpenAPI file
        swagger_url: URL to Swagger/OpenAPI specification
        base_url: Base URL for API testing
        user1_token: Authentication token for user 1
        user2_token: Authentication token for user 2
        output_path: Optional path to save test cases
        generate_only: If True, only generate without executing
        quiet: Quiet mode flag
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    # Currently only IDOR is supported. This guard makes the CLI extensible
    # without changing behavior today.
    if vuln_type.lower() != "idor":
        print(f"{Fore.RED}Error: Unsupported vulnerability type '{vuln_type}'. Currently only 'idor' is supported.")
        return 1

    settings = get_settings()
    default_base_url = settings.base_url or 'http://localhost:5000'
    base_url = base_url if base_url else default_base_url
    
    # Initialize service
    service = IdorService(
        base_url=base_url,
        user1_token=user1_token,
        user2_token=user2_token
    )
    
    # Load Swagger
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 1: Load Swagger Specification")
    print(f"{Fore.CYAN}{'='*70}")
    
    print(f"{Fore.CYAN}Loading Swagger/OpenAPI specification...")
    if swagger_file:
        print(f"{Fore.GREEN}✓ Swagger file: {swagger_file}")
    else:
        print(f"{Fore.GREEN}✓ Swagger URL: {swagger_url}")
    
    # Generate test cases
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 2: Parse Swagger → Detect {vuln_type.upper()} Endpoints")
    print(f"{Fore.CYAN}{'='*70}")
    
    test_case_result = service.generate_from_swagger(
        swagger_file=swagger_file,
        swagger_url=swagger_url,
        verbose=not quiet
    )
    
    return _handle_test_case_result(
        test_case_result=test_case_result,
        base_url=base_url,
        user1_token=user1_token,
        user2_token=user2_token,
        output_path=output_path,
        generate_only=generate_only,
        quiet=quiet
    )


def _handle_test_case_result(
    test_case_result: Dict[str, Any],
    base_url: str,
    user1_token: Optional[str],
    user2_token: Optional[str],
    output_path: Optional[str],
    generate_only: bool,
    quiet: bool = False
) -> int:
    """
    Handle test case result: extract, save, and optionally execute.
    
    Args:
        test_case_result: Result dictionary from IdorService
        base_url: Base URL for API testing
        user1_token: Authentication token for user 1
        user2_token: Authentication token for user 2
        output_path: Optional path to save test cases
        generate_only: If True, only generate without executing
        quiet: Quiet mode flag
        
    Returns:
        Exit code (0 for success, 1 for failure)
    """
    # Extract test cases
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 3: Extract Test Cases")
    print(f"{Fore.CYAN}{'='*70}")
    
    if not isinstance(test_case_result, dict):
        print(f"{Fore.RED}Error: Invalid test case result format. Expected a dict with 'test_cases' field.")
        return 1
    
    if 'test_cases' not in test_case_result:
        print(f"{Fore.RED}Error: Missing 'test_cases' field in generated test case result")
        return 1
    
    test_cases = test_case_result['test_cases']
    metadata = test_case_result.get('metadata', {})
    
    if not isinstance(test_cases, list):
        print(f"{Fore.RED}Error: 'test_cases' must be an array")
        return 1
    
    if not quiet and metadata:
        print(f"{Fore.CYAN}Metadata:")
        for key, value in metadata.items():
            print(f"  • {key}: {value}")
    
    if len(test_cases) == 0:
        print(f"{Fore.YELLOW}No test cases were generated.")
        return 0
    
    print(f"{Fore.GREEN}✓ Generated {len(test_cases)} test cases")
    
    # Save test cases if requested
    if output_path:
        save_test_cases(test_case_result, output_path, quiet)
    
    # Generate only mode
    if generate_only:
        print(f"\n{Fore.GREEN}{'='*70}")
        print(f"{Fore.GREEN}Test case generation completed!")
        print(f"{Fore.GREEN}{'='*70}")
        return 0
    
    # Execute tests
    if not base_url:
        print(f"\n{Fore.RED}Error: --base-url is required to execute tests")
        return 1
    
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 5: Execute Test Cases")
    print(f"{Fore.CYAN}{'='*70}")
    
    if not quiet:
        print(f"{Fore.CYAN}Base URL: {base_url}")
        print(f"{Fore.CYAN}Total test cases: {len(test_cases)}")
    
    print(f"{Fore.CYAN}Executing test cases...")
    runner = Runner(
        base_url=base_url,
        user1_token=user1_token,
        user2_token=user2_token,
        verbose=not quiet
    )
    
    results = runner.run_tests(test_cases)
    report = runner.generate_report()
    
    if not quiet:
        print(f"\n{Fore.CYAN}Execution Summary:")
        print(f"  • Total tests: {report.get('total', 0)}")
        print(f"  • Vulnerable: {report.get('vulnerable', 0)}")
        print(f"  • Passed: {report.get('passed', 0)}")
        print(f"  • Errors: {report.get('errors', 0)}")
    
    # Exit code based on results
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}FINAL RESULT")
    print(f"{Fore.CYAN}{'='*70}")
    
    if report['vulnerable'] > 0:
        print(f"{Fore.RED}⚠ WARNING: Found {report['vulnerable']} potentially vulnerable endpoints!")
        return 1
    else:
        print(f"{Fore.GREEN}✓ All tests passed - no IDOR vulnerabilities detected")
        return 0


def save_test_cases(test_case_result: Dict[str, Any], output_path: str, quiet: bool = False) -> None:
    """
    Save test cases to file.
    
    Args:
        test_case_result: Test case result dictionary
        output_path: Path to save test cases
        quiet: Quiet mode flag
    """
    print(f"\n{Fore.CYAN}{'='*70}")
    print(f"{Fore.CYAN}STEP 4: Save Test Cases")
    print(f"{Fore.CYAN}{'='*70}")
    
    # If output doesn't have path, save to res/ directory
    if not os.path.dirname(output_path):
        output_path = os.path.join('res', output_path)
        # Ensure res directory exists
        os.makedirs('res', exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(test_case_result, f, indent=2, ensure_ascii=False)
    print(f"{Fore.GREEN}✓ Saved test cases to {output_path}")


def save_report(report: Dict[str, Any], report_path: str, quiet: bool = False) -> None:
    """
    Save test report to file.
    
    Args:
        report: Test report dictionary
        report_path: Path to save report
        quiet: Quiet mode flag
    """
    # If report doesn't have path, save to res/ directory
    if not os.path.dirname(report_path):
        report_path = os.path.join('res', report_path)
        # Ensure res directory exists
        os.makedirs('res', exist_ok=True)
    
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print(f"{Fore.GREEN}✓ Saved report to {report_path}")

