"""ID / parameter extraction helpers used in Swagger/OpenAPI processing."""

from __future__ import annotations

from typing import Dict, Any, List

import re


def extract_path_parameters(path: str) -> List[str]:
    """
    Extract path parameters from a path template.

    Example: "/api/users/{userId}/orders/{orderId}" -> ["userId", "orderId"]
    """
    pattern = r"\{([^}]+)\}"
    return re.findall(pattern, path)


def extract_query_parameters(parameters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Extract query parameters from Swagger/OpenAPI parameter objects.
    """
    if not parameters:
        return []

    return [param for param in parameters if param.get("in") == "query"]


def extract_request_body_ids(body_schema: Dict[str, Any]) -> List[str]:
    """
    Extract potential ID fields from request body schema.
    """
    ids: List[str] = []

    # Check properties in schema
    properties = body_schema.get("properties", {})
    for prop_name, prop_schema in properties.items():
        # Look for fields that might be IDs
        if "id" in prop_name.lower():
            ids.append(prop_name)

        # Check if it's a reference to a schema with ID
        if "$ref" in prop_schema:
            ref = prop_schema["$ref"]
            if "id" in ref.lower():
                ids.append(prop_name)

    return ids


def generate_test_id(base_path: str, method: str, test_type: str) -> str:
    """
    Generate a unique test ID.

    Args:
        base_path: API path
        method: HTTP method
        test_type: Type of test (e.g., "AI", "SMOKE")
    """
    path_slug = base_path.replace("/", "_").replace("{", "").replace("}", "").strip("_")
    return f"{method.upper()}_{path_slug}_{test_type}".upper()


