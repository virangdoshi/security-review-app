#!/usr/bin/env python3
"""Debug script to check SQL database content"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import get_db, DocumentTable
from sqlalchemy.orm import Session

def debug_sql_content():
    print("🔍 Debugging SQL database content...")
    
    try:
        db = next(get_db())
        
        # Check all documents
        docs = db.query(DocumentTable).all()
        print(f"Total documents in SQL: {len(docs)}")
        
        print("\n📄 Document content status:")
        for doc in docs:
            has_content = bool(doc.content)
            content_preview = (doc.content[:100] + "...") if doc.content and len(doc.content) > 100 else (doc.content or "NONE")
            print(f"  ID: {doc.id}")
            print(f"  Title: {doc.filename}")
            print(f"  Has Content: {has_content}")
            print(f"  Content Preview: {content_preview}")
            print(f"  Source URL: {doc.source_url}")
            print("  ---")
        
        # Check specific documents that were failing
        failing_docs = ['6641861f-de95-493d-9fbe-7825d332a215', 'url-2847633429403222780', 'url--1123974909454596249']
        print(f"\n🎯 Checking specific failing documents:")
        for doc_id in failing_docs:
            doc = db.query(DocumentTable).filter(DocumentTable.id == doc_id).first()
            if doc:
                print(f"  {doc_id}: {'✅ Has content' if doc.content else '❌ No content'}")
            else:
                print(f"  {doc_id}: ❌ Not found in SQL")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    debug_sql_content()
