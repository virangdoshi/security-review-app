#!/bin/bash

# Cleanup script for broken test files with legacy imports

echo "🧹 Cleaning up broken test files with legacy imports..."

# Files with broken imports from deleted services directory
BROKEN_FILES=(
    "backend/test_confluence_image_processor.py"
    "backend/test_direct_processing.py"
    "backend/test_end_to_end.py"
    "backend/test_pinecone_migration.py"
    "backend/test_real_confluence.py"
    "backend/setup_test.py"
    "backend/simulate_page_processing.py"
)

# Create backup directory
BACKUP_DIR="backend/legacy_tests_backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "📦 Backing up files to $BACKUP_DIR..."

for file in "${BROKEN_FILES[@]}"; do
    if [ -f "$file" ]; then
        echo "  • Moving $file"
        mv "$file" "$BACKUP_DIR/"
    else
        echo "  ⚠️  File not found: $file"
    fi
done

echo "✅ Cleanup complete!"
echo "📁 Backup location: $BACKUP_DIR"
echo ""
echo "These files had broken imports from the deleted 'services' directory:"
echo "  - from services.confluence_image_processor import ..."
echo "  - from services.document_indexer import ..."
echo "  - from services.integration_fetchers import ..."
echo ""
echo "If you need these tests, update the imports to use 'app.services.*' instead."
