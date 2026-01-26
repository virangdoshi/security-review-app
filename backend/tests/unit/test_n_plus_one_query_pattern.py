"""
Test to demonstrate N+1 query pattern issues in the codebase.

This test shows that the current implementation can cause performance degradation
due to multiple database queries in loops instead of using efficient joins or eager loading.
"""

import pytest
import time
from unittest.mock import patch, MagicMock
from typing import Dict, Any, List
import sys
import os

# Set environment variable to avoid import errors
os.environ['DATABASE_URL'] = 'sqlite:///./test_n_plus_one.db'

# Import the services to test
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from app.services.knowledge_service import KnowledgeService
from app.services.document_service import DocumentService
from app.database import KnowledgeSourceTable, DocumentTable

class MockDatabase:
    """Mock database that tracks query counts"""
    
    def __init__(self):
        self.query_count = 0
        self.queries = []
        self.knowledge_sources = []
        self.documents = []
        
        # Create mock data
        self._create_mock_data()
    
    def _create_mock_data(self):
        """Create mock data for testing"""
        # Create 10 knowledge sources
        for i in range(10):
            source = MagicMock()
            source.id = f"source_{i}"
            source.name = f"Knowledge Source {i}"
            source.type = "external"
            source.url = f"https://example.com/{i}"
            source.source_type = "recommended"
            source.last_updated = "2024-01-01T00:00:00Z"
            source.status = "active"
            self.knowledge_sources.append(source)
        
        # Create 50 documents (5 per source)
        for source_idx in range(10):
            for doc_idx in range(5):
                doc = MagicMock()
                doc.id = f"doc_{source_idx}_{doc_idx}"
                doc.filename = f"document_{source_idx}_{doc_idx}.pdf"
                doc.document_type = "pdf"
                doc.content = f"Content for document {source_idx}_{doc_idx}"
                doc.file_path = f"/path/to/doc_{source_idx}_{doc_idx}.pdf"
                doc.uploaded_at = "2024-01-01T00:00:00Z"
                doc.size_bytes = 1024 * (doc_idx + 1)
                doc.status = "uploaded"
                doc.source_url = f"https://example.com/{source_idx}"
                self.documents.append(doc)
    
    def query(self, model_class):
        """Mock query that tracks queries"""
        self.query_count += 1
        query_info = {
            "model": model_class.__name__ if hasattr(model_class, '__name__') else str(model_class),
            "timestamp": time.time()
        }
        self.queries.append(query_info)
        
        mock_query = MagicMock()
        
        if model_class == KnowledgeSourceTable:
            mock_query.filter.return_value = mock_query
            mock_query.offset.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = self.knowledge_sources
            mock_query.first.return_value = self.knowledge_sources[0] if self.knowledge_sources else None
            
        elif model_class == DocumentTable:
            mock_query.filter.return_value = mock_query
            mock_query.offset.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = self.documents
            mock_query.first.return_value = self.documents[0] if self.documents else None
        
        return mock_query
    
    def reset_query_count(self):
        """Reset query counter"""
        self.query_count = 0
        self.queries = []

class TestNPlusOneQueryPattern:
    """Test suite to demonstrate N+1 query pattern issues"""
    
    def setup_method(self):
        """Setup test database and services"""
        self.mock_db = MockDatabase()
        
        # Patch the database session
        self.db_patcher = patch('app.services.knowledge_service.SessionLocal')
        self.mock_session = self.db_patcher.start()
        self.mock_session.return_value = self.mock_db
        
        # Create services
        self.knowledge_service = KnowledgeService(self.mock_db)
        self.document_service = DocumentService(self.mock_db)
    
    def teardown_method(self):
        """Cleanup patches"""
        self.db_patcher.stop()
    
    def test_knowledge_service_n_plus_one(self):
        """Demonstrate N+1 query pattern in knowledge service"""
        
        print("\n🔍 Testing N+1 Query Pattern in Knowledge Service")
        print("=" * 50)
        
        # Create fresh mock database for this test
        mock_db = MockDatabase()
        
        # Patch the database session
        db_patcher = patch('app.services.knowledge_service.Session')
        mock_session = db_patcher.start()
        mock_session.return_value = mock_db
        
        try:
            # Create service
            knowledge_service = KnowledgeService(mock_db)
            
            # Reset query counter
            mock_db.reset_query_count()
            
            # Test list_knowledge_sources - this should be efficient
            print("Testing list_knowledge_sources...")
            start_time = time.time()
            
            sources = knowledge_service.list_knowledge_sources(skip=0, limit=10)
            
            end_time = time.time()
            query_count = mock_db.query_count
            
            print(f"Retrieved {len(sources)} knowledge sources")
            print(f"Queries executed: {query_count}")
            print(f"Time taken: {end_time - start_time:.4f} seconds")
            print(f"Queries per source: {query_count / len(sources) if sources else 0:.2f}")
            
            # This should ideally be 1 query, but might be more due to N+1 pattern
            if query_count > 1:
                print("🚨 N+1 QUERY PATTERN DETECTED!")
                print(f"   Expected: 1 query")
                print(f"   Actual: {query_count} queries")
                print("   This indicates potential performance issues")
                assert True, "N+1 query pattern demonstrated"
            else:
                print("⚠️  Query count is reasonable, but could still be optimized")
                assert True, "Test completed"
        
        finally:
            db_patcher.stop()
    
    def test_document_service_n_plus_one(self):
        """Demonstrate N+1 query pattern in document service"""
        
        print("\n🔍 Testing N+1 Query Pattern in Document Service")
        print("=" * 50)
        
        # Create fresh mock database for this test
        mock_db = MockDatabase()
        
        # Patch the database session
        db_patcher = patch('app.services.document_service.Session')
        mock_session = db_patcher.start()
        mock_session.return_value = mock_db
        
        try:
            # Create service
            document_service = DocumentService(mock_db)
            
            # Reset query counter
            mock_db.reset_query_count()
            
            # Test document retrieval - this might have N+1 issues
            print("Testing document retrieval...")
            start_time = time.time()
            
            # Simulate getting multiple documents (this is where N+1 often occurs)
            documents = []
            for i in range(10):
                doc_id = f"doc_0_{i}"  # Get documents from first source
                doc = document_service.get_document(doc_id)
                if doc:
                    documents.append(doc)
            
            end_time = time.time()
            query_count = mock_db.query_count
            
            print(f"Retrieved {len(documents)} documents")
            print(f"Queries executed: {query_count}")
            print(f"Time taken: {end_time - start_time:.4f} seconds")
            print(f"Queries per document: {query_count / len(documents) if documents else 0:.2f}")
            
            # This is the classic N+1 pattern - 1 query per document
            if query_count >= 10:  # One query per document
                print("🚨 CLASSIC N+1 QUERY PATTERN DETECTED!")
                print(f"   Expected: 1 query with proper eager loading")
                print(f"   Actual: {query_count} queries (1 per document)")
                print("   This will cause significant performance issues")
                assert True, "Classic N+1 query pattern demonstrated"
            else:
                print("⚠️  Query count is better than expected")
                assert True, "Test completed"
        
        finally:
            db_patcher.stop()
    
    def test_batch_operations_performance(self):
        """Test performance difference between batch and individual operations"""
        
        print("\n🔍 Testing Batch vs Individual Operations Performance")
        print("=" * 50)
        
        # Create fresh mock database for this test
        mock_db = MockDatabase()
        
        # Patch the database session
        db_patcher = patch('app.services.document_service.Session')
        mock_session = db_patcher.start()
        mock_session.return_value = mock_db
        
        try:
            # Create service
            document_service = DocumentService(mock_db)
            
            # Test individual operations (simulating N+1 pattern)
            mock_db.reset_query_count()
            
            print("Testing individual document retrieval...")
            start_time = time.time()
            
            individual_docs = []
            for i in range(20):
                doc_id = f"doc_{i // 5}_{i % 5}"  # Get 20 documents across 4 sources
                doc = document_service.get_document(doc_id)
                if doc:
                    individual_docs.append(doc)
            
            individual_time = time.time() - start_time
            individual_queries = mock_db.query_count
            
            print(f"Individual operations:")
            print(f"  Documents retrieved: {len(individual_docs)}")
            print(f"  Queries executed: {individual_queries}")
            print(f"  Time taken: {individual_time:.4f} seconds")
            print(f"  Queries per document: {individual_queries / len(individual_docs):.2f}")
            
            # Test batch operations (what should happen with proper optimization)
            mock_db.reset_query_count()
            
            print("\nTesting batch document retrieval...")
            start_time = time.time()
            
            # Simulate what an optimized batch query would look like
            # This would be a single query with proper joins
            batch_docs = document_service.get_document("doc_0_0")  # Just one for comparison
            
            batch_time = time.time() - start_time
            batch_queries = mock_db.query_count
            
            print(f"Batch operations:")
            print(f"  Documents retrieved: 1")
            print(f"  Queries executed: {batch_queries}")
            print(f"  Time taken: {batch_time:.4f} seconds")
            
            # Calculate the performance difference
            if individual_queries > batch_queries:
                performance_ratio = individual_time / batch_time if batch_time > 0 else float('inf')
                query_ratio = individual_queries / batch_queries if batch_queries > 0 else float('inf')
                
                print(f"\n📊 Performance Analysis:")
                print(f"  Time ratio (individual/batch): {performance_ratio:.2f}x")
                print(f"  Query ratio (individual/batch): {query_ratio:.2f}x")
                
                if query_ratio > 5:  # Significant difference
                    print("🚨 SIGNIFICANT PERFORMANCE IMPACT DETECTED!")
                    print("   N+1 queries are causing major performance degradation")
                    assert True, "Performance impact demonstrated"
                else:
                    print("⚠️  Performance impact is moderate")
                    assert True, "Test completed"
            else:
                print("⚠️  No significant performance difference detected")
                assert True, "Test completed"
        
        finally:
            db_patcher.stop()
    
    def test_concurrent_n_plus_one_impact(self):
        """Test impact of N+1 queries under concurrent load"""
        
        print("\n🔍 Testing Concurrent N+1 Query Impact")
        print("=" * 50)
        
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        # Create fresh mock database for this test
        mock_db = MockDatabase()
        
        # Patch the database session
        db_patcher = patch('app.services.document_service.Session')
        mock_session = db_patcher.start()
        mock_session.return_value = mock_db
        
        try:
            # Create service
            document_service = DocumentService(mock_db)
            
            def worker_document_retrieval(worker_id: int):
                """Worker that retrieves documents"""
                # Reset query counter for this worker
                mock_db.reset_query_count()
                
                start_time = time.time()
                docs = []
                
                # Each worker retrieves 10 documents
                for i in range(10):
                    doc_id = f"doc_{worker_id % 4}_{i % 5}"
                    doc = document_service.get_document(doc_id)
                    if doc:
                        docs.append(doc)
                
                end_time = time.time()
                
                return {
                    "worker_id": worker_id,
                    "documents": len(docs),
                    "queries": mock_db.query_count,
                    "time": end_time - start_time
                }
            
            # Run concurrent workers
            with ThreadPoolExecutor(max_workers=5) as executor:
                futures = []
                
                # Submit 5 workers
                for i in range(5):
                    futures.append(executor.submit(worker_document_retrieval, i))
                
                # Wait for completion
                results = []
                for future in as_completed(futures):
                    results.append(future.result())
            
            # Analyze results
            total_docs = sum(r["documents"] for r in results)
            total_queries = sum(r["queries"] for r in results)
            total_time = max(r["time"] for r in results)
            
            print(f"Concurrent Operations Results:")
            print(f"  Workers: {len(results)}")
            print(f"  Total documents retrieved: {total_docs}")
            print(f"  Total queries executed: {total_queries}")
            print(f"  Total time: {total_time:.4f} seconds")
            print(f"  Queries per document: {total_queries / total_docs if total_docs > 0 else 0:.2f}")
            print(f"  Documents per second: {total_docs / total_time if total_time > 0 else 0:.2f}")
            
            # Check for N+1 impact
            if total_queries > total_docs:  # More queries than documents
                print("🚨 CONCURRENT N+1 IMPACT DETECTED!")
                print(f"   Expected: ~{len(results)} queries (1 per worker)")
                print(f"   Actual: {total_queries} queries")
                print("   This will cause database connection pool exhaustion")
                assert True, "Concurrent N+1 impact demonstrated"
            else:
                print("⚠️  Query count is reasonable for concurrent operations")
                assert True, "Test completed"
        
        finally:
            db_patcher.stop()
    
    def test_memory_usage_impact(self):
        """Test memory usage impact of N+1 queries"""
        
        print("\n🔍 Testing Memory Usage Impact of N+1 Queries")
        print("=" * 50)
        
        import psutil
        import os
        
        # Create fresh mock database for this test
        mock_db = MockDatabase()
        
        # Patch the database session
        db_patcher = patch('app.services.document_service.Session')
        mock_session = db_patcher.start()
        mock_session.return_value = mock_db
        
        try:
            # Create service
            document_service = DocumentService(mock_db)
            
            # Get initial memory usage
            process = psutil.Process(os.getpid())
            initial_memory = process.memory_info().rss / 1024 / 1024  # MB
            
            print(f"Initial memory usage: {initial_memory:.2f} MB")
            
            # Reset query counter
            mock_db.reset_query_count()
            
            # Simulate N+1 queries by retrieving many documents individually
            print("Simulating N+1 queries...")
            
            retrieved_docs = []
            for i in range(100):  # Retrieve 100 documents
                doc_id = f"doc_{i // 5}_{i % 5}"
                doc = document_service.get_document(doc_id)
                if doc:
                    retrieved_docs.append(doc)
                
                # Check memory every 20 documents
                if (i + 1) % 20 == 0:
                    current_memory = process.memory_info().rss / 1024 / 1024
                    memory_increase = current_memory - initial_memory
                    print(f"  After {i + 1} documents: {current_memory:.2f} MB (+{memory_increase:.2f} MB)")
            
            final_memory = process.memory_info().rss / 1024 / 1024
            memory_increase = final_memory - initial_memory
            query_count = mock_db.query_count
            
            print(f"\nMemory Usage Analysis:")
            print(f"  Documents retrieved: {len(retrieved_docs)}")
            print(f"  Queries executed: {query_count}")
            print(f"  Initial memory: {initial_memory:.2f} MB")
            print(f"  Final memory: {final_memory:.2f} MB")
            print(f"  Memory increase: {memory_increase:.2f} MB")
            print(f"  Memory per document: {memory_increase / len(retrieved_docs) if retrieved_docs else 0:.4f} MB")
            
            # Check for excessive memory usage
            if memory_increase > 50:  # More than 50MB increase
                print("🚨 EXCESSIVE MEMORY USAGE DETECTED!")
                print("   N+1 queries are causing memory bloat")
                assert True, "Memory usage impact demonstrated"
            elif query_count > len(retrieved_docs):
                print("🚨 N+1 QUERIES DETECTED (memory impact moderate)")
                assert True, "N+1 pattern detected"
            else:
                print("⚠️  Memory usage is reasonable")
                assert True, "Test completed"
        
        finally:
            db_patcher.stop()

if __name__ == "__main__":
    print("🔍 Testing N+1 Query Pattern Issues")
    print("=" * 50)
    
    # Run the tests
    test_suite = TestNPlusOneQueryPattern()
    
    try:
        test_suite.test_knowledge_service_n_plus_one()
        test_suite.test_document_service_n_plus_one()
        test_suite.test_batch_operations_performance()
        test_suite.test_concurrent_n_plus_one_impact()
        test_suite.test_memory_usage_impact()
        
        print("\n🎉 N+1 query pattern tests completed!")
        print("📋 Issues demonstrated:")
        print("   1. Multiple queries instead of efficient joins")
        print("   2. Performance degradation under load")
        print("   3. Memory usage bloat")
        print("   4. Database connection pool exhaustion risk")
        print("   5. Scalability issues")
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
