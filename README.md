# API Security Test Case Generator

An AI-powered tool for automatically generating and executing security test cases for REST APIs, with a focus on **IDOR (Insecure Direct Object Reference)** and **BOLA (Broken Object Level Authorization)** vulnerabilities.

## Features

- **Multi-source input**: Generate tests from Swagger/OpenAPI specs, raw HTTP requests (Burp/Postman/mitmproxy), or load existing test cases
- **AI-powered detection**: Uses LLM (DeepSeek/Gemini) to identify potentially vulnerable endpoints
- **Automatic test generation**: Creates complete test cases with setup steps, assertions, and metadata
- **Test execution**: Runs generated tests against live APIs and reports vulnerabilities
- **Extensible architecture**: Designed to support multiple CWE types beyond IDOR

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd AutomationSecurity

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables (for AI clients)
cp .env.example .env
# Edit .env and add your API keys:
# DEEPSEEK_API_KEY=your_deepseek_api_key
# GEMINI_API_KEY=your_gemini_api_key
```

## Quick Start

### 1. Using Swagger/OpenAPI Specification

```bash
# Generate and execute tests from Swagger file
python -m src --swagger api_spec.json --base-url http://localhost:5000 \
  --user1-token "token_user1" --user2-token "token_user2"

# Generate only (no execution)
python -m src --swagger api_spec.json --generate-only --output test_cases.json
```

### 2. Using Raw HTTP Requests

```bash
# From file (supports multiple requests separated by ===)
python -m src --http-request-file requests.txt --base-url http://localhost:5000 \
  --user1-token "token_user1" --user2-token "token_user2"

# From raw text
python -m src --http-request "GET /api/users/123 HTTP/1.1\nHost: example.com" \
  --base-url http://example.com
```

### 3. Load and Run Existing Test Cases

```bash
python -m src --load-test-cases test_cases.json --base-url http://localhost:5000 \
  --user1-token "token_user1" --user2-token "token_user2"
```

### 4. Using Configuration File

```bash
python -m src --config config.demo.json
```

## Demo Server

A demo Flask server is included to test the tool:

```bash
# Start the demo server
cd demo
./run_demo_server.sh

# In another terminal, run the demo workflow
./test_demo_workflow.sh
```

The demo server includes:
- **Vulnerable endpoint**: `GET /api/v1/orders/{orderId}` - No ownership check
- **Secure endpoint**: `GET /api/v1/orders/{orderId}/secure` - Validates ownership

## CLI Options

| Option | Description |
|--------|-------------|
| `--swagger`, `-s` | Path to Swagger/OpenAPI file (JSON or YAML) |
| `--swagger-url`, `-u` | URL to Swagger/OpenAPI specification |
| `--http-request` | Raw HTTP request text |
| `--http-request-file` | Path to file containing HTTP requests |
| `--load-test-cases`, `-l` | Load and execute existing test cases |
| `--base-url`, `-b` | Base URL of the API to test |
| `--user1-token` | Authentication token for user 1 (resource owner) |
| `--user2-token` | Authentication token for user 2 (attacker) |
| `--generate-only` | Only generate test cases, skip execution |
| `--output`, `-o` | Output file for generated test cases |
| `--report`, `-r` | Output file for test report |
| `--config`, `-c` | Path to configuration file |
| `--vuln-type` | Vulnerability type (default: `idor`) |
| `--quiet`, `-q` | Quiet mode |

## Test Case Format

Generated test cases follow this JSON structure:

```json
{
  "version": "1.0",
  "test_cases": [
    {
      "id": "idor-path-param-get-order",
      "name": "IDOR on GET /api/orders/{orderId}",
      "description": "Tests unauthorized access to order resource",
      "enabled": true,
      "setup": [
        {
          "type": "http_request",
          "name": "Get user1's order ID",
          "request": {
            "method": "GET",
            "url": "{{baseUrl}}/api/orders",
            "headers": {"Authorization": "Bearer {{user1_token}}"}
          },
          "extract": {"json_path": "$[0].id", "variable": "resourceId"}
        }
      ],
      "request": {
        "method": "GET",
        "url": "{{baseUrl}}/api/orders/{{resourceId}}",
        "headers": {"Authorization": "Bearer {{user2_token}}"}
      },
      "assertions": [
        {"type": "status_code", "operator": "not_equals", "expected": 200},
        {"type": "status_code", "operator": "in", "expected": [403, 404]}
      ],
      "metadata": {
        "vulnerability_type": "IDOR",
        "vulnerability_subtype": "PATH_PARAMETER"
      }
    }
  ]
}
```

### Placeholders

| Placeholder | Description |
|-------------|-------------|
| `{{baseUrl}}` | Base URL of the API |
| `{{user1_token}}` | Token for user 1 (resource owner) |
| `{{user2_token}}` | Token for user 2 (attacker) |
| `{{resourceId}}` | Extracted resource ID from setup step |

## Project Structure

```
AutomationSecurity/
├── src/
│   ├── cli/                 # CLI handler and commands
│   ├── clients/             # AI clients (DeepSeek, Gemini) and prompts
│   ├── execution/           # Test runner
│   ├── generation/          # AI test case generator
│   ├── parser/              # Swagger parser
│   ├── services/            # IDOR service and vulnerability analyzers
│   └── utils/               # Utility functions
├── demo/                    # Demo Flask server
├── examples/                # Example inputs
├── res/                     # Output results
├── config.demo.json         # Demo configuration
├── requirements.txt         # Python dependencies
└── README.md
```

## Running Tests

```bash
# Run all unit tests
python -m unittest discover -s src -p "test_*.py" -v

# Run specific test module
python -m unittest src.services.test_idor_service -v

# Run with coverage
./run_coverage.sh
```

## How It Works

1. **Parse Input**: Load API specification from Swagger or HTTP requests
2. **Detect PVEs**: AI analyzes endpoints to identify Potentially Vulnerable Endpoints
3. **Generate Test Cases**: AI creates test cases with setup steps and assertions
4. **Execute Tests**: Runner executes tests with two different user tokens
5. **Report Results**: Identifies vulnerable endpoints based on response codes

### IDOR Detection Flow

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Input     │────▶│  AI Detect   │────▶│  Generate Test  │
│ (Swagger/   │     │    PVEs      │     │     Cases       │
│  HTTP)      │     └──────────────┘     └─────────────────┘
└─────────────┘                                   │
                                                  ▼
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   Report    │◀────│   Execute    │◀────│   Test Cases    │
│  Results    │     │    Tests     │     │     JSON        │
└─────────────┘     └──────────────┘     └─────────────────┘
```

## Configuration File Example

```json
{
  "input": {
    "swagger": "demo/demo_swagger.json"
  },
  "base_url": "http://localhost:5000",
  "authentication": {
    "user1": {"token": "token_user1_abc123"},
    "user2": {"token": "token_user2_xyz789"}
  },
  "output": {
    "generate_only": false,
    "output_file": "res/test_cases.json"
  }
}
```

## License

MIT License

