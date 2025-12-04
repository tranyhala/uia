"""
Centralized AI prompt templates.

This module exposes vuln-type–agnostic entry points, and delegates the actual
prompt text to subtype-specific modules (currently only IDOR).
"""

from typing import Dict, List, Any, Optional

from .prompts_idor import (
    build_idor_http_to_endpoint_context,
    build_idor_swagger_detection_prompt,
    build_idor_test_case_prompt,
    _format_parameters,
)


def build_test_case_prompt(
    pve: Dict[str, Any],
    available_endpoints: List[Dict[str, Any]],
    vuln_type: str = "idor",
) -> Dict[str, str]:
    """
    Generic entry point for building test case generation prompts.

    Args:
        pve: Potentially Vulnerable Endpoint dictionary with keys:
             method, path, requires_auth, issue_type, subtypes
        available_endpoints: List of all API endpoints for context
        vuln_type: Vulnerability type (currently only "idor" supported)

    Returns:
        Dict with "system" and "user" prompt strings.

    Currently supports:
    - vuln_type="idor" → IDOR/BOLA test case generation
    """
    vt = vuln_type.lower()
    if vt == "idor":
        return build_idor_test_case_prompt(pve, available_endpoints)
    raise ValueError(f"Unsupported vuln_type '{vuln_type}' for test case prompt builder")


def build_http_to_endpoint_context(
    raw_text: str,
    response_data: Optional[Dict] = None,
    vuln_type: str = "idor",
) -> Dict[str, str]:
    """
    Generic entry point for building HTTP→endpoint conversion prompts.

    Currently supports:
    - vuln_type="idor" → IDOR-specific prompt
    """
    vt = vuln_type.lower()
    if vt == "idor":
        return build_idor_http_to_endpoint_context(raw_text, response_data)
    raise ValueError(f"Unsupported vuln_type '{vuln_type}' for HTTP→endpoint prompt builder")


def build_swagger_idor_detection_prompt(
    endpoints: List[Dict[str, Any]],
    base_path: str = "",
) -> Dict[str, str]:
    """
    Backwards-compatible entry point for IDOR detection from Swagger.

    This is IDOR-specific by design; other vulnerability types should have
    their own builders in the future.
    """
    return build_idor_swagger_detection_prompt(endpoints, base_path)
