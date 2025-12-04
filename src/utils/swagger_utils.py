"""Swagger/OpenAPI related utilities."""

from __future__ import annotations

import json
from typing import Dict, Any, Optional

import requests
import yaml


def load_swagger_spec(file_path: Optional[str] = None, url: Optional[str] = None) -> Dict[str, Any]:
    """
    Load Swagger/OpenAPI specification from file or URL.

    Args:
        file_path: Path to Swagger file (YAML or JSON)
        url: URL to Swagger specification

    Returns:
        Parsed Swagger specification as dictionary
    """
    if file_path:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        if file_path.endswith(".yaml") or file_path.endswith(".yml"):
            return yaml.safe_load(content)
        return json.loads(content)

    if url:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        content_type = response.headers.get("content-type", "")
        if "yaml" in content_type or "yml" in content_type:
            return yaml.safe_load(response.text)
        return response.json()

    raise ValueError("Either file_path or url must be provided")


