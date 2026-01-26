#!/bin/bash

# Test script for URL document fetch and analysis
API_URL="http://localhost:8000"

echo "🧪 Testing URL Document Fetch and Analysis Flow"
echo "================================================"
echo ""

# Test URL
TEST_URL="https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/36175877/TTD+-+Cloud+migration+2"

echo "1️⃣ Fetching document from URL..."
FETCH_RESPONSE=$(curl -s -X POST "${API_URL}/api/fetch-document-by-url" \
  -H "Content-Type: application/json" \
  -d "{\"url\": \"${TEST_URL}\"}")

echo "Response: ${FETCH_RESPONSE}" | jq '.' 2>/dev/null || echo "${FETCH_RESPONSE}"
echo ""

# Extract document ID
DOCUMENT_ID=$(echo "${FETCH_RESPONSE}" | jq -r '.document.id' 2>/dev/null)

if [ -z "${DOCUMENT_ID}" ] || [ "${DOCUMENT_ID}" = "null" ]; then
    echo "❌ Failed to fetch document"
    exit 1
fi

echo "✅ Document fetched successfully: ${DOCUMENT_ID}"
echo ""

# Wait a moment for SQL commit
echo "⏳ Waiting 2 seconds for database commit..."
sleep 2
echo ""

echo "2️⃣ Attempting to analyze document..."
ANALYSIS_RESPONSE=$(curl -s -X POST "${API_URL}/api/analysis/analyze" \
  -H "Content-Type: application/json" \
  -d "{\"document_id\": \"${DOCUMENT_ID}\", \"analysis_type\": \"security\"}")

echo "Response: ${ANALYSIS_RESPONSE}" | jq '.' 2>/dev/null || echo "${ANALYSIS_RESPONSE}"
echo ""

# Check if analysis succeeded
ANALYSIS_ID=$(echo "${ANALYSIS_RESPONSE}" | jq -r '.analysis_id' 2>/dev/null)

if [ -z "${ANALYSIS_ID}" ] || [ "${ANALYSIS_ID}" = "null" ]; then
    echo "❌ Analysis failed"
    echo ""
    echo "📋 Checking backend logs for errors..."
    tail -50 backend/backend.log | grep -E "(ERROR|WARNING|Document.*not found)" | tail -20
    exit 1
fi

echo "✅ Analysis started successfully: ${ANALYSIS_ID}"
echo ""
echo "🎉 Test PASSED - URL document fetch and analysis working!"
