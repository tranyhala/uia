#!/bin/bash
# Test workflow cho Demo Server: Generate và Run test cases

set -e

echo "=========================================="
echo "TEST WORKFLOW: Demo Server"
echo "=========================================="
echo ""

# Step 1: Generate test cases
echo "STEP 1: Generate test cases từ HTTP request"
echo "-------------------------------------------"
python -m src \
  --http-request-file examples/test_demo_server_request.txt \
  --generate-only \
  --output res/test_output_demo.json

echo ""
echo "STEP 2: Run test cases với Demo Server"
echo "---------------------------------------"
echo "Note: Đảm bảo Demo Server đang chạy: cd demo && python demo_server.py"
echo ""
python -m src \
  --load-test-cases res/test_output_demo.json \
  --base-url http://localhost:5000 \
  --user1-token "token_user1_abc123" \
  --user2-token "token_user2_xyz789" \
  --report res/test_report_demo.json

echo ""
echo "=========================================="
echo "WORKFLOW TEST COMPLETED"
echo "=========================================="
