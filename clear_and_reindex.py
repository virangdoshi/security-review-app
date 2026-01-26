#!/usr/bin/env python3
"""
Clear Pinecone indexes and re-index all documents
"""
import asyncio
import time
from dotenv import load_dotenv
import os
from pinecone import Pinecone

# Load environment
load_dotenv()

async def clear_and_reindex():
    pc = Pinecone(api_key=os.getenv('PINECONE_API_KEY'))
    index = pc.Index('security-knowledge')
    
    print('🧹 Clearing Pinecone Indexes')
    print('=' * 50)
    
    # Show current state
    stats = index.describe_index_stats()
    print(f'📊 Current state: {stats.get("total_vector_count", 0)} total vectors')
    
    for ns_name, ns_stats in stats.get('namespaces', {}).items():
        print(f'   📦 {ns_name}: {ns_stats.get("vector_count", 0)} vectors')
    
    # Clear each namespace
    namespaces_to_clear = ['documents', 'url-fetches', 'confluence-main', 'confluence-sd', 'default']
    
    for namespace in namespaces_to_clear:
        try:
            print(f'\n🗑️  Clearing namespace: {namespace}')
            index.delete(namespace=namespace, delete_all=True)
            print(f'   ✅ Cleared {namespace}')
        except Exception as e:
            print(f'   ⚠️  Error clearing {namespace}: {e}')
    
    # Wait for deletion to propagate
    print('\n⏳ Waiting for deletions to propagate...')
    await asyncio.sleep(3)
    
    # Verify clearing
    print('\n🔍 Verifying clearing...')
    stats_after = index.describe_index_stats()
    print(f'📊 After clearing: {stats_after.get("total_vector_count", 0)} total vectors')
    
    for ns_name, ns_stats in stats_after.get('namespaces', {}).items():
        print(f'   📦 {ns_name}: {ns_stats.get("vector_count", 0)} vectors')
    
    print('\n📝 Indexes cleared successfully!')
    print('\n🔄 Next steps:')
    print('   1. Restart the backend to trigger automatic indexing')
    print('   2. Or manually trigger indexing via API endpoints')
    print('   3. Monitor logs for indexing progress')

if __name__ == "__main__":
    print("⚠️  WARNING: This will delete ALL vectors from Pinecone!")
    print("   Are you sure you want to continue? (y/N)")
    
    response = input().strip().lower()
    if response == 'y':
        asyncio.run(clear_and_reindex())
    else:
        print("❌ Operation cancelled")
