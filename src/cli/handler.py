#!/usr/bin/env python3
"""
CLI handler for the security test generator.
Handles argument parsing, config loading, validation, and command routing.
"""

import argparse
import json
import sys
import os
from typing import Optional
from colorama import init, Fore, Style

from .commands import (
    handle_load_and_run,
    handle_generate_from_http_request,
    handle_generate_from_swagger
)

init(autoreset=True)


def load_config_file(config_path: str) -> dict:
    """
    Load configuration from JSON file.
    
    Args:
        config_path: Path to configuration file
        
    Returns:
        Dictionary with configuration values
    """
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    return config


def merge_config_to_args(args: argparse.Namespace, config: dict) -> argparse.Namespace:
    """
    Merge configuration file values into argparse Namespace.
    CLI arguments have priority over config file values.
    
    Args:
        args: Parsed arguments namespace
        config: Configuration dictionary
        
    Returns:
        Updated arguments namespace
    """
    # Input options
    if 'input' in config:
        input_config = config['input']
        if not args.swagger and input_config.get('swagger'):
            args.swagger = input_config['swagger']
        if not args.swagger_url and input_config.get('swagger_url'):
            args.swagger_url = input_config['swagger_url']
        if not args.http_request and input_config.get('http_request'):
            args.http_request = input_config['http_request']
        if not args.http_request_file and input_config.get('http_request_file'):
            args.http_request_file = input_config['http_request_file']
        if not args.load_test_cases and input_config.get('load_test_cases'):
            args.load_test_cases = input_config['load_test_cases']
    
    # Base URL
    if not args.base_url and config.get('base_url'):
        args.base_url = config['base_url']
    
    # Authentication
    if 'authentication' in config:
        auth_config = config['authentication']
        
        # User 1
        if 'user1' in auth_config:
            user1 = auth_config['user1']
            if not args.user1_token and user1.get('token'):
                args.user1_token = user1['token']
        
        # User 2
        if 'user2' in auth_config:
            user2 = auth_config['user2']
            if not args.user2_token and user2.get('token'):
                args.user2_token = user2['token']
    
    # Output options
    if 'output' in config:
        output_config = config['output']
        # For boolean flags, only set if not already set and config has explicit value
        if not hasattr(args, 'generate_only') or not args.generate_only:
            if output_config.get('generate_only') is not None:
                args.generate_only = output_config['generate_only']
        if not args.output and output_config.get('output_file'):
            args.output = output_config['output_file']
        if not args.report and output_config.get('report_file'):
            args.report = output_config['report_file']
        if not hasattr(args, 'quiet') or not args.quiet:
            if output_config.get('quiet') is not None:
                args.quiet = output_config['quiet']
    
    return args


def create_argument_parser() -> argparse.ArgumentParser:
    """
    Create and configure argument parser.
    
    Returns:
        Configured ArgumentParser instance
    """
    parser = argparse.ArgumentParser(
        description='API Security Test Case Generator - currently focused on IDOR (Insecure Direct Object Reference) vulnerabilities',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test from Swagger file
  python -m src --swagger swagger.json --base-url http://api.example.com
  
  # Test from Swagger URL
  python -m src --swagger-url https://api.example.com/swagger.json --base-url http://api.example.com
  
  # Test from HTTP request (raw text)
  python -m src --http-request "$(cat request.txt)" --base-url http://api.example.com
  
  # Test from HTTP request file
  python -m src --http-request-file request.txt --base-url http://api.example.com
  
  # With authentication tokens
  python -m src --swagger swagger.json --base-url http://api.example.com \\
    --user1-token "token1" --user2-token "token2"
  
  # Generate test cases only (no execution)
  python -m src --swagger swagger.json --generate-only --output test_cases.json
  
  # Load and run existing test cases
  python -m src --load-test-cases test_cases.json --base-url http://api.example.com \\
    --user1-token "token1" --user2-token "token2"
  
  # Using config file
  python -m src --config config.json
        """
    )
    
    # Config file option (must be parsed early)
    parser.add_argument('--config', '-c', type=str,
                       help='Path to configuration file (JSON format). CLI arguments override config values.')
    
    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=False)
    input_group.add_argument('--swagger', '-s', type=str, help='Path to Swagger/OpenAPI file (JSON or YAML)')
    input_group.add_argument('--swagger-url', '-u', type=str, help='URL to Swagger/OpenAPI specification')
    input_group.add_argument('--http-request', type=str, help='Raw HTTP request text (from Burp/Postman/mitmproxy)')
    input_group.add_argument('--http-request-file', type=str, help='Path to file containing raw HTTP request')
    input_group.add_argument('--load-test-cases', '-l', type=str, help='Load test cases from JSON file and execute them')
    
    # Base URL
    parser.add_argument('--base-url', '-b', type=str, required=False,
                       help='Base URL of the API to test (required if executing tests)')
    
    # Authentication - Direct tokens
    parser.add_argument('--user1-token', type=str, help='Authentication token for user 1')
    parser.add_argument('--user2-token', type=str, help='Authentication token for user 2')
    
    # Vulnerability type (extensible for future analyzers)
    parser.add_argument(
        '--vuln-type',
        type=str,
        default='idor',
        help='Type of vulnerability to target (currently only "idor" is supported).',
    )

    # Output options
    parser.add_argument('--generate-only', action='store_true', 
                       help='Only generate test cases, do not execute them')
    parser.add_argument('--output', '-o', type=str, 
                       help='Output file for generated test cases (JSON format)')
    parser.add_argument('--report', '-r', type=str,
                       help='Output file for test report (JSON format)')
    parser.add_argument('--quiet', '-q', action='store_true',
                       help='Quiet mode (less verbose output)')
    
    return parser


def parse_and_validate_args(parser: argparse.ArgumentParser):
    """
    Parse and validate command line arguments.
    
    Args:
        parser: Argument parser instance
        
    Returns:
        Tuple of (parsed args, exit_code). If validation fails, returns (None, exit_code).
    """
    args = parser.parse_args()
    
    # Load config file if provided
    if args.config:
        if not args.quiet:
            print(f"{Fore.CYAN}Loading configuration from {args.config}...")
        try:
            config = load_config_file(args.config)
            args = merge_config_to_args(args, config)
            if not args.quiet:
                print(f"{Fore.GREEN}✓ Configuration loaded")
        except Exception as e:
            print(f"{Fore.RED}Error loading config file: {e}")
            return None, 1
    
    # Validate arguments
    if args.load_test_cases:
        # When loading test cases, base-url can come from metadata or CLI
        # We'll check this later after loading the file
        pass
    elif not args.swagger and not args.swagger_url and not args.http_request and not args.http_request_file:
        parser.error("One of --swagger/-s, --swagger-url/-u, --http-request, --http-request-file, or --load-test-cases/-l is required.")
    
    # Validate base-url requirement
    if not args.generate_only and not args.load_test_cases and not args.base_url:
        parser.error("--base-url/-b is required when executing tests. Use --generate-only to skip execution.")
    
    return args, 0


def main() -> int:
    """
    Main CLI entry point.
    Parses arguments, validates them, and routes to appropriate command handler.
    
    Returns:
        Exit code (0 for success, non-zero for failure)
    """
    parser = create_argument_parser()
    args, exit_code = parse_and_validate_args(parser)
    
    if exit_code != 0 or args is None:
        return exit_code
    
    try:
        # Route to appropriate command handler
        if args.load_test_cases:
            return handle_load_and_run(
                test_cases_path=args.load_test_cases,
                base_url=args.base_url,
                user1_token=args.user1_token,
                user2_token=args.user2_token,
                report_path=args.report,
                vuln_type=args.vuln_type,
                quiet=args.quiet,
            )
        elif args.http_request or args.http_request_file:
            return handle_generate_from_http_request(
                http_request_file=args.http_request_file,
                http_request=args.http_request,
                base_url=args.base_url,
                user1_token=args.user1_token,
                user2_token=args.user2_token,
                output_path=args.output,
                generate_only=args.generate_only,
                vuln_type=args.vuln_type,
                quiet=args.quiet,
            )
        else:
            # Swagger input
            return handle_generate_from_swagger(
                swagger_file=args.swagger,
                swagger_url=args.swagger_url,
                base_url=args.base_url,
                user1_token=args.user1_token,
                user2_token=args.user2_token,
                output_path=args.output,
                generate_only=args.generate_only,
                vuln_type=args.vuln_type,
                quiet=args.quiet,
            )
    
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Interrupted by user")
        return 130
    except Exception as e:
        print(f"\n{Fore.RED}Error: {str(e)}")
        if not args.quiet:
            import traceback
            traceback.print_exc()
        return 1

