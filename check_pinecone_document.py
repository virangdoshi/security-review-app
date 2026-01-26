#!/usr/bin/env python3
"""
Script to directly query Pinecone and check if a document exists
"""
import os
import sys
from dotenv import load_dotenv
from pinecone import Pinecone

# Load environment variables
load_dotenv()

# Initialize Pinecone
api_key = os.getenv('PINECONE_API_KEY')
if not api_key:
    print("ERROR: PINECONE_API_KEY not set")
    sys.exit(1)

pc = Pinecone(api_key=api_key)
index = pc.Index('security-knowledge')

# Document ID to check (from latest test)
doc_id = "url-755364310954533783"

print(f"Checking for document: {doc_id}")
print("=" * 60)

# Check all namespaces
namespaces_to_check = ["documents", "url-fetches", "default", "confluence-main"]

for namespace in namespaces_to_check:
    print(f"\nNamespace: {namespace}")
    try:
        response = index.fetch(ids=[doc_id], namespace=namespace)
        vectors = response.get("vectors", {})
        
        if doc_id in vectors:
            print(f"  ✅ FOUND in namespace '{namespace}'")
            metadata = vectors[doc_id].get("metadata", {})
            print(f"  Title: {metadata.get('title', 'N/A')}")
            print(f"  Source: {metadata.get('source', 'N/A')}")
            print(f"  Content preview: {metadata.get('content', '')[:100]}...")
        else:
            print(f"  ❌ NOT FOUND")
            # Show what vectors exist in this namespace
            stats = index.describe_index_stats()
            ns_stats = stats.get('namespaces', {}).get(namespace, {})
            vector_count = ns_stats.get('vector_count', 0)
            print(f"  Total vectors in namespace: {vector_count}")
    except Exception as e:
        print(f"  ⚠️  Error: {e}")

print("\n" + "=" * 60)
print("Index Statistics:")
stats = index.describe_index_stats()
print(f"Total vectors: {stats.get('total_vector_count', 0)}")
print(f"Namespaces: {list(stats.get('namespaces', {}).keys())}")
for ns, ns_stats in stats.get('namespaces', {}).items():
    print(f"  - {ns}: {ns_stats.get('vector_count', 0)} vectors")
