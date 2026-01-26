#!/bin/bash

# Database Contents Checker Script
# This script checks the contents of all tables in the security review database

echo "🔍 Security Design Review Assistant - Database Contents Checker"
echo "============================================================"
echo ""

# Database connection parameters
DB_HOST="localhost"
DB_PORT="5432"
DB_NAME="security_review"
DB_USER="postgres"
DB_PASSWORD="password"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Function to check if PostgreSQL is running
check_postgres() {
    echo "🔍 Checking PostgreSQL service status..."
    if pg_isready -h $DB_HOST -p $DB_PORT -U $DB_USER > /dev/null 2>&1; then
        echo -e "${GREEN}✅ PostgreSQL is running on $DB_HOST:$DB_PORT${NC}"
        return 0
    else
        echo -e "${RED}❌ PostgreSQL is not running or not accessible${NC}"
        echo -e "${YELLOW}💡 Please start PostgreSQL service${NC}"
        return 1
    fi
}

# Function to check if database exists
check_database() {
    echo "🔍 Checking database '$DB_NAME'..."
    if psql -h $DB_HOST -p $DB_PORT -U $DB_USER -lqt | cut -d \| -f 1 | grep -qw $DB_NAME; then
        echo -e "${GREEN}✅ Database '$DB_NAME' exists${NC}"
        return 0
    else
        echo -e "${RED}❌ Database '$DB_NAME' does not exist${NC}"
        echo -e "${YELLOW}💡 Creating database...${NC}"
        createdb -h $DB_HOST -p $DB_PORT -U $DB_USER $DB_NAME
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✅ Database '$DB_NAME' created successfully${NC}"
            return 0
        else
            echo -e "${RED}❌ Failed to create database${NC}"
            return 1
        fi
    fi
}

# Function to check if tables exist
check_tables() {
    echo "🔍 Checking database tables..."
    
    # List of expected tables
    TABLES=("documents" "analyses" "knowledge_sources" "chat_sessions" "chat_messages" "feedback" "users" "integration_credentials" "integration_states" "document_indices" "user_settings" "user_api_keys" "custom_knowledge_sources" "threat_model_configs")
    
    echo ""
    echo -e "${BLUE}📊 Table Status:${NC}"
    echo "-------------------"
    
    for table in "${TABLES[@]}"; do
        count=$(psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -t -c "SELECT COUNT(*) FROM information_schema.tables WHERE table_name = '$table';" 2>/dev/null | tr -d ' ')
        if [ "$count" -gt 0 ]; then
            echo -e "${GREEN}✅ $table${NC}"
        else
            echo -e "${RED}❌ $table${NC}"
        fi
    done
}

# Function to get row counts for all tables
get_row_counts() {
    echo ""
    echo -e "${BLUE}📈 Row Counts:${NC}"
    echo "----------------"
    
    TABLES=("documents" "analyses" "knowledge_sources" "chat_sessions" "chat_messages" "feedback" "users" "integration_credentials" "integration_states" "document_indices" "user_settings" "user_api_keys" "custom_knowledge_sources" "threat_model_configs")
    
    for table in "${TABLES[@]}"; do
        count=$(psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -t -c "SELECT COUNT(*) FROM $table;" 2>/dev/null | tr -d ' ')
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}$table:${NC} $count rows"
        else
            echo -e "${RED}$table:${NC} Error accessing table"
        fi
    done
}

# Function to show sample data from each table
show_sample_data() {
    echo ""
    echo -e "${BLUE}📋 Sample Data (up to 3 rows per table):${NC}"
    echo "=============================================="
    
    # Documents table
    echo ""
    echo -e "${YELLOW}📄 Documents:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, filename, document_type, status, uploaded_at FROM documents LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Analyses table
    echo ""
    echo -e "${YELLOW}🔬 Analyses:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, document_id, confidence_score, timestamp FROM analyses LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Knowledge Sources table
    echo ""
    echo -e "${YELLOW}📚 Knowledge Sources:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, name, type, source_type, status FROM knowledge_sources LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Chat Sessions table
    echo ""
    echo -e "${YELLOW}💬 Chat Sessions:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, user_id, created_at, last_activity FROM chat_sessions LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Chat Messages table
    echo ""
    echo -e "${YELLOW}💭 Chat Messages:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, session_id, role, timestamp FROM chat_messages LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Feedback table
    echo ""
    echo -e "${YELLOW}📝 Feedback:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, finding_id, session_id, feedback_type, timestamp FROM feedback LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Users table
    echo ""
    echo -e "${YELLOW}👥 Users:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, email, name, role, created_at FROM users LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Integration Credentials table
    echo ""
    echo -e "${YELLOW}🔑 Integration Credentials:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, integration_name, integration_type, is_active, created_at FROM integration_credentials LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Integration States table
    echo ""
    echo -e "${YELLOW}📊 Integration States:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT integration_name, integration_type, is_active, last_sync, sync_status FROM integration_states LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Document Indices table
    echo ""
    echo -e "${YELLOW}📚 Document Indices:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, integration_name, title, indexed_at, is_active FROM document_indices LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # User Settings table
    echo ""
    echo -e "${YELLOW}⚙️ User Settings:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, user_id, setting_key, setting_value, created_at FROM user_settings LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # User API Keys table
    echo ""
    echo -e "${YELLOW}🔐 User API Keys:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, user_id, provider, key_name, is_active, created_at FROM user_api_keys LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Custom Knowledge Sources table
    echo ""
    echo -e "${YELLOW}📖 Custom Knowledge Sources:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, user_id, name, source_type, security_category, is_active, created_at FROM custom_knowledge_sources LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
    
    # Threat Model Configs table
    echo ""
    echo -e "${YELLOW}🛡️ Threat Model Configs:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT id, user_id, threat_model, is_enabled, created_at FROM threat_model_configs LIMIT 3;" 2>/dev/null || echo "No data or table doesn't exist"
}

# Function to show recent activity
show_recent_activity() {
    echo ""
    echo -e "${BLUE}🕐 Recent Activity (last 24 hours):${NC}"
    echo "===================================="
    
    # Recent documents
    echo ""
    echo -e "${YELLOW}📄 Recent Documents:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT filename, document_type, uploaded_at FROM documents WHERE uploaded_at > NOW() - INTERVAL '24 hours' ORDER BY uploaded_at DESC;" 2>/dev/null || echo "No recent documents"
    
    # Recent analyses
    echo ""
    echo -e "${YELLOW}🔬 Recent Analyses:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT document_id, confidence_score, timestamp FROM analyses WHERE timestamp > NOW() - INTERVAL '24 hours' ORDER BY timestamp DESC;" 2>/dev/null || echo "No recent analyses"
    
    # Recent chat activity
    echo ""
    echo -e "${YELLOW}💬 Recent Chat Activity:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT cs.id, cm.role, cm.timestamp FROM chat_sessions cs JOIN chat_messages cm ON cs.id = cm.session_id WHERE cm.timestamp > NOW() - INTERVAL '24 hours' ORDER BY cm.timestamp DESC LIMIT 10;" 2>/dev/null || echo "No recent chat activity"
}

# Function to show database statistics
show_database_stats() {
    echo ""
    echo -e "${BLUE}📊 Database Statistics:${NC}"
    echo "======================"
    
    # Database size
    echo ""
    echo -e "${YELLOW}📏 Database Size:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT pg_size_pretty(pg_database_size('$DB_NAME')) AS database_size;" 2>/dev/null || echo "Error getting database size"
    
    # Table sizes
    echo ""
    echo -e "${YELLOW}📏 Table Sizes:${NC}"
    psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "SELECT schemaname,tablename,pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size FROM pg_tables WHERE schemaname = 'public' ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC;" 2>/dev/null || echo "Error getting table sizes"
}

# Function to export data to CSV
export_data() {
    echo ""
    echo -e "${BLUE}📤 Exporting Data to CSV:${NC}"
    echo "=========================="
    
    # Create export directory
    EXPORT_DIR="./database_export_$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$EXPORT_DIR"
    
    TABLES=("documents" "analyses" "knowledge_sources" "chat_sessions" "chat_messages" "feedback" "users" "integration_credentials" "integration_states" "document_indices" "user_settings" "user_api_keys" "custom_knowledge_sources" "threat_model_configs")
    
    for table in "${TABLES[@]}"; do
        echo "Exporting $table..."
        psql -h $DB_HOST -p $DB_PORT -U $DB_USER -d $DB_NAME -c "COPY $table TO STDOUT WITH CSV HEADER" > "$EXPORT_DIR/$table.csv" 2>/dev/null
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✅ $table exported${NC}"
        else
            echo -e "${RED}❌ Failed to export $table${NC}"
        fi
    done
    
    echo ""
    echo -e "${GREEN}📁 Data exported to: $EXPORT_DIR${NC}"
}

# Function to show help
show_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -h, --help          Show this help message"
    echo "  -s, --summary       Show only summary (row counts)"
    echo "  -r, --recent        Show only recent activity"
    echo "  -t, --stats         Show only database statistics"
    echo "  -e, --export        Export data to CSV files"
    echo "  --sample            Show only sample data"
    echo ""
    echo "Examples:"
    echo "  $0                  # Show complete database overview"
    echo "  $0 -s               # Show summary only"
    echo "  $0 -r               # Show recent activity only"
    echo "  $0 -e               # Export data to CSV"
}

# Main execution
main() {
    # Check command line arguments
    case "${1:-}" in
        -h|--help)
            show_help
            exit 0
            ;;
        -s|--summary)
            if check_postgres && check_database; then
                get_row_counts
            fi
            exit 0
            ;;
        -r|--recent)
            if check_postgres && check_database; then
                show_recent_activity
            fi
            exit 0
            ;;
        -t|--stats)
            if check_postgres && check_database; then
                show_database_stats
            fi
            exit 0
            ;;
        -e|--export)
            if check_postgres && check_database; then
                export_data
            fi
            exit 0
            ;;
        --sample)
            if check_postgres && check_database; then
                show_sample_data
            fi
            exit 0
            ;;
        "")
            # Default behavior - show everything
            ;;
        *)
            echo -e "${RED}❌ Unknown option: $1${NC}"
            show_help
            exit 1
            ;;
    esac
    
    # Full database check
    if check_postgres && check_database; then
        check_tables
        get_row_counts
        show_sample_data
        show_recent_activity
        show_database_stats
        
        echo ""
        echo -e "${GREEN}✅ Database check completed successfully!${NC}"
        echo ""
        echo -e "${BLUE}💡 Additional commands:${NC}"
        echo "  $0 -s         # Show summary only"
        echo "  $0 -r         # Show recent activity only"
        echo "  $0 -t         # Show statistics only"
        echo "  $0 -e         # Export data to CSV"
        echo "  $0 --sample   # Show sample data only"
        echo "  $0 -h         # Show help"
    else
        echo -e "${RED}❌ Database check failed${NC}"
        exit 1
    fi
}

# Set PGPASSWORD environment variable to avoid password prompts
export PGPASSWORD=$DB_PASSWORD

# Run main function with all arguments
main "$@"
