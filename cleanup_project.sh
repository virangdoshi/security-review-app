#!/bin/bash

# Cleanup redundant test files and organize project structure

echo "🧹 Cleaning up redundant test files..."

# Remove redundant test files (keep only essential ones)
REDUNDANT_TESTS=(
    "test_pinecone_timing.py"
    "test_review_quality_pipeline.py"
    "test_optimized_auto_analysis.py"
    "test_utc_local_conversion.py"
    "test_api_endpoint.py"
    "test_comprehensive_vectorization.py"
    "test_refactored_auto_analysis.py"
    "test_image_vectorization_integration.py"
    "test_uploads_vectorization.py"
    "test_quality_fix.py"
    "test_all_indexing_vectorization.py"
    "test_auto_analysis.py"
    "test_gemini_integration.py"
    "test_backward_compatibility.py"
    "test_image_logic.py"
    "test_gemini_structure.py"
    "test_pinecone_indexing.py"
    "test_vectorization_logic.py"
)

# Create backup directory
BACKUP_DIR="redundant_tests_backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Moving redundant test files to backup directory..."
for file in "${REDUNDANT_TESTS[@]}"; do
    if [ -f "$file" ]; then
        echo "  Moving: $file"
        mv "$file" "$BACKUP_DIR/"
    fi
done

# Keep essential test files
ESSENTIAL_TESTS=(
    "test_full_stack_integration.py"  # Our comprehensive test
    "test_api.py"                     # Basic API tests
)

echo "✅ Keeping essential test files:"
for file in "${ESSENTIAL_TESTS[@]}"; do
    if [ -f "$file" ]; then
        echo "  ✓ $file"
    fi
done

# Clean up redundant documentation files
echo "🧹 Cleaning up redundant documentation..."
REDUNDANT_DOCS=(
    "ALL_INDEXING_VECTORIZATION_COMPLETE.md"
    "ANALYSIS_FEATURE_FIX_SUMMARY.md"
    "ARCHITECTURAL_REFACTORING_SUMMARY.md"
    "BACKWARD_COMPATIBILITY_ANALYSIS.md"
    "BUG_FIXES_REPORT.md"
    "COMPATIBILITY_REPORT.md"
    "COMPREHENSIVE_VECTORIZATION_INTEGRATION.md"
    "CRITICAL_PINECONE_FIX_SUMMARY.md"
    "DEEP_DIVE_404_FIX.md"
    "END_TO_END_TEST_RESULTS.md"
    "FINAL_VERIFICATION_PLAN.md"
    "FRONTEND_TEST_REPORT.md"
    "FULL_STACK_FIX_COMPLETE.md"
    "FULL_STACK_FIX_SUMMARY.md"
    "GEMINI_2.5_PRO_UPDATE.md"
    "GEMINI_CONFIGURATION_GUIDE.md"
    "GEMINI_INTEGRATION_COMPLETE.md"
    "GEMINI_INTEGRATION_SUMMARY.md"
    "GEMINI_OFFICIAL_INTEGRATION_UPDATE.md"
    "GPT_5.0_MINI_MIGRATION_SUMMARY.md"
    "GRAYED_OUT_PROVIDERS_UPDATE.md"
    "HYDRATION_ERROR_FINAL_FIX.md"
    "HYDRATION_FIX_REPORT.md"
    "IMAGE_VECTORIZATION_INTEGRATION.md"
    "IMPLEMENTATION_SUMMARY.md"
    "MODEL_UPDATE_SUMMARY.md"
    "OPTIMIZATION_VERIFICATION_REPORT.md"
    "PINECONE_EVENTUAL_CONSISTENCY.md"
    "PINECONE_INDEXING_FIX.md"
    "REVIEWS_PAGE_PERFORMANCE_FIX.md"
    "SECURITY_ASSESSMENT_REPORT.md"
    "SETTINGS_PAGE_IMPLEMENTATION.md"
    "TIMEZONE_IMPLEMENTATION_SUMMARY.md"
    "TIME_USAGE_AUDIT_REPORT.md"
    "UPGRADE_COMPARISON.md"
    "UPGRADE_SUMMARY.md"
    "UTC_LOCAL_TIMEZONE_FINAL.md"
    "UTC_LOCAL_TIMEZONE_IMPLEMENTATION.md"
    "VERIFICATION_TEST_RESULTS.md"
    "gpt5_corrected_implementation.md"
    "gpt5_implementation_summary.md"
)

# Create docs backup directory
DOCS_BACKUP_DIR="redundant_docs_backup_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$DOCS_BACKUP_DIR"

echo "Moving redundant documentation to backup directory..."
for file in "${REDUNDANT_DOCS[@]}"; do
    if [ -f "$file" ]; then
        echo "  Moving: $file"
        mv "$file" "$DOCS_BACKUP_DIR/"
    fi
done

# Keep essential documentation
ESSENTIAL_DOCS=(
    "README.md"
    "PRD.md"
    "FULL_STACK_VERIFICATION_REPORT.md"
    "docs/"
)

echo "✅ Keeping essential documentation:"
for file in "${ESSENTIAL_DOCS[@]}"; do
    if [ -f "$file" ] || [ -d "$file" ]; then
        echo "  ✓ $file"
    fi
done

echo "🧹 Cleaning up temporary files..."
# Remove temporary files
find . -name "*.tmp" -delete 2>/dev/null || true
find . -name "*.log" -size +10M -delete 2>/dev/null || true
find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find . -name ".pytest_cache" -type d -exec rm -rf {} + 2>/dev/null || true

echo "✅ Cleanup completed!"
echo "📦 Backup directories created:"
echo "  - $BACKUP_DIR (redundant tests)"
echo "  - $DOCS_BACKUP_DIR (redundant docs)"
echo ""
echo "🎯 Project structure is now clean and organized!"
