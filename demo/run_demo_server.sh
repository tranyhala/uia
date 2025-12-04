#!/bin/bash

echo "========================================"
echo "IDOR Demo Server Launcher"
echo "========================================"
echo ""

# Check if Flask is installed
if ! python3 -c "import flask" 2>/dev/null; then
    echo "Flask is not installed. Installing dependencies..."
    pip3 install flask>=3.0.0
    echo ""
fi

echo "Starting demo server..."
echo ""
cd "$(dirname "$0")"
python3 demo_server.py

