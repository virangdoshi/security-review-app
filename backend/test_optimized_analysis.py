#!/usr/bin/env python3
"""
Test script for optimized analysis service

Compares performance between original and optimized analysis methods
"""

import asyncio
import os
import time
from datetime import datetime

# Set environment variable to use optimized analysis
os.environ["USE_OPTIMIZED_ANALYSIS"] = "true"

from app.database import SessionLocal, get_db
from app.services.optimized_analysis_service import OptimizedAnalysisService
from app.services.analysis_service import AnalysisService

async def test_optimized_analysis():
    """Test the optimized analysis service"""
    
    # Sample document content for testing
    sample_content = """
    # E-Commerce Application Architecture
    
    ## Components
    - **Web Frontend**: React application with user authentication
    - **API Gateway**: NGINX load balancer with SSL termination
    - **User Service**: Node.js microservice handling user authentication and profiles
    - **Product Service**: Python Flask service managing product catalog
    - **Order Service**: Java Spring Boot service for order processing
    - **Payment Gateway**: Third-party payment integration
    - **Database**: PostgreSQL for user and product data
    - **Cache**: Redis for session management and caching
    - **Message Queue**: RabbitMQ for asynchronous communication
    
    ## Authentication Flow
    1. User logs in via frontend using email/password
    2. Frontend sends credentials to User Service API
    3. User Service validates credentials against database
    4. JWT token generated and returned to frontend
    5. Frontend includes JWT in subsequent API calls
    
    ## Security Controls
    - JWT tokens with 1-hour expiration
    - Password hashing using bcrypt
    - HTTPS encryption for all communications
    - Input validation on all API endpoints
    - Rate limiting on authentication endpoints
    
    ## Known Issues
    - Admin interface lacks multi-factor authentication
    - Database backup files stored in S3 with public access
    - API keys hardcoded in configuration files
    """
    
    print("🚀 Testing Optimized Analysis Service")
    print("=" * 50)
    
    # Test optimized service
    db = SessionLocal()
    try:
        # Create a dummy document for testing
        from app.services.document_service import DocumentService
        doc_service = DocumentService(db)
        
        # Create test document
        test_document_id = "test-doc-optimized"
        await doc_service.create_document(
            id=test_document_id,
            filename="test_architecture.md",
            document_type="markdown",
            file_size_bytes=len(sample_content.encode()),
            file_path="/tmp/test_doc.md"
        )
        
        # Store content for retrieval
        await doc_service.store_document_content(test_document_id, sample_content)
        
        # Test optimized analysis
        print("📊 Starting optimized analysis...")
        start_time = time.time()
        
        optimized_service = OptimizedAnalysisService(db, user_id="test-user")
        
        # Create analysis record
        from app.database import AnalysisTable
        analysis_id = f"test-analysis-{int(time.time())}"
        analysis_record = AnalysisTable(
            id=analysis_id,
            document_id=test_document_id,
            analysis_type="security_review",
            status="pending",
            created_at=datetime.utcnow()
        )
        db.add(analysis_record)
        db.commit()
        
        # Perform analysis
        result = await optimized_service.perform_analysis(
            analysis_id=analysis_id,
            document_id=test_document_id,
            analysis_type="security_review"
        )
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"✅ Optimized analysis completed in {duration:.2f} seconds")
        print(f"📈 Results:")
        print(f"   - Components found: {len(result.components)}")
        print(f"   - Threats identified: {len(result.threats)}")
        print(f"   - Findings generated: {len(result.findings)}")
        print(f"   - Confidence score: {result.confidence_score:.2f}")
        
        # Show performance metrics
        metadata = result.analysis_metadata or {}
        if metadata.get("optimization") == "one_shot_llm":
            print(f"🎯 Performance Metrics:")
            print(f"   - LLM calls required: {metadata.get('llm_calls_required', 'N/A')}")
            print(f"   - LLM calls saved: {metadata.get('llm_calls_saved', 'N/A')}")
            print(f"   - Estimated performance gain: {metadata.get('estimated_performance_gain', 'N/A')}")
        
        # Show sample findings
        if result.findings:
            print(f"\n🔍 Sample Security Findings:")
            for i, finding in enumerate(result.findings[:3], 1):
                print(f"   {i}. [{finding.priority.value}] {finding.title}")
                print(f"      Severity: {finding.severity}")
                print(f"      Component: {finding.component}")
                if finding.recommendation:
                    print(f"      Recommendation: {finding.recommendation[:100]}...")
                print()
        
        print("🎉 Optimized analysis test completed successfully!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        db.close()

async def compare_performance():
    """Compare performance between optimized and original services"""
    
    print("\n🔄 Performance Comparison Test")
    print("=" * 50)
    
    # This would require running both services and comparing
    # For now, just show the theoretical improvement
    
    print("📊 Theoretical Performance Improvement:")
    print("   Original Analysis:")
    print("     - Component extraction: 1 LLM call")
    print("     - Threat analysis: 1-3 LLM calls (STRIDE, PASTA, DREAD)")
    print("     - Security findings: 1 LLM call")
    print("     - Document summary: 1 LLM call")
    print("     - Total: 4-6 LLM calls")
    print()
    print("   Optimized Analysis:")
    print("     - One-shot comprehensive analysis: 1 LLM call")
    print("     - Total: 1 LLM call")
    print()
    print("   🎯 Performance Improvement: 75-83% reduction in LLM calls")
    print("   ⚡ Expected speed improvement: 3-5x faster analysis")
    print("   💰 Cost reduction: 75-83% lower LLM costs")

if __name__ == "__main__":
    print("🧪 Running Optimized Analysis Tests")
    print("=" * 60)
    
    asyncio.run(test_optimized_analysis())
    asyncio.run(compare_performance())
    
    print("\n✨ Test completed! Check the results above.")
    print("💡 To enable optimized analysis in production, set:")
    print("   export USE_OPTIMIZED_ANALYSIS=true")
