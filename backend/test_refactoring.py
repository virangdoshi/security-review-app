#!/usr/bin/env python3
"""
Test script to verify architectural refactoring is successful.
Run this after refactoring to ensure all imports and functionality work.
"""

import sys
import traceback
from typing import List, Tuple

def test_imports() -> Tuple[bool, List[str]]:
    """Test that all critical imports work correctly."""
    errors = []
    
    print("Testing imports...")
    
    # Test main entry point
    try:
        from app.main import app
        print("  ✅ app.main imports successfully")
    except Exception as e:
        errors.append(f"app.main import failed: {e}")
        print(f"  ❌ app.main import failed: {e}")
    
    # Test database
    try:
        from app.database import get_db, init_db, Base
        print("  ✅ app.database imports successfully")
    except Exception as e:
        errors.append(f"app.database import failed: {e}")
        print(f"  ❌ app.database import failed: {e}")
    
    # Test services
    try:
        from app.services.analysis_service import AnalysisService
        print("  ✅ app.services.analysis_service imports successfully")
    except Exception as e:
        errors.append(f"app.services.analysis_service import failed: {e}")
        print(f"  ❌ app.services.analysis_service import failed: {e}")
    
    try:
        from app.services.vector_service import VectorService
        print("  ✅ app.services.vector_service imports successfully")
    except Exception as e:
        errors.append(f"app.services.vector_service import failed: {e}")
        print(f"  ❌ app.services.vector_service import failed: {e}")
    
    try:
        from app.services.knowledge_integrations import IntegrationsManager
        print("  ✅ app.services.knowledge_integrations imports successfully")
    except Exception as e:
        errors.append(f"app.services.knowledge_integrations import failed: {e}")
        print(f"  ❌ app.services.knowledge_integrations import failed: {e}")
    
    try:
        from app.services.indexing_service import IndexingService
        print("  ✅ app.services.indexing_service imports successfully")
    except Exception as e:
        errors.append(f"app.services.indexing_service import failed: {e}")
        print(f"  ❌ app.services.indexing_service import failed: {e}")
    
    # Test routers
    try:
        from app.routers import analysis, auth, chat, documents
        print("  ✅ app.routers imports successfully")
    except Exception as e:
        errors.append(f"app.routers import failed: {e}")
        print(f"  ❌ app.routers import failed: {e}")
    
    # Test credentials service
    try:
        from app.credentials_service import IntegrationCredentialsService
        print("  ✅ app.credentials_service imports successfully")
    except Exception as e:
        errors.append(f"app.credentials_service import failed: {e}")
        print(f"  ❌ app.credentials_service import failed: {e}")
    
    return len(errors) == 0, errors

def test_no_legacy_imports() -> Tuple[bool, List[str]]:
    """Verify that legacy imports don't exist."""
    errors = []
    
    print("\nChecking for legacy imports...")
    
    # These should NOT work anymore
    legacy_imports = [
        "services.integration_fetchers",
        "services.document_indexer",
    ]
    
    for legacy_import in legacy_imports:
        try:
            __import__(legacy_import)
            errors.append(f"Legacy import '{legacy_import}' still exists - should be deleted")
            print(f"  ❌ Legacy import '{legacy_import}' still accessible")
        except ImportError:
            print(f"  ✅ Legacy import '{legacy_import}' properly removed")
    
    return len(errors) == 0, errors

def test_database_session_pattern() -> Tuple[bool, List[str]]:
    """Test that database session management follows correct pattern."""
    errors = []
    
    print("\nTesting database session pattern...")
    
    try:
        from app.database import get_db
        
        # Test generator pattern
        db_gen = get_db()
        db = next(db_gen)
        
        # Verify session is created
        if db is None:
            errors.append("Database session is None")
            print("  ❌ Database session is None")
        else:
            print("  ✅ Database session created successfully")
            
            # Test cleanup
            try:
                db.close()
                print("  ✅ Database session closes successfully")
            except Exception as e:
                errors.append(f"Database session close failed: {e}")
                print(f"  ❌ Database session close failed: {e}")
    
    except Exception as e:
        errors.append(f"Database session pattern test failed: {e}")
        print(f"  ❌ Database session pattern test failed: {e}")
    
    return len(errors) == 0, errors

def test_service_initialization() -> Tuple[bool, List[str]]:
    """Test that services can be initialized without circular dependencies."""
    errors = []
    
    print("\nTesting service initialization...")
    
    try:
        from app.database import get_db
        from app.services.analysis_service import AnalysisService
        
        # Get database session
        db_gen = get_db()
        db = next(db_gen)
        
        try:
            # Try to initialize AnalysisService
            service = AnalysisService(db, user_id="test")
            print("  ✅ AnalysisService initializes without circular dependency errors")
            
            # Verify sub-services are initialized
            if service.document_service is None:
                errors.append("DocumentService not initialized")
                print("  ❌ DocumentService not initialized")
            else:
                print("  ✅ DocumentService initialized")
            
            if service.knowledge_service is None:
                errors.append("KnowledgeService not initialized")
                print("  ❌ KnowledgeService not initialized")
            else:
                print("  ✅ KnowledgeService initialized")
                
        finally:
            db.close()
    
    except Exception as e:
        errors.append(f"Service initialization failed: {e}")
        print(f"  ❌ Service initialization failed: {e}")
        traceback.print_exc()
    
    return len(errors) == 0, errors

def test_integrations_manager() -> Tuple[bool, List[str]]:
    """Test that IntegrationsManager works correctly."""
    errors = []
    
    print("\nTesting IntegrationsManager...")
    
    try:
        from app.services.knowledge_integrations import IntegrationsManager
        
        # Initialize manager
        manager = IntegrationsManager()
        print("  ✅ IntegrationsManager initializes successfully")
        
        # Verify it has expected methods
        required_methods = ['add_integration', 'search_all', 'index_document_with_vectorization']
        for method in required_methods:
            if not hasattr(manager, method):
                errors.append(f"IntegrationsManager missing method: {method}")
                print(f"  ❌ Missing method: {method}")
            else:
                print(f"  ✅ Has method: {method}")
    
    except Exception as e:
        errors.append(f"IntegrationsManager test failed: {e}")
        print(f"  ❌ IntegrationsManager test failed: {e}")
        traceback.print_exc()
    
    return len(errors) == 0, errors

def main():
    """Run all tests."""
    print("=" * 70)
    print("ARCHITECTURAL REFACTORING VERIFICATION TESTS")
    print("=" * 70)
    
    all_tests = [
        ("Import Tests", test_imports),
        ("Legacy Import Removal", test_no_legacy_imports),
        ("Database Session Pattern", test_database_session_pattern),
        ("Service Initialization", test_service_initialization),
        ("IntegrationsManager", test_integrations_manager),
    ]
    
    results = []
    all_errors = []
    
    for test_name, test_func in all_tests:
        print(f"\n{'=' * 70}")
        print(f"Running: {test_name}")
        print('=' * 70)
        
        try:
            success, errors = test_func()
            results.append((test_name, success))
            all_errors.extend(errors)
        except Exception as e:
            print(f"\n❌ Test suite error: {e}")
            traceback.print_exc()
            results.append((test_name, False))
            all_errors.append(f"{test_name}: {e}")
    
    # Print summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, success in results if success)
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nResults: {passed}/{total} tests passed")
    
    if all_errors:
        print("\n" + "=" * 70)
        print("ERRORS ENCOUNTERED")
        print("=" * 70)
        for error in all_errors:
            print(f"  • {error}")
    
    print("\n" + "=" * 70)
    
    if passed == total:
        print("🎉 ALL TESTS PASSED - Refactoring successful!")
        return 0
    else:
        print("⚠️  SOME TESTS FAILED - Review errors above")
        return 1

if __name__ == "__main__":
    sys.exit(main())
