"""Parser for Swagger/OpenAPI specifications"""

from typing import Dict, Any, List, Optional
from ..utils.id_utils import (
    extract_path_parameters,
    extract_query_parameters,
    extract_request_body_ids,
)


class SwaggerParser:
    """Parse and analyze Swagger/OpenAPI specifications"""
    
    def __init__(self, spec: Dict[str, Any]):
        """
        Initialize parser with Swagger specification
        
        Args:
            spec: Parsed Swagger/OpenAPI specification dictionary
        """
        self.spec = spec
        self.openapi_version = self._detect_openapi_version()
    
    def _detect_openapi_version(self) -> str:
        """Detect OpenAPI version"""
        if 'swagger' in self.spec:
            return '2.0'
        elif 'openapi' in self.spec:
            return '3.0'
        else:
            raise ValueError("Unknown OpenAPI/Swagger version")
    
    def get_base_path(self) -> str:
        """Get base path for API"""
        if self.openapi_version == '2.0':
            return self.spec.get('basePath', '')
        else:  # OpenAPI 3.0
            servers = self.spec.get('servers', [])
            if servers and 'url' in servers[0]:
                # Extract path from server URL if present
                from urllib.parse import urlparse
                parsed = urlparse(servers[0]['url'])
                return parsed.path
            return ''
    
    def get_all_endpoints(self) -> List[Dict[str, Any]]:
        """
        Extract all endpoints from Swagger specification
        
        Returns:
            List of endpoint dictionaries with path, method, and operation details
        """
        endpoints = []
        paths = self.spec.get('paths', {})
        
        for path, path_item in paths.items():
            # Path item can contain operations or reference
            if '$ref' in path_item:
                continue
            
            # Get all HTTP methods for this path
            http_methods = ['get', 'post', 'put', 'patch', 'delete', 'head', 'options']
            
            for method in http_methods:
                if method in path_item:
                    operation = path_item[method]
                    
                    endpoint_info = {
                        'path': path,
                        'method': method.upper(),
                        'operation': operation,
                        'operation_id': operation.get('operationId', ''),
                        'summary': operation.get('summary', ''),
                        'description': operation.get('description', ''),
                        'parameters': operation.get('parameters', []),
                        'security': operation.get('security', []),
                        'responses': operation.get('responses', {})
                    }
                    
                    # Handle OpenAPI 3.0 requestBody
                    if self.openapi_version == '3.0' and 'requestBody' in operation:
                        request_body = operation['requestBody']
                        endpoint_info['request_body'] = request_body
                    
                    endpoints.append(endpoint_info)
        
        return endpoints
    
    def get_path_parameters(self, endpoint: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract path parameters from an endpoint
        
        Args:
            endpoint: Endpoint dictionary
            
        Returns:
            List of path parameter dictionaries
        """
        path = endpoint['path']
        param_names = extract_path_parameters(path)
        
        # Get parameter definitions from endpoint
        parameters = endpoint.get('parameters', [])
        
        path_params = []
        for param_name in param_names:
            # Find parameter definition
            param_def = None
            for p in parameters:
                if p.get('name') == param_name and p.get('in') == 'path':
                    param_def = p
                    break
            
            path_params.append({
                'name': param_name,
                'in': 'path',
                'required': param_def.get('required', True) if param_def else True,
                'schema': param_def.get('schema', {}) if param_def else {}
            })
        
        return path_params
    
    def get_query_parameters(self, endpoint: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract query parameters from an endpoint
        
        Args:
            endpoint: Endpoint dictionary
            
        Returns:
            List of query parameter dictionaries
        """
        parameters = endpoint.get('parameters', [])
        query_params = extract_query_parameters(parameters)
        
        result = []
        for param in query_params:
            result.append({
                'name': param.get('name'),
                'in': 'query',
                'required': param.get('required', False),
                'schema': param.get('schema', {})
            })
        
        return result
    
    def get_request_body_ids(self, endpoint: Dict[str, Any]) -> List[str]:
        """
        Extract potential ID fields from request body
        
        Args:
            endpoint: Endpoint dictionary
            
        Returns:
            List of potential ID field names from request body
        """
        # Swagger 2.0
        parameters = endpoint.get('parameters', [])
        for param in parameters:
            if param.get('in') == 'body':
                schema = param.get('schema', {})
                return extract_request_body_ids(schema)
        
        # OpenAPI 3.0
        if 'request_body' in endpoint:
            request_body = endpoint['request_body']
            content = request_body.get('content', {})
            
            # Check application/json content
            json_content = content.get('application/json', {})
            schema = json_content.get('schema', {})
            
            # Resolve $ref if present
            if '$ref' in schema:
                schema = self._resolve_reference(schema['$ref'])
            
            return extract_request_body_ids(schema)
        
        return []
    
    def _resolve_reference(self, ref: str) -> Dict[str, Any]:
        """
        Resolve $ref references in OpenAPI spec
        
        Args:
            ref: Reference string like "#/components/schemas/User"
            
        Returns:
            Resolved schema dictionary
        """
        if not ref.startswith('#'):
            return {}
        
        parts = ref.split('/')[1:]  # Remove '#'
        current = self.spec
        
        for part in parts:
            if part in current:
                current = current[part]
            else:
                return {}
        
        return current if isinstance(current, dict) else {}
    
    def requires_authentication(self, endpoint: Dict[str, Any]) -> bool:
        """
        Check if endpoint requires authentication
        
        Args:
            endpoint: Endpoint dictionary
            
        Returns:
            True if endpoint requires authentication
        """
        # Check endpoint-level security
        security = endpoint.get('security', [])
        if security:
            return True
        
        # Check global security
        global_security = self.spec.get('security', [])
        if global_security:
            return True
        
        return False

