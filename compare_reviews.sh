#!/bin/bash

# Security Review Comparison Script
# Compare two security reviews to identify quality differences
# Uses MySQL (Cloud SQL or local on port 3306).

echo "🔍 Security Review Quality Comparison"
echo "====================================="
echo ""

# Database connection parameters (MySQL)
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="security_review"
DB_USER="${DB_USER:-user}"
DB_PASSWORD="${DB_PASSWORD:-}"

# Review IDs to compare
NEW_REVIEW="e10344d6-f59b-4930-a51b-ea2729b47abc"
OLD_REVIEW="a4514515-e8b6-476d-9e06-a4253845a1de"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}📊 Comparing Reviews:${NC}"
echo "New Review: $NEW_REVIEW"
echo "Old Review: $OLD_REVIEW"
echo ""

_run_mysql() {
    if [ -n "$DB_PASSWORD" ]; then
        MYSQL_PWD="$DB_PASSWORD" mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" "$DB_NAME" -e "$1" 2>/dev/null
    else
        mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" "$DB_NAME" -e "$1" 2>/dev/null
    fi
}

# Function to get review details
get_review_details() {
    local review_id=$1
    echo -e "${YELLOW}🔍 Review Details for: $review_id${NC}"
    echo "----------------------------------------"
    
    _run_mysql "
        SELECT 
            id,
            document_id,
            timestamp,
            confidence_score,
            status,
            LENGTH(CAST(findings AS CHAR)) as findings_length,
            LENGTH(CAST(summary AS CHAR)) as summary_length,
            LENGTH(CAST(threats AS CHAR)) as threats_length,
            LENGTH(CAST(components AS CHAR)) as components_length
        FROM analyses 
        WHERE id = '$review_id';
    "
    
    echo ""
}

# Function to get findings count and sample
get_findings_details() {
    local review_id=$1
    echo -e "${YELLOW}📋 Findings Details for: $review_id${NC}"
    echo "----------------------------------------"
    
    _run_mysql "
        SELECT 
            JSON_LENGTH(findings) as findings_count
        FROM analyses 
        WHERE id = '$review_id' AND findings IS NOT NULL;
    "
    
    echo "Sample findings:"
    _run_mysql "
        SELECT 
            JSON_UNQUOTE(JSON_EXTRACT(findings, '\$[0].title')) as finding_1_title,
            JSON_UNQUOTE(JSON_EXTRACT(findings, '\$[0].severity')) as finding_1_severity,
            JSON_UNQUOTE(JSON_EXTRACT(findings, '\$[1].title')) as finding_2_title,
            JSON_UNQUOTE(JSON_EXTRACT(findings, '\$[1].severity')) as finding_2_severity
        FROM analyses 
        WHERE id = '$review_id' AND findings IS NOT NULL;
    "
    
    echo ""
}

# Function to get summary content
get_summary_content() {
    local review_id=$1
    echo -e "${YELLOW}📝 Summary Content for: $review_id${NC}"
    echo "----------------------------------------"
    
    _run_mysql "
        SELECT 
            LEFT(CAST(summary AS CHAR), 500) as summary_preview
        FROM analyses 
        WHERE id = '$review_id';
    "
    
    echo ""
}

# Function to get raw LLM output
get_raw_output() {
    local review_id=$1
    echo -e "${YELLOW}🤖 Raw LLM Output for: $review_id${NC}"
    echo "----------------------------------------"
    
    _run_mysql "
        SELECT 
            LEFT(raw_llm_output, 1000) as raw_output_preview
        FROM analyses 
        WHERE id = '$review_id' AND raw_llm_output IS NOT NULL;
    "
    
    echo ""
}

# Function to compare metrics
compare_metrics() {
    echo -e "${BLUE}📈 Quality Metrics Comparison:${NC}"
    echo "=================================="
    echo ""
    
    _run_mysql "
        SELECT 
            id,
            timestamp,
            confidence_score,
            LENGTH(CAST(findings AS CHAR)) as findings_length,
            LENGTH(CAST(summary AS CHAR)) as summary_length,
            JSON_LENGTH(findings) as findings_count,
            JSON_LENGTH(threats) as threats_count,
            JSON_LENGTH(components) as components_count
        FROM analyses 
        WHERE id IN ('$NEW_REVIEW', '$OLD_REVIEW')
        ORDER BY timestamp;
    "
    
    echo ""
}

# Main execution
main() {
    echo "Getting review details..."
    echo ""
    
    get_review_details "$NEW_REVIEW"
    get_review_details "$OLD_REVIEW"
    
    get_findings_details "$NEW_REVIEW"
    get_findings_details "$OLD_REVIEW"
    
    get_summary_content "$NEW_REVIEW"
    get_summary_content "$OLD_REVIEW"
    
    get_raw_output "$NEW_REVIEW"
    get_raw_output "$OLD_REVIEW"
    
    compare_metrics
    
    echo -e "${GREEN}✅ Review comparison completed!${NC}"
}

main
