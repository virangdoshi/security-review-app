#!/usr/bin/env python3
"""Debug script to check what's in Pinecone"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.services.vector_service import VectorService

async def debug_pinecone():
    print("🔍 Debugging Pinecone contents...")
    
    vector_service = VectorService()
    if not vector_service.enabled:
        print("❌ Vector service not enabled")
        return
    
    print(f"✅ Vector service enabled, index: {vector_service.index_name}")
    
    # Test namespaces
    namespaces = ["documents", "confluence-main", "url-fetches", "default"]
    
    for namespace in namespaces:
        print(f"\n📂 Checking namespace: {namespace}")
        try:
            # Try to list some vectors (using dummy query)
            index = vector_service.index
            response = index.query(
                vector=[0.1] * 1536,  # Dummy vector
                top_k=10,
                namespace=namespace,
                include_metadata=True
            )
            
            matches = response.get("matches", [])
            print(f"   Found {len(matches)} vectors in {namespace}")
            
            if matches:
                print("   Sample documents:")
                for i, match in enumerate(matches[:3]):
                    metadata = match.get("metadata", {})
                    print(f"     {i+1}. ID: {match.get('id', 'unknown')}")
                    print(f"        Title: {metadata.get('title', 'No title')[:50]}...")
                    print(f"        Source: {metadata.get('source', 'unknown')}")
                    print(f"        Content length: {len(metadata.get('content', ''))}")
                    print()
            
        except Exception as e:
            print(f"   ❌ Error checking {namespace}: {e}")

if __name__ == "__main__":
    asyncio.run(debug_pinecone())
