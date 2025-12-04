"""Generic test generation service with pluggable vulnerability analyzers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, List, Dict, Any, Optional, Iterable


@dataclass
class DetectionResult:
    """
    Generic detection result for a single endpoint.

    This structure is intentionally close to the current IDOR flow so that
    existing components (like AITestCaseGenerator) can continue to work.
    """

    endpoint: Dict[str, Any]
    detection: Dict[str, Any]
    base_path: str = ""
    # Optional extra data (e.g. HTTP response examples)
    response_example: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Return a plain dict representation compatible with existing code."""
        data: Dict[str, Any] = {
            "endpoint": self.endpoint,
            "detection": self.detection,
            "base_path": self.base_path,
        }
        if self.response_example is not None:
            data["response_example"] = self.response_example
        return data


class VulnerabilityAnalyzer(Protocol):
    """
    Abstraction for a vulnerability-specific analyzer (IDOR, BAC, etc.).

    Implementations are responsible for:
    - Analysing Swagger/OpenAPI endpoints
    - Optionally analysing raw HTTP requests
    - Returning DetectionResult objects that can be fed into the generic
      AI-based test case generator.
    """

    name: str  # e.g. "IDOR", "BROKEN_ACCESS_CONTROL"

    def detect_from_swagger_endpoints(
        self,
        endpoints: List[Dict[str, Any]],
        base_path: str = "",
    ) -> List[DetectionResult]:
        ...

    def detect_from_http_requests(
        self,
        requests_list: Iterable[str],
    ) -> List[DetectionResult]:
        ...


class VulnerabilityTestGenerationService:
    """
    Generic service that orchestrates:
    - Input parsing (Swagger / HTTP requests) – handled outside
    - Vulnerability detection via a VulnerabilityAnalyzer
    - Test case generation via AITestCaseGenerator

    This class is deliberately small and generic so that different analyzers
    can be plugged in without changing the CLI or runner.
    """

    def __init__(
        self,
        analyzer: VulnerabilityAnalyzer,
    ) -> None:
        self.analyzer = analyzer

    def generate_from_swagger_endpoints(
        self,
        endpoints: List[Dict[str, Any]],
        base_path: str = "",
    ) -> Dict[str, Any]:
        """
        Run vulnerability detection + AI test case generation from Swagger endpoints.

        Returns a structure compatible with the existing CLI & Runner:
        {
            "version": "1.0",
            "test_cases": [...],
            "metadata": {...}
        }
        """
        from ..generation.ai_test_case_generator import AITestCaseGenerator  # lazy import
        from ..clients.ai_client import get_default_ai_client

        detections = self.analyzer.detect_from_swagger_endpoints(
            endpoints=endpoints,
            base_path=base_path,
        )

        if not detections:
            return {
                "version": "1.0",
                "test_cases": [],
                "metadata": {
                    "source": "swagger",
                    "total_endpoints": len(endpoints),
                    "vulnerable_endpoints": 0,
                    "analyzer": getattr(self.analyzer, "name", "unknown"),
                },
            }

        ai_client = get_default_ai_client()
        test_generator = AITestCaseGenerator(
            ai_client,
            available_endpoints=endpoints,
        )

        # AITestCaseGenerator currently expects a list[dict] in the IDOR format.
        raw_items = [d.to_dict() for d in detections]
        result = test_generator.generate_test_cases(raw_items)

        if isinstance(result, dict) and "test_cases" in result:
            test_cases = result["test_cases"]
            metadata = result.get("metadata", {})
        else:
            test_cases = result if isinstance(result, list) else []
            metadata = {}

        return {
            "version": "1.0",
            "test_cases": test_cases,
            "metadata": {
                "source": "swagger",
                "total_endpoints": len(endpoints),
                "vulnerable_endpoints": len(detections),
                "analyzer": getattr(self.analyzer, "name", "unknown"),
                **metadata,
            },
        }

    def generate_from_http_requests(
        self,
        requests_list: List[str],
        available_endpoints: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Run vulnerability detection + AI test case generation from raw HTTP requests.

        The caller is responsible for preparing `requests_list` (e.g. splitting
        a file into individual requests).
        """
        from ..generation.ai_test_case_generator import AITestCaseGenerator  # lazy import
        from ..clients.ai_client import get_default_ai_client

        detections = self.analyzer.detect_from_http_requests(requests_list)

        if not detections:
            return {
                "version": "1.0",
                "test_cases": [],
                "metadata": {
                    "source": "http_requests_multiple",
                    "total_requests": len(requests_list),
                    "total_endpoints": len(available_endpoints or []),
                    "vulnerable_endpoints": 0,
                    "analyzer": getattr(self.analyzer, "name", "unknown"),
                },
            }

        ai_client = get_default_ai_client()
        test_generator = AITestCaseGenerator(
            ai_client,
            available_endpoints=available_endpoints or [],
        )

        raw_items = [d.to_dict() for d in detections]
        result = test_generator.generate_test_cases(raw_items)

        if isinstance(result, dict) and "test_cases" in result:
            test_cases = result["test_cases"]
            metadata = result.get("metadata", {})
        else:
            test_cases = result if isinstance(result, list) else []
            metadata = {}

        return {
            "version": "1.0",
            "test_cases": test_cases,
            "metadata": {
                "source": "http_requests_multiple",
                "total_requests": len(requests_list),
                "total_endpoints": len(available_endpoints or []),
                "vulnerable_endpoints": len(detections),
                "analyzer": getattr(self.analyzer, "name", "unknown"),
                **metadata,
            },
        }


