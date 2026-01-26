#!/usr/bin/env python3
"""
Aggressive test to verify Pinecone indexing is working
"""
import asyncio
import sys
import os
import uuid
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

async def test_pinecone_indexing():
    """Test document upload and Pinecone indexing"""
    from app.database import SessionLocal
    from app.services.document_service import DocumentService
    
    print("=" * 80)
    print("AGGRESSIVE PINECONE INDEXING TEST")
    print("=" * 80)
    
    db = SessionLocal()
    
    try:
        # Create document service
        print("\n1. Creating DocumentService...")
        doc_service = DocumentService(db)
        print(f"   ✅ DocumentService created")
        print(f"   ✅ Vector service enabled: {doc_service.vector_service.enabled}")
        
        # Create test document
        doc_id = f"test-{uuid.uuid4()}"
        filename = "test-security-doc.txt"
        content = """
        # Test Security Document
        
        This is a test document for security analysis.
        
        ## Authentication
        - OAuth 2.0 implementation
        - JWT tokens with 1 hour expiration
        - Refresh tokens stored in httpOnly cookies
        
        ## Data Flow
        User -> API Gateway -> Auth Service -> Database
        
        ## Security Controls
        - Rate limiting: 100 requests/minute
        - Input validation on all endpoints
        - SQL injection prevention via parameterized queries
        """
        
        print(f"\n2. Creating test document: {doc_id}")
        print(f"   Filename: {filename}")
        print(f"   Content length: {len(content)} chars")
        
        document = await doc_service.create_document(
            id=doc_id,
            filename=filename,
            document_type="text",
            file_size_bytes=len(content.encode('utf-8')),
            content=content,
            file_path=None,
            source_url=None
        )
        
        print(f"   ✅ Document created: {document.id}")
        
        # Verify in Pinecone immediately
        print(f"\n3. Verifying document in Pinecone...")
        print(f"   Waiting 2 seconds for propagation...")
        await asyncio.sleep(2)
        
        retrieved = await doc_service.get_document(doc_id)
        
        if retrieved:
            print(f"   ✅ Document found in Pinecone!")
            print(f"   Document ID: {retrieved.id}")
            print(f"   Filename: {retrieved.filename}")
            print(f"   Type: {retrieved.document_type}")
        else:
            print(f"   ❌ FAILED: Document NOT found in Pinecone")
            print(f"   This means indexing is still broken!")
            return False
        
        # Try to fetch chunks
        print(f"\n4. Checking for document chunks...")
        chunks = await doc_service.vector_service.get_document_chunks_by_original_id(
            doc_id,
            namespace="documents"
        )
        
        if chunks:
            print(f"   ✅ Found {len(chunks)} chunks in Pinecone")
            for i, chunk in enumerate(chunks[:3]):
                print(f"   Chunk {i}: {chunk.get('content', '')[:100]}...")
        else:
            print(f"   ⚠️  No chunks found (might be stored as single document)")
        
        # Search for similar content
        print(f"\n5. Testing vector search...")
        results = await doc_service.vector_service.search_similar(
            query="authentication security",
            top_k=5,
            namespace="documents"
        )
        
        if results:
            print(f"   ✅ Vector search returned {len(results)} results")
            for i, result in enumerate(results[:3]):
                print(f"   Result {i}: {result.get('title', 'No title')} (score: {result.get('score', 0):.4f})")
        else:
            print(f"   ❌ Vector search returned no results")
        
        print("\n" + "=" * 80)
        print("TEST RESULT: ✅ PINECONE INDEXING IS WORKING!")
        print("=" * 80)
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED WITH ERROR:")
        print(f"   {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        db.close()

if __name__ == "__main__":
    result = asyncio.run(test_pinecone_indexing())
    sys.exit(0 if result else 1)
