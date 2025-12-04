"""HTTP request parsing helpers used across services/analyzers."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple


def parse_raw_http_request(raw_text: str) -> Dict:
    """
    Parse a raw HTTP request string into structured components.
    Optionally supports request + response pair separated by '---'.

    Returns a dict with method, path, version, headers (list of dict),
    body, response (optional), and raw_text.
    """
    normalized = raw_text.replace("\r\n", "\n").strip()

    # Check if response is present - look for '---' delimiter
    delimiter_match = re.search(r"\n---+\n", normalized)

    if delimiter_match:
        # Request and response separated by '---'
        split_pos = delimiter_match.start()
        request_text = normalized[:split_pos].strip()
        response_text = normalized[delimiter_match.end():].strip()
    else:
        # Request only (no response)
        response_text = None

    if response_text:
        # Parse request part
        request_lines = request_text.split("\n")
        request_line = request_lines.pop(0) if request_lines else "GET / HTTP/1.1"
        method, path, version = _split_request_line(request_line)

        request_headers, request_body_lines = _split_headers_body(request_lines)
        header_pairs = []
        for header in request_headers:
            if ":" not in header:
                continue
            name, value = header.split(":", 1)
            header_pairs.append({"key": name.strip(), "value": value.strip()})

        request_body = "\n".join(request_body_lines).strip()

        # Parse response part
        response_lines = response_text.split("\n")
        status_line = response_lines.pop(0) if response_lines else ""
        response_headers, response_body_lines = _split_headers_body(response_lines)

        response_header_pairs = []
        for header in response_headers:
            if ":" not in header:
                continue
            name, value = header.split(":", 1)
            response_header_pairs.append({"key": name.strip(), "value": value.strip()})

        response_body = "\n".join(response_body_lines).strip()

        # Extract status code from status line
        status_code = None
        status_match = re.match(r"HTTP/1\.\d\s+(\d{3})", status_line, re.IGNORECASE)
        if status_match:
            status_code = int(status_match.group(1))

        return {
            "method": method,
            "path": path,
            "version": version,
            "headers": header_pairs,
            "body": request_body,
            "response": {
                "status_line": status_line,
                "status_code": status_code,
                "headers": response_header_pairs,
                "body": response_body,
                "raw": response_text,
            },
            "raw": normalized,
        }

    # Request only (no response)
    lines = normalized.split("\n")
    request_line = lines.pop(0) if lines else "GET / HTTP/1.1"
    method, path, version = _split_request_line(request_line)

    headers, body_lines = _split_headers_body(lines)
    header_pairs = []
    for header in headers:
        if ":" not in header:
            continue
        name, value = header.split(":", 1)
        header_pairs.append({"key": name.strip(), "value": value.strip()})

    body = "\n".join(body_lines).strip()

    return {
        "method": method,
        "path": path,
        "version": version,
        "headers": header_pairs,
        "body": body,
        "response": None,
        "raw": normalized,
    }


def parse_multiple_http_requests(raw_text: str) -> List[str]:
    """
    Split a file containing multiple HTTP requests (with optional responses)
    into individual request strings.

    Each request-response pair is separated by delimiter `===` (triple equals).
    Within a pair, request and response are separated by `---` (triple dashes).
    """
    normalized = raw_text.replace("\r\n", "\n")

    # Split by delimiter `===` - these separate request-response pairs
    # Note: We check for `===` at start of line to avoid splitting on `---`
    delimiter_pattern = re.compile(r"^===+", re.MULTILINE)
    if delimiter_pattern.search(normalized):
        parts = delimiter_pattern.split(normalized)
        pairs = [part.strip() for part in parts if part.strip()]
        if pairs:
            # Filter to only include valid HTTP requests
            http_methods = ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]
            valid_pairs = []
            for pair in pairs:
                first_line = pair.split("\n")[0].strip()
                if any(first_line.upper().startswith(method + " ") for method in http_methods):
                    valid_pairs.append(pair)
            return valid_pairs if valid_pairs else [raw_text.strip()]

    # Fallback: entire content as single request (may include response separated by `---`)
    return [normalized.strip()]


def _split_request_line(request_line: str) -> Tuple[str, str, str]:
    parts = request_line.split()
    if len(parts) == 3:
        return parts[0], parts[1], parts[2]
    if len(parts) == 2:
        return parts[0], parts[1], "HTTP/1.1"
    return "GET", "/", "HTTP/1.1"


def _split_headers_body(lines: List[str]) -> Tuple[List[str], List[str]]:
    for idx, line in enumerate(lines):
        if line.strip() == "":
            return lines[:idx], lines[idx + 1 :]
    return lines, []


