#!/usr/bin/env python3
"""
Test script to measure Pinecone indexing and retrieval performance
"""
import asyncio
import time
from dotenv import load_dotenv
import os
from pinecone import Pinecone

# Load environment
load_dotenv()

async def test_pinecone_performance():
    pc = Pinecone(api_key=os.getenv('PINECONE_API_KEY'))
    index = pc.Index('security-knowledge')
    
    print('⏱️  Pinecone Performance Analysis')
    print('=' * 50)
    
    # Test 1: Document Retrieval (existing document)
    print('\n📊 Test 1: Document Retrieval')
    doc_id = 'url-2847633429403222780'  # From our recent test
    
    start = time.time()
    response = index.fetch(ids=[doc_id], namespace='documents')
    fetch_time = time.time() - start
    
    print(f'   🔍 Retrieval Time: {fetch_time:.3f}s')
    print(f'   📄 Document Found: {doc_id in response.get("vectors", {})}')
    
    # Test 2: Document Indexing
    print('\n📊 Test 2: Document Indexing')
    from app.services.vector_service import VectorService
    
    vector_service = VectorService()
    test_doc = {
        'id': 'timing-test-doc',
        'content': 'This is a test document for measuring indexing performance.',
        'source': 'timing-test',
        'source_type': 'external_url',
        'document_type': 'external_url',
        'title': 'Timing Test Document',
        'url': 'https://example.com/test',
        'created_at': '2026-01-24T09:38:00.000Z'
    }
    
    # Measure embedding creation
    embedding_start = time.time()
    embedding = await vector_service.create_embeddings([test_doc['content']])
    embedding_time = time.time() - embedding_start
    
    # Measure upsert
    upsert_start = time.time()
    success = await vector_service.upsert_documents([test_doc], namespace='documents')
    upsert_time = time.time() - upsert_start
    
    total_indexing = embedding_time + upsert_time
    
    print(f'   📝 Embedding Creation: {embedding_time:.3f}s')
    print(f'   ⬆️  Document Upsert: {upsert_time:.3f}s')
    print(f'   📊 Total Indexing: {total_indexing:.3f}s')
    print(f'   ✅ Index Success: {success}')
    
    # Test 3: Eventual Consistency Delay
    print('\n📊 Test 3: Eventual Consistency Delay')
    
    # Immediately try to retrieve the just-indexed document
    retrieval_times = []
    for attempt in range(5):
        start = time.time()
        response = index.fetch(ids=['timing-test-doc'], namespace='documents')
        retrieval_time = time.time() - start
        retrieval_times.append(retrieval_time)
        
        found = 'timing-test-doc' in response.get('vectors', {})
        print(f'   Attempt {attempt + 1}: {retrieval_time:.3f}s - {"✅ Found" if found else "❌ Not found"}')
        
        if found:
            break
        await asyncio.sleep(0.5)
    
    # Test 4: Full Analysis Flow Simulation
    print('\n📊 Test 4: Full Analysis Flow Simulation')
    
    # Simulate: Fetch URL -> Index -> Retrieve -> Analyze
    flow_start = time.time()
    
    # Step 1: Index (we already measured this)
    flow_time = total_indexing
    
    # Step 2: Wait for eventual consistency (if needed)
    consistency_wait = 0
    for attempt in range(5):
        start = time.time()
        response = index.fetch(ids=['timing-test-doc'], namespace='documents')
        retrieval_time = time.time() - start
        if 'timing-test-doc' in response.get('vectors', {}):
            break
        await asyncio.sleep(0.5)
        consistency_wait += 0.5 + retrieval_time
    
    flow_time += consistency_wait
    
    # Step 3: Document retrieval for analysis
    retrieval_start = time.time()
    response = index.fetch(ids=['timing-test-doc'], namespace='documents')
    final_retrieval = time.time() - retrieval_start
    flow_time += final_retrieval
    
    print(f'   📝 Indexing: {total_indexing:.3f}s')
    print(f'   ⏳ Consistency Wait: {consistency_wait:.3f}s')
    print(f'   🔍 Final Retrieval: {final_retrieval:.3f}s')
    print(f'   📊 Total Flow Time: {flow_time:.3f}s')
    
    # Cleanup
    try:
        index.delete(ids=['timing-test-doc'], namespace='documents')
        print('\n🧹 Test document cleaned up')
    except:
        pass
    
    # Summary
    print('\n📊 Performance Summary')
    print('=' * 50)
    print(f'   🔍 Document Retrieval: {fetch_time:.3f}s')
    print(f'   📝 Document Indexing: {total_indexing:.3f}s')
    print(f'   📊 Full Analysis Flow: {flow_time:.3f}s')
    print(f'   ⏱️  Typical Range: 0.5-3.0s (depends on consistency)')

if __name__ == "__main__":
    asyncio.run(test_pinecone_performance())
