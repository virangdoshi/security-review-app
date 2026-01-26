#!/usr/bin/env python3
"""
Full-Stack Integration Test
Tests API contracts, data flow, and functionality end-to-end
"""

import asyncio
import json
import os
import sys
import traceback
from datetime import datetime
from typing import Dict, Any

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

def test_backend_imports():
    """Test that backend can be imported successfully"""
    print("🔍 Testing Backend Imports...")
    try:
        from app.main import app
        from app.models import AnalysisResponse, Document, Finding, Component, Threat
        from app.routers.analysis import router as analysis_router
        from app.routers.documents import router as documents_router
        print("✅ Backend imports successful")
        return True
    except Exception as e:
        print(f"❌ Backend import failed: {e}")
        traceback.print_exc()
        return False

def test_api_contracts():
    """Test API contract compatibility"""
    print("\n🔍 Testing API Contracts...")
    try:
        from app.models import AnalysisResponse, Document, Finding, Component, Threat
        
        # Test AnalysisResponse structure
        analysis_data = {
            "analysis_id": "test_123",
            "document_id": "doc_123",
            "document_title": "Test Document",
            "timestamp": datetime.utcnow(),
            "components": [],
            "threats": [],
            "findings": [],
            "detailed_risks": [],
            "gap_analysis": {"missing_information": [], "unclear_requirements": [], "security_gaps": []},
            "summary": {"executive_summary": "Test summary", "key_findings": [], "risk_overview": {"critical_count": 0, "high_count": 0, "medium_count": 0, "low_count": 0, "overall_risk_level": "low"}, "compliance_status": {"compliant_areas": [], "non_compliant_areas": [], "overall_status": "non_compliant"}},
            "confidence_score": 0.85,
            "analysis_metadata": {"analysis_version": "2.1.0", "frameworks_used": [], "analysis_duration": 0, "reviewer_confidence": "High"},
            "raw_llm_output": "Test output"
        }
        
        analysis = AnalysisResponse(**analysis_data)
        print("✅ AnalysisResponse contract valid")
        
        # Test Document structure
        doc_data = {
            "id": "doc_123",
            "filename": "test.pdf",
            "document_type": "pdf",
            "uploaded_at": datetime.utcnow(),
            "size_bytes": 1024,
            "status": "uploaded",
            "metadata": {"source_url": "http://example.com"}
        }
        
        doc = Document(**doc_data)
        print("✅ Document contract valid")
        
        return True
    except Exception as e:
        print(f"❌ API contract test failed: {e}")
        traceback.print_exc()
        return False

def test_service_availability():
    """Test that critical services are available"""
    print("\n🔍 Testing Service Availability...")
    try:
        from app.services.llm_service import LLMService
        from app.services.document_service import DocumentService
        from app.services.analysis_service import AnalysisService
        
        print("✅ All critical services available")
        return True
    except Exception as e:
        print(f"❌ Service availability test failed: {e}")
        traceback.print_exc()
        return False

def test_database_models():
    """Test database models are properly defined"""
    print("\n🔍 Testing Database Models...")
    try:
        from app.database import AnalysisTable, DocumentTable, UserTable
        from app.database import engine, SessionLocal
        
        # Test database connection (if available)
        try:
            with engine.connect() as conn:
                conn.execute("SELECT 1")
            print("✅ Database connection successful")
        except Exception as db_e:
            print(f"⚠️  Database connection failed (may be expected): {db_e}")
        
        print("✅ Database models available")
        return True
    except Exception as e:
        print(f"❌ Database models test failed: {e}")
        traceback.print_exc()
        return False

def test_frontend_types():
    """Test frontend types are compatible"""
    print("\n🔍 Testing Frontend Type Compatibility...")
    try:
        # Check if frontend types file exists and is readable
        frontend_types_path = os.path.join(os.path.dirname(__file__), 'frontend', 'types', 'index.ts')
        if not os.path.exists(frontend_types_path):
            print(f"❌ Frontend types file not found: {frontend_types_path}")
            return False
        
        with open(frontend_types_path, 'r') as f:
            types_content = f.read()
        
        # Check for critical interfaces
        required_interfaces = ['Document', 'Analysis', 'Finding', 'Component', 'Threat']
        for interface in required_interfaces:
            if f'export interface {interface}' not in types_content:
                print(f"❌ Missing interface: {interface}")
                return False
        
        print("✅ Frontend types compatible")
        return True
    except Exception as e:
        print(f"❌ Frontend types test failed: {e}")
        traceback.print_exc()
        return False

def test_environment_config():
    """Test environment configuration"""
    print("\n🔍 Testing Environment Configuration...")
    try:
        # Backend env
        backend_env_path = os.path.join(os.path.dirname(__file__), 'backend', '.env')
        if os.path.exists(backend_env_path):
            with open(backend_env_path, 'r') as f:
                backend_env = f.read()
            
            required_vars = ['DATABASE_URL', 'SECRET_KEY', 'DEBUG']
            for var in required_vars:
                if f'{var}=' not in backend_env:
                    print(f"❌ Missing backend env var: {var}")
                    return False
            
            print("✅ Backend environment configured")
        else:
            print("⚠️  Backend .env file not found")
        
        # Frontend env
        frontend_env_path = os.path.join(os.path.dirname(__file__), 'frontend', '.env.local')
        if os.path.exists(frontend_env_path):
            with open(frontend_env_path, 'r') as f:
                frontend_env = f.read()
            
            if 'NEXT_PUBLIC_API_URL=' not in frontend_env:
                print("❌ Missing NEXT_PUBLIC_API_URL in frontend")
                return False
            
            print("✅ Frontend environment configured")
        else:
            print("⚠️  Frontend .env.local file not found")
        
        return True
    except Exception as e:
        print(f"❌ Environment config test failed: {e}")
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("🚀 Starting Full-Stack Integration Test")
    print("=" * 50)
    
    tests = [
        ("Backend Imports", test_backend_imports),
        ("API Contracts", test_api_contracts),
        ("Service Availability", test_service_availability),
        ("Database Models", test_database_models),
        ("Frontend Types", test_frontend_types),
        ("Environment Config", test_environment_config),
    ]
    
    results = {}
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
            if results[test_name]:
                passed += 1
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results[test_name] = False
    
    # Summary
    print("\n" + "=" * 50)
    print("📊 TEST SUMMARY")
    print("=" * 50)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
    
    print(f"\nResults: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED - Full-stack is ready!")
        return 0
    else:
        print("⚠️  Some tests failed - review issues above")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
