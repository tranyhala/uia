"""
Core IDOR service that handles both Swagger and HTTP request inputs.
This service is used by the CLI interface.
"""
from __future__ import annotations

import json
import re
from typing import Dict, List, Optional, Any, Tuple

from ..utils.swagger_utils import load_swagger_spec
from ..utils.http_utils import parse_raw_http_request, parse_multiple_http_requests
from ..parser.swagger_parser import SwaggerParser
from .vuln_generation_service import (
    DetectionResult,
    VulnerabilityAnalyzer,
    VulnerabilityTestGenerationService,
)


class IdorAnalyzer(VulnerabilityAnalyzer):
    """
    IDOR-specific implementation of VulnerabilityAnalyzer.

    This class is a thin wrapper around the existing detection helpers so that
    we can plug IDOR into the new generic TestGenerationService without
    changing external behaviour.
    """

    name: str = "IDOR"

    @staticmethod
    def _normalize_detection(raw_detection: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize raw IDOR-specific detection fields into a generic schema.

        Generic fields:
        - has_issue: bool
        - issue_type: str (e.g. "IDOR")
        - subtypes: list[str] (e.g. ["PATH_PARAMETER"])
        - requires_auth: bool
        """
        raw_detection = raw_detection or {}
        has_idor = raw_detection.get("has_idor_potential", False)
        idor_types = raw_detection.get("idor_types", [])
        requires_auth = raw_detection.get("requires_auth", False)

        normalized = {
            **raw_detection,
            "has_issue": has_idor,
            "issue_type": "IDOR",
            "subtypes": idor_types,
            "requires_auth": requires_auth,
        }
        return normalized

    def _detect_idor_dicts_from_swagger(
        self,
        endpoints: List[Dict[str, Any]],
        base_path: str = "",
    ) -> List[Dict[str, Any]]:
        """
        Internal helper that calls the AI backend and returns the raw
        IDOR detection dictionaries (for backward compatibility).
        """
        from ..clients.prompts import build_swagger_idor_detection_prompt
        from ..clients.ai_client import get_default_ai_client, AIClient

        # Build prompt for AI
        prompt_messages = build_swagger_idor_detection_prompt(endpoints, base_path)

        ai_client = get_default_ai_client()
        messages = [
            {
                "role": "system",
                "content": prompt_messages["system"],
            },
            {
                "role": "user",
                "content": prompt_messages["user"],
            },
        ]

        response = ai_client.chat_completion(
            messages=messages,
            temperature=0.1,
            max_tokens=4000,
        )

        # Extract JSON from response
        content = response["choices"][0]["message"]["content"]
        result = AIClient.extract_json_from_content(content)

        # Validate and normalize format
        if isinstance(result, list):
            for item in result:
                if "base_path" not in item:
                    item["base_path"] = base_path
            return result
        if isinstance(result, dict):
            if "base_path" not in result:
                result["base_path"] = base_path
            return [result]
        return []

    def detect_from_swagger_endpoints(
        self,
        endpoints: List[Dict[str, Any]],
        base_path: str = "",
    ) -> List[DetectionResult]:
        raw_results = self._detect_idor_dicts_from_swagger(endpoints, base_path)
        detections: List[DetectionResult] = []

        for item in raw_results:
            endpoint = item.get("endpoint", {})
            detection = self._normalize_detection(item.get("detection", {}))
            bp = item.get("base_path", base_path or "")
            response_example = item.get("response_example")
            detections.append(
                DetectionResult(
                    endpoint=endpoint,
                    detection=detection,
                    base_path=bp,
                    response_example=response_example,
                )
            )

        return detections

    def detect_from_http_requests(
        self,
        requests_list: List[str],
    ) -> List[DetectionResult]:
        """
        Reuse the legacy multi-request flow to keep behaviour identical.

        We call convert_http_request_to_idor_endpoints_with_ai() for each raw
        request and then filter on has_idor_potential, mirroring the original
        implementation in IdorService.generate_from_multiple_http_requests().
        """
        detections: List[DetectionResult] = []

        for raw_req in requests_list:
            try:
                parsed = parse_raw_http_request(raw_req)
                response_data = parsed.get("response")

                endpoints = convert_http_request_to_idor_endpoints_with_ai(
                    raw_request=raw_req
                )

                for ep_item in endpoints:
                    detection = self._normalize_detection(ep_item.get("detection", {}) or {})
                    if not detection.get("has_idor_potential", False):
                        continue

                    endpoint = ep_item.get("endpoint", {}) or {}
                    base_path = ep_item.get("base_path", "") or ""

                    response_example = ep_item.get("response_example") or response_data

                    detections.append(
                        DetectionResult(
                            endpoint=endpoint,
                            detection=detection,
                            base_path=base_path,
                            response_example=response_example,
                        )
                    )
            except Exception:
                # Keep behaviour similar to old flow: log/skip per-request errors.
                continue

        return detections


def convert_http_request_to_idor_endpoints_with_ai(
    raw_request: Optional[str] = None,
    parsed_request: Optional[Dict] = None,
    request_record: Optional[Any] = None
) -> List[Dict[str, Any]]:
    """
    Convert HTTP request to Swagger-like IDOR endpoint format using AI (configurable provider).
    This provides better inference of types, descriptions, and endpoint structure.
    
    Args:
        raw_request: Raw HTTP request text string
        parsed_request: Already parsed request dictionary
        request_record: Optional request object with method, path, body, headers, raw attributes
    
    Returns format:
    [
        {
            'endpoint': {
                'method': 'GET',
                'path': '/api/users/{userId}',
                'operation': {...}
            },
            'detection': {
                'has_idor_potential': True,
                'idor_types': ['PATH_PARAMETER'],
                'details': {...},
                'requires_auth': True
            },
            'base_path': ''
        }
    ]
    """
    # Parse request if needed
    response_data = None
    if request_record:
        method = request_record.method
        path = request_record.path
        body = request_record.body or ''
        headers = getattr(request_record, 'headers', [])
        raw_text = getattr(request_record, 'raw', '')
    elif parsed_request:
        method = parsed_request['method']
        path = parsed_request['path']
        body = parsed_request.get('body', '')
        headers = parsed_request.get('headers', [])
        raw_text = parsed_request.get('raw', '')
        response_data = parsed_request.get('response')  # Include response if available
    elif raw_request:
        parsed = parse_raw_http_request(raw_request)
        method = parsed['method']
        path = parsed['path']
        body = parsed.get('body', '')
        headers = parsed.get('headers', [])
        raw_text = raw_request
        response_data = parsed.get('response')  # Include response if available
    else:
        raise ValueError("Must provide one of: raw_request, parsed_request, or request_record")
    
    # Build context for AI using centralized prompt
    from ..clients.prompts import build_http_to_endpoint_context
    from ..clients.ai_client import get_default_ai_client, AIClient
    
    # Use centralized prompt builder (handles response if present)
    prompt_messages = build_http_to_endpoint_context(raw_text, response_data)
    
    ai_client = get_default_ai_client()
    messages = [
        {
            "role": "system",
            "content": prompt_messages["system"]
        },
        {
            "role": "user",
            "content": prompt_messages["user"]
        }
    ]
    
    response = ai_client.chat_completion(
        messages=messages,
        temperature=0.1,
        max_tokens=2000
    )
    
    # Extract JSON from response
    content = response['choices'][0]['message']['content']
    result = AIClient.extract_json_from_content(content)
    
    # Validate and normalize format
    if isinstance(result, list):
        return result
    elif isinstance(result, dict):
        # Single endpoint
        return [result]
    else:
        raise ValueError("Invalid response format from AI")


class IdorService:
    """
    Core service for IDOR test case generation.
    Handles both Swagger specifications and HTTP requests.
    Used by the CLI interface.
    """
    
    def __init__(
        self,
        base_url: str,
        user1_token: Optional[str] = None,
        user2_token: Optional[str] = None
    ):
        """
        Initialize the IDOR service.
        
        Args:
            base_url: Base URL of the target API
            user1_token: Authentication token for user 1
            user2_token: Authentication token for user 2
        """
        self.base_url = base_url.rstrip('/')
        self.user1_token = user1_token
        self.user2_token = user2_token
        # Internal generic service (pluggable analyzers in the future)
        self._test_service = VulnerabilityTestGenerationService(IdorAnalyzer())
    
    def generate_from_swagger(
        self,
        swagger_file: Optional[str] = None,
        swagger_url: Optional[str] = None,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Generate IDOR test cases from Swagger/OpenAPI specification using AI.
        
        Args:
            swagger_file: Path to Swagger file (JSON or YAML)
            swagger_url: URL to Swagger specification
            verbose: Whether to print detailed progress
            
        Returns:
            Dictionary with 'version' and 'test_cases' array
        """
        # Load Swagger spec
        if verbose:
            print(f"  → Loading Swagger specification...")
        spec = load_swagger_spec(file_path=swagger_file, url=swagger_url)
        if verbose:
            print(f"  ✓ Swagger spec loaded")

        # Parse Swagger
        if verbose:
            print(f"  → Parsing Swagger specification...")
        swagger_parser = SwaggerParser(spec)
        endpoints = swagger_parser.get_all_endpoints()
        if verbose:
            print(f"  ✓ Found {len(endpoints)} endpoints")

        # Detect IDOR endpoints + generate test cases via generic service
        if verbose:
            print(f"  → Detecting IDOR potential using AI...")
        base_path = swagger_parser.get_base_path() or ''
        result = self._test_service.generate_from_swagger_endpoints(
            endpoints=endpoints,
            base_path=base_path,
        )

        # For backward compatibility, keep IDOR-specific metadata keys
        metadata = result.get("metadata", {})
        metadata.setdefault("idor_endpoints", metadata.get("vulnerable_endpoints", 0))
        metadata.setdefault("source", "swagger")
        metadata.setdefault("total_endpoints", len(endpoints))
        result["metadata"] = metadata

        if verbose:
            idor_count = metadata.get("idor_endpoints", 0)
            print(f"  ✓ Found {idor_count} endpoints with IDOR potential")

        return result
    
    def generate_from_http_request(
        self,
        raw_request: Optional[str] = None,
        parsed_request: Optional[Dict] = None,
        request_record: Optional[Any] = None,
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Generate IDOR test cases from HTTP request(s).
        Supports both single request and multiple requests in one file.
        Uses unified flow: parse all requests → convert to endpoints → detect IDOR → generate test cases.
        
        Args:
            raw_request: Raw HTTP request text (from Burp/Postman/mitmproxy)
                        Can contain multiple requests separated by empty lines or delimiters
            parsed_request: Already parsed request dict (from parse_raw_http_request) - single request only
            request_record: Optional request object with method, path, body, headers, raw attributes - single request only
            verbose: Whether to print detailed progress
            
        Returns:
            Dictionary with 'version' and 'test_cases' array
        """
        # Convert to list of raw request strings for unified processing
        if request_record:
            # Convert RequestRecord to raw request string
            raw_text = getattr(request_record, 'raw', '')
            if not raw_text:
                # Reconstruct from record
                method = request_record.method
                path = request_record.path
                headers = getattr(request_record, 'headers', [])
                body = request_record.body or ''
                
                raw_lines = [f"{method} {path} HTTP/1.1"]
                if isinstance(headers, list):
                    for h in headers:
                        if isinstance(h, dict):
                            raw_lines.append(f"{h.get('key', '')}: {h.get('value', '')}")
                raw_lines.append('')
                if body:
                    raw_lines.append(body)
                raw_text = '\n'.join(raw_lines)
            requests_list = [raw_text]
        elif parsed_request:
            # Convert parsed request to raw request string
            raw_text = parsed_request.get('raw', '')
            if not raw_text:
                # Reconstruct from parsed dict
                method = parsed_request.get('method', 'GET')
                path = parsed_request.get('path', '/')
                headers = parsed_request.get('headers', [])
                body = parsed_request.get('body', '')
                
                raw_lines = [f"{method} {path} HTTP/1.1"]
                if isinstance(headers, list):
                    for h in headers:
                        if isinstance(h, dict):
                            raw_lines.append(f"{h.get('key', '')}: {h.get('value', '')}")
                raw_lines.append('')
                if body:
                    raw_lines.append(body)
                raw_text = '\n'.join(raw_lines)
            requests_list = [raw_text]
        elif raw_request:
            # Parse raw request(s) - may contain multiple requests
            requests_list = parse_multiple_http_requests(raw_request)
        else:
            raise ValueError("Must provide one of: raw_request, parsed_request, or request_record")
        
        # Unified flow: process all requests the same way (like Swagger)
        return self.generate_from_multiple_http_requests(requests_list, verbose=verbose)
    
    def generate_from_multiple_http_requests(
        self,
        requests_list: List[str],
        verbose: bool = False
    ) -> Dict[str, Any]:
        """
        Generate IDOR test cases from multiple HTTP requests (similar to Swagger flow).
        Process all requests, collect IDOR endpoints, then generate test cases once.
        
        Args:
            requests_list: List of raw HTTP request strings
            verbose: Whether to print detailed progress
            
        Returns:
            Dictionary with 'version' and 'test_cases' array
        """
        # Unified message for single vs multiple
        if len(requests_list) == 1:
            if verbose:
                print(f"  → Parsing HTTP request...")
        else:
            if verbose:
                print(f"  → Detected {len(requests_list)} HTTP requests, parsing all...")

        # Collect endpoints for context and attempt to infer base URL
        all_endpoints: List[Dict[str, Any]] = []
        extracted_base_url: Optional[str] = None

        for idx, raw_req in enumerate(requests_list, 1):
            try:
                if verbose:
                    print(f"  → Processing request {idx}/{len(requests_list)}...")

                parsed = parse_raw_http_request(raw_req)

                # Extract base URL from Host header if available
                if not extracted_base_url:
                    headers = parsed.get('headers', [])
                    for header in headers:
                        if isinstance(header, dict):
                            key = header.get('key', '').lower()
                            value = header.get('value', '').strip()
                            if key == 'host':
                                version = parsed.get('version', 'HTTP/1.1')
                                protocol = 'https' if '2' in version or '1.1' in version else 'http'
                                extracted_base_url = f"{protocol}://{value}"
                                break

                # Convert to endpoint format using AI for context only
                endpoints = convert_http_request_to_idor_endpoints_with_ai(
                    raw_request=raw_req
                )
                for ep_item in endpoints:
                    ep = ep_item.get('endpoint', {})
                    all_endpoints.append({
                        'method': ep.get('method'),
                        'path': ep.get('path')
                    })
            except Exception as e:
                if verbose:
                    print(f"  ⚠ Failed to process request {idx}: {e}")
                continue

        # Use generic test service with IDOR analyzer
        if verbose:
            print(f"  → Detecting IDOR potential using AI...")

        result = self._test_service.generate_from_http_requests(
            requests_list=requests_list,
            available_endpoints=all_endpoints,
        )

        metadata = result.get("metadata", {})
        metadata.setdefault("idor_endpoints", metadata.get("vulnerable_endpoints", 0))
        metadata.setdefault("source", "http_requests_multiple")
        metadata.setdefault("total_requests", len(requests_list))
        metadata.setdefault("total_endpoints", len(all_endpoints))

        # Add base_url to metadata if extracted from Host header
        if extracted_base_url and "base_url" not in metadata:
            metadata["base_url"] = extracted_base_url

        result["metadata"] = metadata

        if verbose:
            print(f"  ✓ Processed {len(requests_list)} requests")
            idor_count = metadata.get("idor_endpoints", 0)
            print(f"  ✓ Found {idor_count} endpoints with IDOR potential")

        return result
