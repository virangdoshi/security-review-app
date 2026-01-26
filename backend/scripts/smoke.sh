#!/bin/bash

# Smoke Test Script for Security Design Review Application
# Tests basic functionality and health of all components

set -e  # Exit on any error

# Load environment variables from .env file
if [ -f "../.env" ]; then
    export $(cat ../.env | grep -v '^#' | xargs)
elif [ -f ".env" ]; then
    export $(cat .env | grep -v '^#' | xargs)
fi

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
BACKEND_URL=${BACKEND_URL:-"http://localhost:8000"}
FRONTEND_URL=${FRONTEND_URL:-"http://localhost:3000"}
TIMEOUT=${TIMEOUT:-30}
LOG_FILE="smoke-test.log"

# Logging function
log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

# Print colored output
print_status() {
    echo -e "${BLUE}[INFO]${NC} $1" | tee -a "$LOG_FILE"
}

print_success() {
    echo -e "${GREEN}[PASS]${NC} $1" | tee -a "$LOG_FILE"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1" | tee -a "$LOG_FILE"
}

print_error() {
    echo -e "${RED}[FAIL]${NC} $1" | tee -a "$LOG_FILE"
}

# Function to check if service is running
check_service() {
    local service_name=$1
    local url=$2
    local expected_status=${3:-200}
    
    print_status "Checking $service_name at $url..."
    
    if curl -s -f -m "$TIMEOUT" -o /dev/null -w "%{http_code}" "$url" | grep -q "$expected_status"; then
        print_success "$service_name is responding (HTTP $expected_status)"
        return 0
    else
        print_error "$service_name is not responding correctly"
        return 1
    fi
}

# Function to test API endpoint
test_api_endpoint() {
    local endpoint=$1
    local method=${2:-"GET"}
    local data=${3:-""}
    local expected_status=${4:-200}
    
    print_status "Testing API endpoint: $method $endpoint"
    
    local response_code
    if [ "$method" = "GET" ]; then
        response_code=$(curl -s -f -m "$TIMEOUT" -o /dev/null -w "%{http_code}" "$endpoint")
    elif [ "$method" = "POST" ]; then
        response_code=$(curl -s -f -m "$TIMEOUT" -o /dev/null -w "%{http_code}" -X POST -H "Content-Type: application/json" -d "$data" "$endpoint")
    fi
    
    if [ "$response_code" = "$expected_status" ]; then
        print_success "API endpoint $method $endpoint returned $response_code"
        return 0
    else
        print_error "API endpoint $method $endpoint returned $response_code (expected $expected_status)"
        return 1
    fi
}

# Function to test database connectivity
test_database() {
    print_status "Testing database connectivity..."
    
    # Test health check endpoint which includes database check
    if curl -s -f -m "$TIMEOUT" "$BACKEND_URL/health" | grep -q '"status":"healthy"'; then
        print_success "Database connection is healthy"
        return 0
    else
        print_error "Database connection test failed"
        return 1
    fi
}

# Function to test authentication
test_authentication() {
    print_status "Testing authentication flow..."
    
    # Test login
    local login_response=$(curl -s -f -m "$TIMEOUT" -X POST -H "Content-Type: application/json" -d '{"user_id":"smoke_test_user"}' "$BACKEND_URL/api/auth/login")
    
    if echo "$login_response" | grep -q '"access_token"'; then
        print_success "Authentication login successful"
        
        # Extract token and test protected endpoint
        local token=$(echo "$login_response" | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])" 2>/dev/null || echo "")
        
        if [ -n "$token" ]; then
            if curl -s -f -m "$TIMEOUT" -H "Authorization: Bearer $token" "$BACKEND_URL/api/auth/me" | grep -q '"id"'; then
                print_success "Protected endpoint access successful"
                return 0
            else
                print_error "Protected endpoint access failed"
                return 1
            fi
        else
            print_error "Failed to extract authentication token"
            return 1
        fi
    else
        print_error "Authentication login failed"
        return 1
    fi
}

# Function to test file upload functionality
test_file_upload() {
    print_status "Testing file upload functionality..."
    
    # Create a test file
    local test_file="/tmp/smoke_test_document.txt"
    echo "This is a test document for smoke testing." > "$test_file"
    
    # Test upload endpoint
    local upload_response=$(curl -s -f -m "$TIMEOUT" -X POST -F "file=@$test_file" "$BACKEND_URL/api/documents/upload")
    
    if echo "$upload_response" | grep -q '"id"'; then
        print_success "File upload successful"
        rm -f "$test_file"
        return 0
    else
        print_error "File upload failed"
        rm -f "$test_file"
        return 1
    fi
}

# Function to test chat functionality
test_chat_functionality() {
    print_status "Testing chat functionality..."
    
    # Test chat endpoint
    local chat_response=$(curl -s -f -m "$TIMEOUT" -X POST -H "Content-Type: application/json" -d '{"message":"Hello, this is a smoke test"}' "$BACKEND_URL/api/chat")
    
    if echo "$chat_response" | grep -q '"response"'; then
        print_success "Chat functionality working"
        return 0
    else
        print_warning "Chat functionality may have issues (LLM service might be unavailable)"
        return 1
    fi
}

# Function to test frontend
test_frontend() {
    print_status "Testing frontend accessibility..."
    
    # Check if frontend is serving
    if curl -s -f -m "$TIMEOUT" "$FRONTEND_URL" | grep -q "html"; then
        print_success "Frontend is serving content"
        
        # Check for key frontend assets
        if curl -s -f -m "$TIMEOUT" "$FRONTEND_URL/_next/static/css/" | grep -q "css" || \
           curl -s -f -m "$TIMEOUT" "$FRONTEND_URL/favicon.ico" | grep -q "icon"; then
            print_success "Frontend assets are accessible"
            return 0
        else
            print_warning "Some frontend assets may be missing"
            return 1
        fi
    else
        print_error "Frontend is not accessible"
        return 1
    fi
}

# Function to test security headers
test_security_headers() {
    print_status "Testing security headers..."
    
    # Get response headers
    local headers=$(curl -s -I -m "$TIMEOUT" "$BACKEND_URL/health")
    
    local security_headers=(
        "x-content-type-options"
        "x-frame-options"
        "x-xss-protection"
        "referrer-policy"
    )
    
    local missing_headers=0
    
    for header in "${security_headers[@]}"; do
        if echo "$headers" | grep -qi "$header"; then
            print_success "Security header $header is present"
        else
            print_warning "Security header $header is missing"
            missing_headers=$((missing_headers + 1))
        fi
    done
    
    if [ $missing_headers -eq 0 ]; then
        return 0
    else
        print_warning "$missing_headers security headers are missing"
        return 1
    fi
}

# Function to test rate limiting
test_rate_limiting() {
    print_status "Testing rate limiting..."
    
    local requests_failed=0
    
    # Make multiple rapid requests
    for i in {1..35}; do
        local response_code=$(curl -s -f -m "$TIMEOUT" -o /dev/null -w "%{http_code}" "$BACKEND_URL/api/chat" -X POST -H "Content-Type: application/json" -d '{"message":"test"}')
        
        if [ "$response_code" = "429" ]; then
            requests_failed=$((requests_failed + 1))
        fi
    done
    
    if [ $requests_failed -gt 0 ]; then
        print_success "Rate limiting is working ($requests_failed requests were rate limited)"
        return 0
    else
        print_warning "Rate limiting may not be working properly"
        return 1
    fi
}

# Function to test configuration
test_configuration() {
    print_status "Testing environment configuration..."
    
    # Check critical environment variables
    local critical_vars=(
        "SECRET_KEY"
        "DATABASE_URL"
        "DEBUG"
    )
    
    local missing_vars=0
    
    for var in "${critical_vars[@]}"; do
        if [ -z "${!var}" ]; then
            print_warning "Environment variable $var is not set"
            missing_vars=$((missing_vars + 1))
        else
            print_success "Environment variable $var is set"
        fi
    done
    
    if [ $missing_vars -eq 0 ]; then
        return 0
    else
        print_warning "$missing_vars critical environment variables are missing"
        return 1
    fi
}

# Function to test logging
test_logging() {
    print_status "Testing logging functionality..."
    
    # Check if log files are being created
    local log_files=("app.log" "error.log")
    local logs_working=0
    
    for log_file in "${log_files[@]}"; do
        if [ -f "$log_file" ]; then
            print_success "Log file $log_file exists"
            
            # Check if log file has recent entries
            if [ -n "$(find "$log_file" -mmin -5 2>/dev/null)" ]; then
                print_success "Log file $log_file has recent entries"
                logs_working=$((logs_working + 1))
            else
                print_warning "Log file $log_file may not have recent entries"
            fi
        else
            print_warning "Log file $log_file does not exist"
        fi
    done
    
    if [ $logs_working -gt 0 ]; then
        return 0
    else
        print_warning "Logging may not be working properly"
        return 1
    fi
}

# Main smoke test execution
main() {
    print_status "Starting Smoke Test for Security Design Review Application"
    print_status "Backend URL: $BACKEND_URL"
    print_status "Frontend URL: $FRONTEND_URL"
    print_status "Timeout: ${TIMEOUT}s"
    echo "--------------------------------------------------------"
    
    local total_tests=0
    local passed_tests=0
    local failed_tests=0
    
    # Run tests
    local tests=(
        "check_service:Backend Service:$BACKEND_URL/health"
        "test_database:Database Connectivity"
        "test_authentication:Authentication Flow"
        "test_api_endpoint:API Health Check:$BACKEND_URL/health"
        "test_file_upload:File Upload Functionality"
        "test_chat_functionality:Chat Functionality"
        "test_frontend:Frontend Accessibility"
        "test_security_headers:Security Headers"
        "test_rate_limiting:Rate Limiting"
        "test_configuration:Environment Configuration"
        "test_logging:Logging Functionality"
    )
    
    for test in "${tests[@]}"; do
        IFS=':' read -r function_name description args <<< "$test"
        
        total_tests=$((total_tests + 1))
        echo ""
        
        if $function_name $args; then
            passed_tests=$((passed_tests + 1))
        else
            failed_tests=$((failed_tests + 1))
        fi
    done
    
    # Summary
    echo ""
    echo "--------------------------------------------------------"
    print_status "Smoke Test Summary"
    echo "Total Tests: $total_tests"
    print_success "Passed: $passed_tests"
    print_error "Failed: $failed_tests"
    echo "--------------------------------------------------------"
    
    # Exit with appropriate code
    if [ $failed_tests -eq 0 ]; then
        print_success "All smoke tests passed! ✓"
        echo ""
        echo "Application is ready for production use."
        exit 0
    else
        print_error "Some smoke tests failed! ✗"
        echo ""
        echo "Please review the failed tests before deploying to production."
        echo "Check the log file: $LOG_FILE"
        exit 1
    fi
}

# Check if required tools are available
check_dependencies() {
    local missing_tools=()
    
    if ! command -v curl &> /dev/null; then
        missing_tools+=("curl")
    fi
    
    if ! command -v python3 &> /dev/null; then
        missing_tools+=("python3")
    fi
    
    if [ ${#missing_tools[@]} -ne 0 ]; then
        print_error "Missing required tools: ${missing_tools[*]}"
        echo "Please install the missing tools and run again."
        exit 1
    fi
}

# Script entry point
if [ "${BASH_SOURCE[0]}" == "${0}" ]; then
    check_dependencies
    main "$@"
fi
