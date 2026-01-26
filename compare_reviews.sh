#!/bin/bash

# Security Review Comparison Script
# Compare two security reviews to identify quality differences

echo "🔍 Security Review Quality Comparison"
echo "====================================="
echo ""

# Database connection parameters
DB_HOST="localhost"
DB_PORT="5432"
DB_NAME="security_review"
DB_USER="postgres"
DB_PASSWORD="password"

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

# Set PGPASSWORD environment variable
export PGPASSWORD=$DB_PASSWORD

# Function to get review details
get_review_details() {
    local review_id=$1
    echo -e "${YELLOW}🔍 Review Details for: $review_id${NC}"
    echo "----------------------------------------"
    
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            id,
            document_id,
            timestamp,
            confidence_score,
            status,
            LENGTH(CAST(findings AS TEXT)) as findings_length,
            LENGTH(CAST(summary AS TEXT)) as summary_length,
            LENGTH(CAST(threats AS TEXT)) as threats_length,
            LENGTH(CAST(components AS TEXT)) as components_length
        FROM analyses 
        WHERE id = '$review_id';
    " 2>/dev/null
    
    echo ""
}

# Function to get findings count and sample
get_findings_details() {
    local review_id=$1
    echo -e "${YELLOW}📋 Findings Details for: $review_id${NC}"
    echo "----------------------------------------"
    
    # Get findings count
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            json_array_length(CAST(findings AS JSON)) as findings_count
        FROM analyses 
        WHERE id = '$review_id';
    " 2>/dev/null
    
    # Get sample of findings (first 2)
    echo ""
    echo "Sample findings:"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            json_extract_path_text(CAST(findings AS JSON), '0', 'title') as finding_1_title,
            json_extract_path_text(CAST(findings AS JSON), '0', 'severity') as finding_1_severity,
            json_extract_path_text(CAST(findings AS JSON), '1', 'title') as finding_2_title,
            json_extract_path_text(CAST(findings AS JSON), '1', 'severity') as finding_2_severity
        FROM analyses 
        WHERE id = '$review_id';
    " 2>/dev/null
    
    echo ""
}

# Function to get summary content
get_summary_content() {
    local review_id=$1
    echo -e "${YELLOW}📝 Summary Content for: $review_id${NC}"
    echo "----------------------------------------"
    
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            LEFT(CAST(summary AS TEXT), 500) as summary_preview
        FROM analyses 
        WHERE id = '$review_id';
    " 2>/dev/null
    
    echo ""
}

# Function to get raw LLM output
get_raw_output() {
    local review_id=$1
    echo -e "${YELLOW}🤖 Raw LLM Output for: $review_id${NC}"
    echo "----------------------------------------"
    
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            LEFT(raw_llm_output, 1000) as raw_output_preview
        FROM analyses 
        WHERE id = '$review_id' AND raw_llm_output IS NOT NULL;
    " 2>/dev/null
    
    echo ""
}

# Function to compare metrics
compare_metrics() {
    echo -e "${BLUE}📈 Quality Metrics Comparison:${NC}"
    echo "=================================="
    echo ""
    
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "
        SELECT 
            id,
            timestamp,
            confidence_score,
            LENGTH(CAST(findings AS TEXT)) as findings_length,
            LENGTH(CAST(summary AS TEXT)) as summary_length,
            json_array_length(CAST(findings AS JSON)) as findings_count,
            json_array_length(CAST(threats AS JSON)) as threats_count,
            json_array_length(CAST(components AS JSON)) as components_count
        FROM analyses 
        WHERE id IN ('$NEW_REVIEW', '$OLD_REVIEW')
        ORDER BY timestamp;
    " 2>/dev/null
    
    echo ""
}

# Main execution
main() {
    echo "Getting review details..."
    echo ""
    
    # Get details for both reviews
    get_review_details "$NEW_REVIEW"
    get_review_details "$OLD_REVIEW"
    
    # Get findings details
    get_findings_details "$NEW_REVIEW"
    get_findings_details "$OLD_REVIEW"
    
    # Get summary content
    get_summary_content "$NEW_REVIEW"
    get_summary_content "$OLD_REVIEW"
    
    # Get raw LLM output
    get_raw_output "$NEW_REVIEW"
    get_raw_output "$OLD_REVIEW"
    
    # Compare metrics side by side
    compare_metrics
    
    echo -e "${GREEN}✅ Review comparison completed!${NC}"
}

# Run main function
main
