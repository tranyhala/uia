"""
IDOR-specific prompt builders.

This module contains all prompt construction logic dedicated to IDOR/BOLA-style
vulnerabilities. The public, vuln-type–agnostic entry points live in
`prompts.py` and delegate into this module based on `vuln_type`.
"""

from typing import Dict, List, Any, Optional


def build_idor_http_to_endpoint_context(
    raw_text: str,
    response_data: Optional[Dict] = None,
) -> Dict[str, str]:
    """
    Build system + user messages for converting an HTTP request into a
    Swagger-like endpoint plus IDOR/BOLA detection metadata.
    """
    json_template = '''{
  "endpoint": {
    "method": "GET|POST|PUT|DELETE|PATCH",
    "path": "/api/resource/{paramName}",
    "operation": {
      "summary": "Brief description",
      "description": "Detailed description",
      "parameters": [
        {
          "name": "paramName",
          "in": "path|query|body",
          "required": true,
          "type": "string|integer|number|boolean",
          "description": "Parameter description"
        }
      ],
      "responses": {
        "200": {"description": "Success"},
        "403": {"description": "Forbidden"},
        "404": {"description": "Not Found"}
      }
    }
  },
  "detection": {
    "has_idor_potential": true,
    "idor_types": ["PATH_PARAMETER|QUERY_PARAMETER|BODY_PARAMETER|NESTED_RESOURCE"],
    "details": {
      "path_parameters": [{"name": "...", "required": true}],
      "query_parameters": [{"name": "...", "required": false}],
      "body_parameters": ["..."]
    },
    "requires_auth": true
  },
  "base_path": ""
}'''

    response_section = ""
    if response_data:
        # Handle both formats: parsed response dict or raw response string
        if isinstance(response_data, dict):
            status = response_data.get("status_code") or response_data.get("status")
            headers = response_data.get("headers", [])
            body = response_data.get("body", "")

            # Format headers
            if isinstance(headers, list):
                headers_str = "\n".join(
                    [
                        f"{h.get('key', '')}: {h.get('value', '')}"
                        for h in headers
                        if isinstance(h, dict)
                    ]
                )
            else:
                headers_str = str(headers)

            response_section = (
                f"\n\nHTTP Response:\nStatus: {status}\nHeaders:\n{headers_str}\nBody:\n{body}"
            )
        else:
            response_section = f"\n\nHTTP Response:\n{response_data}"

    user_content = f"""HTTP Request:
{raw_text}{response_section}

Please convert this HTTP request (and response if provided) into a Swagger/OpenAPI endpoint format and detect IDOR/BOLA potential.

Use the response data to better understand:
- Response structure and fields (to generate better setup/extract steps)
- Data relationships (e.g., if response contains userId or orderId, you can use it for IDOR/BOLA testing)
- Response schema (to generate more accurate assertions)

Respond with JSON only in this exact format:
{json_template}

Rules:
- Convert path segments that look like IDs (numbers, UUIDs) to {{paramName}} template format
- Identify ID-like parameters (containing 'id', 'uuid', 'key', 'token' in name)
- If response is provided, analyze it to understand data structure and relationships
- Use response fields to suggest better setup steps and extraction points
- Classify IDOR types: PATH_PARAMETER, QUERY_PARAMETER, BODY_PARAMETER, or NESTED_RESOURCE
- Check if request requires authentication based on headers (Authorization, X-API-Key, etc.)
- Infer parameter types based on values (numbers → integer, true/false → boolean, etc.)
- If no IDOR potential, set has_idor_potential to false
"""

    system_content = (
        "You are an API security expert that converts HTTP requests to Swagger/OpenAPI endpoint "
        "format and detects IDOR vulnerabilities. Always respond with valid JSON only."
    )

    return {
        "system": system_content,
        "user": user_content,
    }


def build_idor_swagger_detection_prompt(
    endpoints: List[Dict[str, Any]],
    base_path: str = "",
) -> Dict[str, str]:
    """
    Build system + user messages for detecting IDOR potential from Swagger endpoints.
    """
    json_template = '''[
  {
    "endpoint": {
      "method": "GET|POST|PUT|DELETE|PATCH",
      "path": "/api/resource/{paramName}",
      "operation": {
        "summary": "Brief description",
        "description": "Detailed description",
        "parameters": [...],
        "responses": {...}
      }
    },
    "detection": {
      "has_idor_potential": true,
      "idor_types": ["PATH_PARAMETER|QUERY_PARAMETER|BODY_PARAMETER|NESTED_RESOURCE"],
      "details": {
        "path_parameters": [{"name": "...", "required": true}],
        "query_parameters": [{"name": "...", "required": false}],
        "body_parameters": ["..."]
      },
      "requires_auth": true
    },
    "base_path": ""
  }
]'''

    # Format endpoints for prompt
    endpoints_text: List[str] = []
    for ep in endpoints:
        method = ep.get("method", "GET")
        path = ep.get("path", "")
        operation = ep.get("operation", {})
        summary = operation.get("summary", "")
        description = operation.get("description", "")
        parameters = operation.get("parameters", [])
        security = ep.get("security", operation.get("security", []))

        ep_text = f"""
Method: {method}
Path: {path}
Summary: {summary}
Description: {description}
Parameters: {len(parameters)} parameter(s)
  {_format_parameters(parameters)}
Security: {'Required' if security else 'Not specified'}
"""
        endpoints_text.append(ep_text.strip())

    endpoints_context = "\n\n---\n\n".join(endpoints_text)

    user_content = f"""Analyze the following Swagger/OpenAPI endpoints and detect IDOR (Insecure Direct Object Reference) vulnerabilities.

For each endpoint, determine:
1. If it has IDOR potential (parameters that identify resources: IDs, UUIDs, keys, tokens)
2. IDOR types: PATH_PARAMETER, QUERY_PARAMETER, BODY_PARAMETER, or NESTED_RESOURCE
3. Which parameters are ID-like and vulnerable
4. Whether authentication is required

Endpoints to analyze:
{endpoints_context}

Respond with JSON array in this exact format (only include endpoints with IDOR potential):
{json_template}

Rules:
- Only include endpoints that have IDOR potential (has_idor_potential: true)
- Identify ID-like parameters in path, query, or body:
  * Path parameters like {{userId}}, {{orderId}}, {{resourceId}}
  * Query parameters like ?userId=123, ?orderId=abc
  * Body fields like {{"userId": 123, "orderId": "abc"}}
- Check for authentication requirements from security definitions
- Classify NESTED_RESOURCE when multiple ID parameters exist (e.g., /users/{{userId}}/orders/{{orderId}})
- If an endpoint has no ID-like parameters, do NOT include it in the response
- Return empty array [] if no endpoints have IDOR potential
"""

    system_content = (
        "You are an API security expert specializing in detecting IDOR vulnerabilities. "
        "Analyze Swagger/OpenAPI endpoints and identify which ones are vulnerable to IDOR attacks. "
        "Always respond with valid JSON only."
    )

    return {
        "system": system_content,
        "user": user_content,
    }


def build_idor_test_case_prompt(
    pve: Dict[str, Any],
    available_endpoints: List[Dict[str, Any]],
) -> Dict[str, str]:
    """
    Build system + user messages for generating FULL IDOR test cases in one shot
    from a PVE and AVAILABLE ENDPOINTS.
    """
    pve_summary_lines = [
        f"METHOD: {pve.get('method', '')}",
        f"PATH: {pve.get('path', '')}",
        f"REQUIRES_AUTH: {pve.get('requires_auth', False)}",
        f"ISSUE_TYPE: {pve.get('issue_type', 'IDOR')}",
        f"SUBTYPES: {', '.join(pve.get('subtypes', []))}",
    ]
    pve_summary = "\n".join(pve_summary_lines)

    endpoints_lines: List[str] = []
    for ep in available_endpoints:
        method = ep.get("method", "")
        path = ep.get("path", "")
        op = ep.get("operation", {})
        summary = op.get("summary", "")
        if summary:
            endpoints_lines.append(f"- {method} {path} - {summary}")
        else:
            endpoints_lines.append(f"- {method} {path}")
    endpoints_block = "\n".join(endpoints_lines) if endpoints_lines else "(none)"

    json_template = '''{
  "version": "1.0",
  "test_cases": [
    {
      "id": "string",
      "name": "string",
      "description": "string",
      "enabled": true,
      "setup": [
        {
          "type": "http_request",
          "name": "string",
          "request": {
            "method": "GET|POST|PUT|PATCH|DELETE",
            "url": "{{baseUrl}}/PATH/TO/SETUP/ENDPOINT",
            "headers": {"Authorization": "Bearer {{user1_token}}"},
            "query": {},
            "body": {}
          },
          "extract": {"json_path": "$[0].id", "variable": "resourceId"}
        }
      ],
      "request": {
        "method": "GET|POST|PUT|PATCH|DELETE",
        "url": "{{baseUrl}}/PATH/WITH/{resourceId}",
        "headers": {"Authorization": "Bearer {{user2_token}}", "Accept": "application/json"},
        "query": null,
        "body": null
      },
      "assertions": [
        {"type": "status_code", "operator": "not_equals", "expected": 200},
        {"type": "status_code", "operator": "in", "expected": [403, 404]}
      ],
      "metadata": {
        "vulnerability_type": "IDOR",
        "vulnerability_subtype": "PATH_PARAMETER|QUERY_PARAMETER|BODY_PARAMETER|NESTED_RESOURCE",
        "endpoint": {"method": "GET|POST|PUT|PATCH|DELETE", "path": "/path/{resourceId}"}
      }
    }
  ]
}'''

    user_content = f"""You are an API security assistant generating COMPLETE IDOR test cases.

PVE (Potentially Vulnerable Endpoint) to focus on:
{pve_summary}

AVAILABLE ENDPOINTS (you must only use these when planning flows and building test cases):
{endpoints_block}

Your task:
- Internally design a minimal execution path (auth + producer + consumer) to reach and exercise the PVE.
- Then output ONLY the final test cases JSON in the following format (do not expose the intermediate plan):
{json_template}

Planning rules (apply them mentally, do not output the plan):
- AUTH: If REQUIRES_AUTH is true, you MUST use authentication/login endpoints from AVAILABLE ENDPOINTS to obtain at least two tokens:
  * One token for the legitimate owner of the resource (user1_token).
  * One token for a different user or attacker (user2_token).
- PRODUCER: Use list/create endpoints that naturally return IDs suitable for the PVE (e.g., list orders, create order) to obtain a valid resourceId.
- CONSUMER (HAPPY FLOW): Use the PVE with the legitimate token and resourceId to understand expected behavior (mentally).
- CONSUMER (ATTACK FLOW): In the final test case, the main request MUST represent an IDOR/BOLA attempt (e.g., using user2_token with a resourceId owned by user1).

Output rules:
- Respond ONLY with minified JSON matching the test_cases schema above.
- Do NOT output the execution path or any reasoning, only the JSON result.
- Do NOT invent new paths or methods; only use endpoints from AVAILABLE ENDPOINTS, adapting their paths to {{baseUrl}}.
- Use {{baseUrl}}, {{user1_token}}, {{user2_token}}, and resourceId-style placeholders consistently.
"""

    system_content = (
        "You are an API security assistant that only outputs JSON. "
        "Given a PVE and available endpoints, you design an internal execution path and then emit complete IDOR test cases."
    )

    return {
        "system": system_content,
        "user": user_content,
    }


def _format_parameters(parameters: List[Dict[str, Any]]) -> str:
    """Format parameters list for display in prompt."""
    if not parameters:
        return "  (none)"

    lines: List[str] = []
    for param in parameters[:10]:  # Limit to first 10 for brevity
        param_name = param.get("name", "")
        param_in = param.get("in", "")
        param_type = param.get("type", param.get("schema", {}).get("type", "string"))
        required = param.get("required", False)
        lines.append(f"  - {param_in}.{param_name} ({param_type}) {'required' if required else 'optional'}")

    if len(parameters) > 10:
        lines.append(f"  ... and {len(parameters) - 10} more")

    return "\n".join(lines) if lines else "  (none)"


