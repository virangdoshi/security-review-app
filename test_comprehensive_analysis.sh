#!/bin/bash

# Test script for comprehensive security analysis
# Sets environment variables and runs the test

echo "=========================================="
echo "Comprehensive Security Analysis Test - GEMINI"
echo "=========================================="
echo ""

# Set environment variables for Gemini testing
export USE_ONE_SHOT_OPTIMIZATION=false
export ANALYSIS_APPROACH=optimized
export DEFAULT_LLM_MODEL=gemini-3.1-pro-preview
export DEFAULT_LLM_PROVIDER=gemini
export TRACE_SECURITY_REVIEW=true
export GEMINI_API_KEY=${GEMINI_API_KEY:-"test-key"}
export USE_GEMINI_DEFAULT=true

echo "Environment Configuration:"
echo "  USE_ONE_SHOT_OPTIMIZATION: $USE_ONE_SHOT_OPTIMIZATION"
echo "  ANALYSIS_APPROACH: $ANALYSIS_APPROACH"
echo "  DEFAULT_LLM_MODEL: $DEFAULT_LLM_MODEL"
echo "  DEFAULT_LLM_PROVIDER: $DEFAULT_LLM_PROVIDER"
echo "  TRACE_SECURITY_REVIEW: $TRACE_SECURITY_REVIEW"
echo "  USE_GEMINI_DEFAULT: $USE_GEMINI_DEFAULT"
echo "  GEMINI_API_KEY: ${GEMINI_API_KEY:+***}"
echo ""

# Check if backend is running
echo "Checking backend status..."
if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Backend is running"
else
    echo "❌ Backend is not running. Please start the backend first."
    echo "   Run: cd backend && python -m uvicorn app.main:app --reload"
    exit 1
fi

echo ""
echo "Running comprehensive security analysis test..."
echo "=========================================="
echo ""

# Run the test
python3 test_review_flow.py

exit_code=$?

echo ""
echo "=========================================="
if [ $exit_code -eq 0 ]; then
    echo "✅ Test completed successfully"
else
    echo "❌ Test failed with exit code $exit_code"
fi
echo "=========================================="

exit $exit_code
