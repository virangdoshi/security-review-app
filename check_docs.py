#!/usr/bin/env python3
import asyncio
import sys
sys.path.append('backend')

from app.database import SessionLocal, DocumentTable

async def check_documents():
    db = SessionLocal()
    # Check a few specific failing document IDs
    failing_ids = ['0c644026-42d0-4389-995e-abf5df74096d', '04dce247-2e8f-4ff8-ad0d-919cb086868e', '361638d6-02f2-41a8-80a5-78b2269b8871']
    
    for doc_id in failing_ids:
        doc = db.query(DocumentTable).filter(DocumentTable.id == doc_id).first()
        if doc:
            print(f'Document {doc_id}: filename={doc.filename}, type={doc.document_type}, content_length={len(doc.content) if doc.content else 0}, status={doc.status}')
        else:
            print(f'Document {doc_id}: NOT FOUND in SQL database')
        
        # Check if it exists in Pinecone by querying vector service
        try:
            from app.services.vector_service import VectorService
            vector_service = VectorService()
            if vector_service.enabled:
                pinecone_doc = await vector_service.get_document_by_id(doc_id, namespace='documents', max_retries=1)
                if pinecone_doc:
                    print(f'  Found in Pinecone: title={pinecone_doc.get("title", "N/A")}, content_length={len(pinecone_doc.get("content", ""))}')
                else:
                    print(f'  NOT FOUND in Pinecone documents namespace')
            else:
                print(f'  Pinecone not enabled')
        except Exception as e:
            print(f'  Error checking Pinecone: {e}')
        print()
    
    db.close()

if __name__ == "__main__":
    asyncio.run(check_documents())
