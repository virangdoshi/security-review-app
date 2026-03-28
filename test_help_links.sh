#!/bin/bash

# Help Page Link Checker
# Tests all links and pages referenced in the help page

echo "🔍 Testing Help Page Links and Pages"
echo "=================================="

FRONTEND_URL="http://localhost:3001"
BACKEND_URL="http://localhost:8000"
DOCS_BASE="/home/virang/Documents/Github/new-proj/docs"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to test URL
test_url() {
    local url=$1
    local description=$2
    
    echo -n "Testing $description: $url ... "
    
    if curl -s -o /dev/null -w "%{http_code}" "$url" | grep -q "200\|404"; then
        if curl -s "$url" | grep -q "404\|Cannot GET\|Not Found"; then
            echo -e "${RED}❌ 404 Not Found${NC}"
            return 1
        else
            echo -e "${GREEN}✅ OK${NC}"
            return 0
        fi
    else
        echo -e "${RED}❌ Failed${NC}"
        return 1
    fi
}

# Function to test file exists
test_file() {
    local file=$1
    local description=$2
    
    echo -n "Testing $description: $file ... "
    
    if [ -f "$file" ]; then
        echo -e "${GREEN}✅ Exists${NC}"
        return 0
    else
        echo -e "${RED}❌ Missing${NC}"
        return 1
    fi
}

# Function to test email link (format check)
test_email() {
    local email=$1
    local description=$2
    
    echo -n "Testing $description: $email ... "
    
    if [[ "$email" =~ ^mailto:.*@.*\..*$ ]]; then
        echo -e "${GREEN}✅ Valid format${NC}"
        return 0
    else
        echo -e "${RED}❌ Invalid format${NC}"
        return 1
    fi
}

echo ""
echo "📄 Testing Frontend Pages"
echo "========================"

# Test internal frontend pages
test_url "$FRONTEND_URL/" "Home Page"
test_url "$FRONTEND_URL/help" "Help Page"
test_url "$FRONTEND_URL/app" "Analysis Page"
test_url "$FRONTEND_URL/managed-chat" "AI assistant (managed chat)"
test_url "$FRONTEND_URL/chat" "Legacy /chat redirect (StackAI only)"
test_url "$FRONTEND_URL/search" "Search Page"
test_url "$FRONTEND_URL/integrations" "Integrations Page"
test_url "$FRONTEND_URL/settings" "Settings Page"
test_url "$FRONTEND_URL/upload" "Upload Page"
test_url "$FRONTEND_URL/documents" "Documents Page"
test_url "$FRONTEND_URL/metrics" "Metrics Page"
test_url "$FRONTEND_URL/reviews" "Reviews Page"

echo ""
echo "📚 Testing Documentation Files"
echo "=============================="

# Test documentation files
test_file "$DOCS_BASE/QUICK_START.md" "Quick Start Guide"
test_file "$DOCS_BASE/USER_GUIDE.md" "User Guide"
test_file "$DOCS_BASE/API_REFERENCE.md" "API Reference"
test_file "$DOCS_BASE/SECURITY_ANALYSIS_GUIDE.md" "Security Analysis Guide"
test_file "$DOCS_BASE/KNOWLEDGE_BASE_SETUP.md" "Knowledge Base Setup"
test_file "$DOCS_BASE/FAQ.md" "FAQ"
test_file "$DOCS_BASE/TROUBLESHOOTING.md" "Troubleshooting Guide"

echo ""
echo "📧 Testing Email Links"
echo "======================"

# Test email links
test_email "mailto:support@securityreview.com" "Support Email"
test_email "mailto:dev@securityreview.com" "Dev Email"

echo ""
echo "🔧 Testing Backend (if running)"
echo "==============================="

# Test backend if it's running
if curl -s "$BACKEND_URL/health" > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Backend is running${NC}"
    test_url "$BACKEND_URL/health" "Backend Health"
    test_url "$BACKEND_URL/docs" "API Documentation"
else
    echo -e "${YELLOW}⚠️ Backend is not running${NC}"
fi

echo ""
echo "📋 Summary"
echo "==========="

# Count total tests (you would need to track this properly in a real script)
echo "Link checking completed!"
echo ""
echo "🔍 Manual Testing Recommendations:"
echo "1. Visit $FRONTEND_URL/help and test each interactive element"
echo "2. Test search functionality with various queries"
echo "3. Test expandable categories"
echo "4. Test quick action buttons"
echo "5. Test external links open in new tabs"
echo "6. Test email links open email client"
echo ""
echo "📱 Responsive Testing:"
echo "1. Test help page on mobile viewport"
echo "2. Test dark/light mode toggle"
echo "3. Test navigation from help page to other pages"
echo ""
echo "✨ Help page link testing complete!"
