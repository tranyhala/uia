"""
Generate generic security test cases using AI (configurable provider).
"""

from typing import Dict, Any, List, Optional

from ..clients.ai_client import AIClient


class AITestCaseGenerator:
    """Use AI to produce generic test cases for detected endpoints."""

    def __init__(self, client: AIClient, available_endpoints: Optional[List[Dict[str, Any]]] = None):
        self.client = client
        self.available_endpoints = available_endpoints or []

    def _build_pve(
        self,
        endpoint: Dict[str, Any],
        detection: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Build a PVE (Potentially Vulnerable Endpoint) dict from endpoint and detection.

        Args:
            endpoint: Endpoint dictionary with method, path, operation
            detection: Detection results with has_idor_potential, idor_types, requires_auth, etc.

        Returns:
            PVE dict with method, path, requires_auth, issue_type, subtypes
        """
        # Generic, analyzer-agnostic fields (with IDOR-compatible fallback)
        issue_type = detection.get("issue_type", "IDOR")
        subtypes = detection.get("subtypes") or detection.get("idor_types", [])

        return {
            "method": endpoint.get("method", ""),
            "path": endpoint.get("path", ""),
            "requires_auth": detection.get("requires_auth", False),
            "issue_type": issue_type,
            "subtypes": subtypes,
        }

    def generate_test_cases(self, idor_endpoints: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate test cases for a list of detected endpoints via AI.

        Args:
            idor_endpoints: List of dicts, each with "endpoint", "detection", optionally "base_path"

        Returns:
            Test case file dict with "version" and "test_cases" keys.
        """
        all_test_cases = []

        for item in idor_endpoints:
            endpoint = item["endpoint"]
            detection = item["detection"]

            try:
                pve = self._build_pve(endpoint, detection)
                response = self.client.generate_test_case(pve, self.available_endpoints)

                # Response should be {"version": "1.0", "test_cases": [...]}
                test_cases = response.get("test_cases", [])
                
                # Add backward-compatible metadata to each test case
                for tc in test_cases:
                    metadata = tc.setdefault("metadata", {})
                    
                    # Generic vulnerability metadata
                    issue_type = detection.get("issue_type", "IDOR")
                    subtypes = detection.get("subtypes") or detection.get("idor_types", ["UNKNOWN"])
                    metadata.setdefault("vulnerability_type", issue_type)
                    metadata.setdefault("vulnerability_subtype", subtypes[0] if subtypes else "UNKNOWN")

                    # Backward-compatible IDOR-specific metadata
                    metadata.setdefault("idor_type", subtypes[0] if subtypes else "UNKNOWN")

                    metadata.setdefault(
                        "endpoint",
                        {"method": endpoint["method"], "path": endpoint["path"]},
                    )

                all_test_cases.extend(test_cases)

            except Exception as exc:
                # If AI fails for an endpoint, skip it but continue
                print(f"Failed to generate test case via AI for {endpoint['method']} {endpoint['path']}: {exc}")

        return {
            "version": "1.0",
            "test_cases": all_test_cases,
        }
