"""Utility package for shared helpers (HTTP, Swagger, ID utilities, etc.)."""

from .swagger_utils import load_swagger_spec  # noqa: F401
from .id_utils import (  # noqa: F401
    extract_path_parameters,
    extract_query_parameters,
    extract_request_body_ids,
    generate_test_id,
)


