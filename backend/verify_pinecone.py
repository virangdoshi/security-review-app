#!/usr/bin/env python3
"""
Verify Pinecone data after end-to-end test
"""

import asyncio
import os
import sys

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

from app.services.vector_service import VectorService


async def verify_pinecone_data():
    """Verify data was stored in Pinecone"""
    
    print("=== Verifying Pinecone Data ===")
    
    # Initialize vector service
    vector_service = VectorService()
    
    if not vector_service.enabled:
        print("❌ Vector service not enabled")
        return
    
    print("✅ Vector service connected")
    
    # Get index stats
    stats = await vector_service.get_index_stats()
    print(f"\n📊 Overall Index Stats:")
    print(f"   Dimension: {stats.get('dimension', 0)}")
    print(f"   Total vectors: {stats.get('total_vector_count', 0)}")
    print(f"   Index fullness: {stats.get('index_fullness', 0):.2%}")
    
    # Check our namespace
    namespace = "confluence-sd"
    namespace_stats = await vector_service.get_index_stats(namespace)
    print(f"\n📊 Namespace '{namespace}' Stats:")
    print(f"   Vectors: {namespace_stats.get('namespace_vector_count', 0)}")
    
    # Test search with our data
    print(f"\n🔍 Testing Search Results:")
    
    test_queries = [
        "cloud migration",
        "TTD Cloud migration 2", 
        "architecture",
        "diagram"
    ]
    
    for query in test_queries:
        results = await vector_service.search_similar(query, top_k=5, namespace=namespace)
        print(f"\n   Query: '{query}'")
        print(f"   Results: {len(results)}")
        
        for i, result in enumerate(results):
            title = result.get('title', 'No title')
            score = result.get('score', 0)
            content_preview = result.get('content', '')[:100] + "..." if len(result.get('content', '')) > 100 else result.get('content', '')
            source_type = result.get('source_type', 'unknown')
            
            print(f"     {i+1}. {title}")
            print(f"        Score: {score:.3f}")
            print(f"        Type: {source_type}")
            print(f"        Content: {content_preview}")
    
    # Test image search (should return no results since image wasn't downloaded)
    print(f"\n🔍 Testing Image Search:")
    image_results = await vector_service.search_similar("image diagram architecture", top_k=3, namespace=namespace)
    print(f"   Image-related results: {len(image_results)}")
    
    # Show vector details
    if namespace_stats.get('namespace_vector_count', 0) > 0:
        print(f"\n📦 Vector Details:")
        # Try to get a specific document by ID
        doc_id = "confluence-36175877"
        document = await vector_service.get_document_by_id(doc_id, namespace)
        
        if document:
            print(f"   Document ID: {document['id']}")
            print(f"   Title: {document['title']}")
            print(f"   Content length: {len(document['content'])} chars")
            print(f"   Source: {document['source']}")
            print(f"   Type: {document['source_type']}")
        else:
            print(f"   Document not found by ID")

if __name__ == "__main__":
    # Set environment
    os.environ['DATABASE_URL'] = 'mysql+pymysql://user:QJ5%2AzBV%2Cy%7DX%5EP0x%40@127.0.0.1:3306/security_review'
    os.environ['PINECONE_API_KEY'] = 'pcsk_2rHQsP_McM8QHMa8J1uYhGmr2EnTvByZkNTsFSz3oL2MhchnxCsYB4jxJuWaHwZGyaUtwq'
    os.environ['OPENAI_API_KEY'] = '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'
    
    asyncio.run(verify_pinecone_data())
