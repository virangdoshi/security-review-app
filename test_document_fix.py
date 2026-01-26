#!/usr/bin/env python3
"""
Test script to verify document content retrieval fix
"""
import asyncio
import sys
import os

# Add the backend directory to the Python path
sys.path.insert(0, '/home/virang/Documents/Github/new-proj/backend')

from app.database import get_db
from app.services.document_service import DocumentService

async def test_document_retrieval():
    """Test document retrieval from SQL and Pinecone"""
    print("Testing document content retrieval fix...")
    
    try:
        # Get database session
        db = next(get_db())
        
        # Create document service
        doc_service = DocumentService(db)
        
        # Get a few document IDs from the database to test
        from app.database import DocumentTable
        documents = db.query(DocumentTable).limit(5).all()
        
        if not documents:
            print("No documents found in database to test")
            return False
        
        print(f"Found {len(documents)} documents to test")
        
        success_count = 0
        for doc in documents:
            print(f"\nTesting document: {doc.id} - {doc.filename}")
            
            # Test the fixed get_document_content method
            content = await doc_service.get_document_content(doc.id)
            
            if content:
                print(f"✅ Successfully retrieved content ({len(content)} chars)")
                success_count += 1
                
                # Show first 100 chars as preview
                preview = content[:100].replace('\n', ' ')
                print(f"   Preview: {preview}...")
            else:
                print(f"❌ Failed to retrieve content")
        
        print(f"\n=== RESULTS ===")
        print(f"Successfully retrieved: {success_count}/{len(documents)} documents")
        print(f"Success rate: {(success_count/len(documents))*100:.1f}%")
        
        if success_count == len(documents):
            print("🎉 All documents retrieved successfully! Fix appears to be working.")
            return True
        else:
            print("⚠️  Some documents still failing. Further investigation needed.")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        if 'db' in locals():
            db.close()

if __name__ == "__main__":
    result = asyncio.run(test_document_retrieval())
    sys.exit(0 if result else 1)
