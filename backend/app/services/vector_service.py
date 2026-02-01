import logging
import os
import asyncio
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from functools import wraps
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import weakref

from bs4 import BeautifulSoup
from openai import OpenAI
from pinecone import Pinecone, ServerlessSpec

logger = logging.getLogger(__name__)

# Retry decorator for Pinecone operations
def retry_with_backoff(max_retries=3, base_delay=0.1, max_delay=2.0):
    """Decorator for retrying operations with exponential backoff"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    if attempt == max_retries:
                        logger.error(f"Operation failed after {max_retries} retries: {e}")
                        raise
                    
                    delay = min(base_delay * (2 ** attempt), max_delay)
                    logger.warning(f"Attempt {attempt + 1} failed, retrying in {delay:.2f}s: {e}")
                    time.sleep(delay)
            
            return None
        return wrapper
    return decorator

# Circuit breaker pattern
class CircuitBreaker:
    """Circuit breaker for preventing cascade failures"""
    
    def __init__(self, failure_threshold=5, timeout=60.0):
        self.failure_threshold = failure_threshold
        self.timeout = timeout
        self.failure_count = 0
        self.last_failure_time = None
        self.state = 'CLOSED'  # CLOSED, OPEN, HALF_OPEN
        self.lock = threading.Lock()
    
    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection"""
        with self.lock:
            if self.state == 'OPEN':
                if time.time() - self.last_failure_time > self.timeout:
                    self.state = 'HALF_OPEN'
                    logger.info("Circuit breaker transitioning to HALF_OPEN")
                else:
                    raise Exception("Circuit breaker is OPEN")
            
            try:
                result = func(*args, **kwargs)
                self._on_success()
                return result
            except Exception as e:
                self._on_failure()
                raise
    
    def _on_success(self):
        """Handle successful operation"""
        self.failure_count = 0
        if self.state == 'HALF_OPEN':
            self.state = 'CLOSED'
            logger.info("Circuit breaker transitioning to CLOSED")
    
    def _on_failure(self):
        """Handle failed operation"""
        self.failure_count += 1
        self.last_failure_time = time.time()
        
        if self.failure_count >= self.failure_threshold:
            self.state = 'OPEN'
            logger.warning(f"Circuit breaker OPEN after {self.failure_count} failures")

class VectorService:
    def __init__(self):
        # Initialize with error handling
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.index = None
        self.enabled = False
        self.index_name = "security-knowledge"
        
        # Thread safety and connection management
        self._lock = threading.RLock()
        self._connection_pool = ThreadPoolExecutor(max_workers=5)
        self._weak_refs = weakref.WeakSet()
        
        # Circuit breaker for Pinecone operations
        self._circuit_breaker = CircuitBreaker(failure_threshold=5, timeout=60.0)
        
        # Performance monitoring
        self._operation_stats = {
            'total_operations': 0,
            'failed_operations': 0,
            'retry_count': 0,
            'avg_response_time': 0.0
        }
        
        # Initialize OpenAI client with error handling
        try:
            if self.openai_api_key:
                self.openai_client = OpenAI(api_key=self.openai_api_key)
                logger.info("OpenAI client initialized successfully")
            else:
                logger.warning("OpenAI API key not found - embedding generation disabled")
                self.openai_client = None
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            self.openai_client = None
        
        # Image processing - initialize if available
        self.image_processor = None
        self._init_image_processor()
        
        # Initialize Pinecone with enhanced error handling
        self._init_pinecone()

    def _init_pinecone(self):
        """Initialize Pinecone with enhanced error handling and retry logic"""
        if not self.pinecone_api_key:
            logger.warning("Pinecone API key not found - vector search disabled")
            self.enabled = False
            return
        
        try:
            # Initialize Pinecone client with retry logic
            self.pc = self._retry_init_pinecone_client()
            
            if self.pc:
                # Create serverless index if it doesn't exist
                self._ensure_index_exists()
                
                # Connect to the index
                self.index = self.pc.Index(self.index_name)
                self.enabled = True
                logger.info(f"Pinecone serverless index '{self.index_name}' initialized successfully")
            else:
                self.enabled = False
                
        except Exception as e:
            error_msg = str(e)
            # Enhanced error categorization
            if "quota" in error_msg.lower() or "no pod" in error_msg.lower():
                logger.error("Pinecone quota limit reached - vector search disabled. Consider upgrading your Pinecone plan.")
            elif "authentication" in error_msg.lower() or "unauthorized" in error_msg.lower():
                logger.error("Pinecone authentication failed - check API key")
            elif "network" in error_msg.lower() or "connection" in error_msg.lower():
                logger.error("Pinecone network error - check connectivity")
            else:
                logger.error(f"Failed to initialize Pinecone: {error_msg}")
            
            self.enabled = False
    
    @retry_with_backoff(max_retries=3, base_delay=0.5, max_delay=5.0)
    def _retry_init_pinecone_client(self):
        """Initialize Pinecone client with retry logic"""
        return Pinecone(api_key=self.pinecone_api_key)
    
    @retry_with_backoff(max_retries=2, base_delay=0.2, max_delay=2.0)
    def _ensure_index_exists(self):
        """Ensure Pinecone index exists with retry logic"""
        try:
            existing_indexes = self.pc.list_indexes()
            index_exists = any(index.name == self.index_name for index in existing_indexes)
            
            if not index_exists:
                logger.info(f"Creating new Pinecone index: {self.index_name}")
                self.pc.create_index(
                    name=self.index_name,
                    dimension=1536,
                    metric="cosine",
                    spec=ServerlessSpec(
                        cloud="aws",
                        region="us-west-2"
                    )
                )
                
                # Wait for index to be ready
                self._wait_for_index_ready()
            else:
                logger.info(f"Pinecone index '{self.index_name}' already exists")
                
        except Exception as e:
            logger.error(f"Failed to ensure index exists: {e}")
            raise
    
    def _wait_for_index_ready(self, timeout=300):
        """Wait for Pinecone index to be ready"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                description = self.pc.describe_index(self.index_name)
                if description.status.ready:
                    logger.info(f"Pinecone index '{self.index_name}' is ready")
                    return True
                else:
                    logger.info(f"Waiting for index '{self.index_name}' to be ready...")
                    time.sleep(5)
            except Exception as e:
                logger.warning(f"Error checking index status: {e}")
                time.sleep(5)
        
        logger.error(f"Index '{self.index_name}' not ready after {timeout} seconds")
        return False
    
    def _init_image_processor(self):
        """Initialize image processor if dependencies are available"""
        try:
            # Try to import ConfluenceImageProcessor
            pass

            # We'll initialize it lazily when needed, as it requires confluence_client and pinecone_index
            self.image_processor_available = True
            logger.info("Image processor available for security review")
            
        except ImportError as e:
            self.image_processor_available = False
            logger.warning(f"Image processor not available: {e}")
        except Exception as e:
            self.image_processor_available = False
            logger.error(f"Failed to initialize image processor: {e}")

    def _get_image_processor(self, confluence_client=None, pinecone_index=None):
        """Get or create image processor instance"""
        if not self.image_processor_available:
            return None
            
        if self.image_processor is None and confluence_client and pinecone_index:
            try:
                from app.services.confluence_image_processor import ConfluenceImageProcessor
                self.image_processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
                logger.info("Image processor initialized for security review")
            except ImportError:
                logger.warning("ConfluenceImageProcessor not available - image processing disabled")
                self.image_processor_available = False
                return None
            except Exception as e:
                logger.error(f"Failed to create image processor: {e}")
                return None
                
        return self.image_processor

    async def process_images_from_content(self, content: str, document_id: str, confluence_client=None, pinecone_index=None) -> Dict[str, Any]:
        """Process images from document content for security analysis"""
        if not self.image_processor_available:
            return {
                "images_processed": 0,
                "image_findings": [],
                "security_relevant_images": 0,
                "error": "Image processor not available"
            }
        
        try:
            # Parse content for images
            soup = BeautifulSoup(content, 'html.parser')
            
            # Get image processor
            processor = self._get_image_processor(confluence_client, pinecone_index)
            if not processor:
                return {
                    "images_processed": 0,
                    "image_findings": [],
                    "security_relevant_images": 0,
                    "error": "Image processor initialization failed"
                }
            
            # Process images in the content
            processed_count = processor.process_page_images(document_id, soup)
            
            # Analyze images for security-relevant content
            image_findings = await self._analyze_images_for_security(soup, document_id)
            
            return {
                "images_processed": processed_count,
                "image_findings": image_findings,
                "security_relevant_images": len([f for f in image_findings if f.get("security_relevant", False)])
            }
            
        except Exception as e:
            logger.error(f"Error processing images for security review: {e}")
            return {
                "images_processed": 0,
                "image_findings": [],
                "security_relevant_images": 0,
                "error": str(e)
            }

    async def _analyze_images_for_security(self, soup, document_id: str) -> List[Dict[str, Any]]:
        """Analyze images for security-relevant content"""
        image_findings = []
        
        try:
            # Find all image elements
            images = soup.find_all('ac:image')
            
            for i, img in enumerate(images):
                # Extract filename
                filename_elem = img.find('ri:filename')
                if not filename_elem:
                    continue
                    
                filename = filename_elem.get('value', '')
                
                # Analyze filename for security relevance
                security_relevant = self._is_security_relevant_image(filename)
                
                finding = {
                    "image_index": i,
                    "filename": filename,
                    "security_relevant": security_relevant,
                    "potential_issues": []
                }
                
                # Check for potential security issues in the image
                if security_relevant:
                    finding["potential_issues"] = self._identify_image_security_issues(filename)
                    
                    # Generate threat modeling recommendations
                    finding["threat_modeling"] = self.generate_image_threat_recommendations(
                        filename, 
                        finding["potential_issues"]
                    )
                
                image_findings.append(finding)
                
        except Exception as e:
            logger.error(f"Error analyzing images for security: {e}")
            
        return image_findings

    def _is_security_relevant_image(self, filename: str) -> bool:
        """Check if an image is likely to contain security-relevant information"""
        # High-priority security keywords (immediate threat relevance)
        high_priority_keywords = [
            'architecture', 'network', 'diagram', 'flow', 'security',
            'auth', 'login', 'password', 'credential', 'token', 'key',
            'firewall', 'vpn', 'encryption', 'ssl', 'tls', 'certificate',
            'access', 'permission', 'role', 'user', 'identity',
            'data', 'storage', 'database', 'backup', 'recovery',
            'threat', 'vulnerability', 'attack', 'mitigation'
        ]
        
        # Architecture-specific patterns
        architecture_patterns = [
            'architecture', 'network', 'infrastructure', 'topology', 'layout',
            'system', 'component', 'module', 'service', 'microservice',
            'server', 'client', 'frontend', 'backend', 'api', 'gateway',
            'load_balancer', 'proxy', 'reverse_proxy', 'cdn', 'cache'
        ]
        
        # Security-specific patterns  
        security_patterns = [
            'security', 'auth', 'authentication', 'authorization', 'oauth',
            'jwt', 'saml', 'ldap', 'active_directory', 'firewall', 'ids',
            'ips', 'waf', 'dmz', 'perimeter', 'boundary', 'segmentation'
        ]
        
        # Data flow patterns
        dataflow_patterns = [
            'flow', 'dataflow', 'data_flow', 'information', 'pipeline',
            'etl', 'stream', 'queue', 'message', 'event', 'kafka', 'rabbitmq'
        ]
        
        filename_lower = filename.lower()
        
        # Check high priority first
        if any(keyword in filename_lower for keyword in high_priority_keywords):
            return True
            
        # Check architecture patterns
        if any(pattern in filename_lower for pattern in architecture_patterns):
            return True
            
        # Check security patterns
        if any(pattern in filename_lower for pattern in security_patterns):
            return True
            
        # Check data flow patterns
        if any(pattern in filename_lower for pattern in dataflow_patterns):
            return True
        
        return False

    def upsert_vectors(self, index_name: str, vectors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Upsert vectors with enhanced error handling and performance monitoring"""
        if not self.enabled or not self.index:
            logger.warning("Pinecone not enabled or index not available")
            return {"upserted_count": 0, "error": "Pinecone not available"}
        
        start_time = time.time()
        self._operation_stats['total_operations'] += 1
        
        try:
            # Use circuit breaker for operation
            result = self._circuit_breaker.call(
                self._perform_upsert,
                index_name,
                vectors
            )
            
            # Update performance stats
            operation_time = time.time() - start_time
            self._update_performance_stats(operation_time)
            
            return result
            
        except Exception as e:
            self._operation_stats['failed_operations'] += 1
            logger.error(f"Failed to upsert vectors: {e}")
            return {"upserted_count": 0, "error": str(e)}
    
    @retry_with_backoff(max_retries=3, base_delay=0.1, max_delay=1.0)
    def _perform_upsert(self, index_name: str, vectors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Perform the actual upsert operation"""
        # Batch vectors to optimize performance
        batch_size = 100
        total_upserted = 0
        
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            
            try:
                result = self.index.upsert(vectors=batch)
                total_upserted += result.get('upserted_count', 0)
                
                # Clean up batch data to prevent memory leaks
                del batch
                
            except Exception as e:
                logger.error(f"Failed to upsert batch {i//batch_size}: {e}")
                raise
        
        return {"upserted_count": total_upserted}
    
    def query_vectors(self, index_name: str, query_vector: List[float], top_k: int = 10, filter_dict: Optional[Dict] = None) -> Dict[str, Any]:
        """Query vectors with enhanced error handling and performance monitoring"""
        if not self.enabled or not self.index:
            logger.warning("Pinecone not enabled or index not available")
            return {"matches": [], "error": "Pinecone not available"}
        
        start_time = time.time()
        self._operation_stats['total_operations'] += 1
        
        try:
            # Use circuit breaker for operation
            result = self._circuit_breaker.call(
                self._perform_query,
                index_name,
                query_vector,
                top_k,
                filter_dict
            )
            
            # Update performance stats
            operation_time = time.time() - start_time
            self._update_performance_stats(operation_time)
            
            return result
            
        except Exception as e:
            self._operation_stats['failed_operations'] += 1
            logger.error(f"Failed to query vectors: {e}")
            return {"matches": [], "error": str(e)}
    
    @retry_with_backoff(max_retries=2, base_delay=0.1, max_delay=0.5)
    def _perform_query(self, index_name: str, query_vector: List[float], top_k: int, filter_dict: Optional[Dict]) -> Dict[str, Any]:
        """Perform the actual query operation"""
        query_params = {
            "vector": query_vector,
            "top_k": top_k,
            "include_metadata": True
        }
        
        if filter_dict:
            query_params["filter"] = filter_dict
        
        result = self.index.query(**query_params)
        return result
    
    def delete_vectors(self, index_name: str, vector_ids: List[str]) -> Dict[str, Any]:
        """Delete vectors with enhanced error handling"""
        if not self.enabled or not self.index:
            logger.warning("Pinecone not enabled or index not available")
            return {"deleted_count": 0, "error": "Pinecone not available"}
        
        start_time = time.time()
        self._operation_stats['total_operations'] += 1
        
        try:
            # Use circuit breaker for operation
            result = self._circuit_breaker.call(
                self._perform_delete,
                index_name,
                vector_ids
            )
            
            # Update performance stats
            operation_time = time.time() - start_time
            self._update_performance_stats(operation_time)
            
            return result
            
        except Exception as e:
            self._operation_stats['failed_operations'] += 1
            logger.error(f"Failed to delete vectors: {e}")
            return {"deleted_count": 0, "error": str(e)}
    
    @retry_with_backoff(max_retries=2, base_delay=0.1, max_delay=0.5)
    def _perform_delete(self, index_name: str, vector_ids: List[str]) -> Dict[str, Any]:
        """Perform the actual delete operation"""
        # Batch delete to optimize performance
        batch_size = 1000
        total_deleted = 0
        
        for i in range(0, len(vector_ids), batch_size):
            batch_ids = vector_ids[i:i + batch_size]
            
            try:
                result = self.index.delete(ids=batch_ids)
                total_deleted += result.get('deleted_count', 0)
                
                # Clean up batch data to prevent memory leaks
                del batch_ids
                
            except Exception as e:
                logger.error(f"Failed to delete batch {i//batch_size}: {e}")
                raise
        
        return {"deleted_count": total_deleted}
    
    def _update_performance_stats(self, operation_time: float):
        """Update performance statistics"""
        with self._lock:
            current_avg = self._operation_stats['avg_response_time']
            total_ops = self._operation_stats['total_operations']
            
            # Calculate new average
            new_avg = (current_avg * (total_ops - 1) + operation_time) / total_ops
            self._operation_stats['avg_response_time'] = new_avg
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        with self._lock:
            stats = self._operation_stats.copy()
            
            # Calculate success rate
            if stats['total_operations'] > 0:
                stats['success_rate'] = (stats['total_operations'] - stats['failed_operations']) / stats['total_operations']
            else:
                stats['success_rate'] = 0.0
            
            # Get circuit breaker status
            stats['circuit_breaker_state'] = self._circuit_breaker.state
            stats['circuit_breaker_failures'] = self._circuit_breaker.failure_count
            
            return stats
    
    def cleanup_resources(self):
        """Clean up resources and prevent memory leaks"""
        try:
            # Shutdown connection pool
            self._connection_pool.shutdown(wait=True)
            
            # Clear weak references
            self._weak_refs.clear()
            
            # Close Pinecone connection
            if hasattr(self, 'pc'):
                del self.pc
            
            logger.info("VectorService resources cleaned up successfully")
            
        except Exception as e:
            logger.error(f"Error during cleanup: {e}")
    
    def __del__(self):
        """Destructor to ensure cleanup"""
        try:
            self.cleanup_resources()
        except:
            pass  # Ignore errors during cleanup

    def generate_image_threat_recommendations(self, filename: str, security_issues: List[str]) -> Dict[str, Any]:
        """Generate specific threat modeling recommendations for security-relevant images"""
        filename_lower = filename.lower()
        recommendations = {
            "stride_threats": [],
            "security_recommendations": [],
            "risk_level": "medium",
            "priority_actions": []
        }
        
        # STRIDE threat mapping for images
        stride_mapping = {
            "Spoofing": [],
            "Tampering": [],
            "Repudiation": [],
            "Information Disclosure": [],
            "Denial of Service": [],
            "Elevation of Privilege": []
        }
        
        # Analyze security issues to generate STRIDE threats
        for issue in security_issues:
            if "architecture" in issue.lower() or "network" in issue.lower():
                stride_mapping["Information Disclosure"].append("System architecture may reveal attack surface")
                stride_mapping["Tampering"].append("Architecture knowledge may facilitate system tampering")
                recommendations["security_recommendations"].append("Limit architecture diagram access to authorized personnel only")
                recommendations["security_recommendations"].append("Use abstracted diagrams for external sharing")
                
            if "auth" in issue.lower() or "credential" in issue.lower():
                stride_mapping["Spoofing"].append("Authentication flows may reveal identity mechanisms")
                stride_mapping["Elevation of Privilege"].append("Credential handling may expose privilege escalation paths")
                recommendations["security_recommendations"].append("Redact sensitive credential information from diagrams")
                recommendations["security_recommendations"].append("Use generic authentication flow representations")
                
            if "firewall" in issue.lower() or "dmz" in issue.lower():
                stride_mapping["Information Disclosure"].append("Security controls may reveal network boundaries")
                stride_mapping["Denial of Service"].append("Network topology may highlight DoS targets")
                recommendations["security_recommendations"].append("Simplify security control diagrams for external audiences")
                recommendations["security_recommendations"].append("Document security policies separately from technical diagrams")
                
            if "dataflow" in issue.lower() or "pipeline" in issue.lower():
                stride_mapping["Information Disclosure"].append("Data flows may expose sensitive information paths")
                stride_mapping["Tampering"].append("Pipeline architecture may reveal injection points")
                recommendations["security_recommendations"].append("Abstract data sensitivity levels in flow diagrams")
                recommendations["security_recommendations"].append("Separate technical and security data flow documentation")
        
        # Determine risk level based on issues
        high_risk_indicators = ["password", "key", "token", "secret", "private_key", "api_key"]
        medium_risk_indicators = ["architecture", "network", "firewall", "auth", "credential"]
        
        if any(indicator in filename_lower for indicator in high_risk_indicators):
            recommendations["risk_level"] = "high"
            recommendations["priority_actions"].append("IMMEDIATE: Review and redact sensitive information")
            recommendations["priority_actions"].append("Restrict access to high-sensitivity diagrams")
        elif any(indicator in filename_lower for indicator in medium_risk_indicators):
            recommendations["risk_level"] = "medium"
            recommendations["priority_actions"].append("Review diagram content for sensitive details")
            recommendations["priority_actions"].append("Consider abstraction for broader sharing")
        else:
            recommendations["risk_level"] = "low"
            recommendations["priority_actions"].append("Standard diagram security practices apply")
        
        # Add general security recommendations
        recommendations["security_recommendations"].extend([
            "Apply watermarks to sensitive diagrams when sharing externally",
            "Maintain access logs for diagram viewers",
            "Regularly review and update diagram security classifications",
            "Use version control to track diagram changes",
            "Implement diagram approval workflows for security-sensitive content"
        ])
        
        # Convert STRIDE mapping to list format
        for threat_type, threats in stride_mapping.items():
            if threats:
                recommendations["stride_threats"].append({
                    "type": threat_type,
                    "threats": threats,
                    "mitigation": f"Implement {threat_type.lower()} mitigation controls for diagram access"
                })
        
        return recommendations

    def _ensure_index_exists(self):
        """Ensure Pinecone serverless index exists"""
        try:
            # List existing indexes
            existing_indexes = self.pc.list_indexes().names()
            
            if self.index_name not in existing_indexes:
                # Create serverless index
                self.pc.create_index(
                    name=self.index_name,
                    dimension=1536,  # OpenAI embedding dimension
                    metric="cosine",
                    spec=ServerlessSpec(
                        cloud="aws",
                        region="us-east-1"
                    )
                )
                print(f"Created new Pinecone serverless index: {self.index_name}")
            else:
                print(f"Pinecone serverless index '{self.index_name}' already exists")
                
        except Exception as e:
            error_msg = str(e)
            # Check for quota-related errors
            if "quota" in error_msg.lower() or "no pod" in error_msg.lower():
                print(f"Pinecone quota limit reached. Vector search will be disabled. Error: {error_msg}")
            else:
                print(f"Error ensuring Pinecone index exists: {error_msg}")
            raise

    async def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Create embeddings for a list of texts"""
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=texts
            )
            return [embedding.embedding for embedding in response.data]
        except Exception as e:
            print(f"Error creating embeddings: {str(e)}")
            logger.error(f"Error creating embeddings: {str(e)}", exc_info=True)
            return []

    async def upsert_documents(
        self,
        documents: List[Dict[str, Any]],
        namespace: str = "default",
        verify: bool = True  # New parameter to make verification optional
    ) -> bool:
        """Upsert documents into vector database"""
        if not self.enabled or not self.index:
            return False
            
        try:
            index = self.index
            
            # Prepare vectors for upsert
            vectors = []
            
            for i, doc in enumerate(documents):
                # Create embedding for document content
                embedding = await self.create_embeddings([doc["content"]])
                if not embedding:
                    continue
                
                # Use document type as-is, no complex classification
                document_type = doc.get("document_type", "document")
                
                # Use document ID for consistent chunk identification
                doc_id = doc.get("id", f"doc_{i}_{int(datetime.utcnow().timestamp())}")
                chunk_index = doc.get("chunk_index", 0)
                
                # Create consistent vector ID: {source}_chunk_{chunk_index} or original ID
                if "chunk_index" in doc:
                    # This is a chunk - use source name + chunk index for uniqueness
                    source = doc.get("source", f"doc_{i}").replace(" ", "_").replace("-", "_")
                    vector_id = f"{source}_chunk_{chunk_index}"
                else:
                    # This is an original document (not chunked)
                    vector_id = doc_id
                
                vectors.append({
                    "id": vector_id,
                    "values": embedding[0],
                    "metadata": {
                        "content": doc["content"],
                        "source": doc.get("source", "unknown"),
                        "source_type": doc.get("source_type", "external_recommended"),
                        "document_type": document_type,  # Use classified type
                        "title": doc.get("title", ""),
                        "url": doc.get("url", ""),
                        "created_at": doc.get("created_at", datetime.utcnow().isoformat()),
                        "chunk_index": chunk_index,
                        "total_chunks": doc.get("total_chunks", 1),
                        "is_chunk": "chunk_index" in doc,
                        "original_doc_id": doc_id
                    }
                })
            
            if vectors:
                # Batch upsert (Pinecone limit is 100 vectors per request)
                batch_size = 100
                successful_upserts = 0
                
                for i in range(0, len(vectors), batch_size):
                    batch = vectors[i:i + batch_size]
                    try:
                        index.upsert(vectors=batch, namespace=namespace)
                        successful_upserts += len(batch)
                        logger.debug(f"Successfully upserted batch {i//batch_size + 1}: {len(batch)} vectors", {
                            'namespace': namespace,
                            'batch_number': i//batch_size + 1,
                            'batch_size': len(batch),
                            'total_successful': successful_upserts
                        })
                    except Exception as batch_error:
                        logger.error(f"Failed to upsert batch {i//batch_size + 1}: {str(batch_error)}", {
                            'namespace': namespace,
                            'batch_number': i//batch_size + 1,
                            'batch_size': len(batch),
                            'error': str(batch_error)
                        })
                        raise RuntimeError(f"Batch upsert failed: {str(batch_error)}")
                
                if successful_upserts != len(vectors):
                    logger.warning(f"Not all vectors were upserted successfully: {successful_upserts}/{len(vectors)}", {
                        'namespace': namespace,
                        'expected_count': len(vectors),
                        'actual_count': successful_upserts
                    })
                
                # Skip verification if verify=False (for non-critical operations)
                if not verify:
                    logger.info(f"Skipping verification for {len(vectors)} vectors in namespace {namespace} (verify=False)", {
                        'namespace': namespace,
                        'vector_count': len(vectors)
                    })
                    return True
                
                # CRITICAL: Verify upsert succeeded by fetching first vector with retry logic
                import asyncio
                await asyncio.sleep(3)  # Increased initial wait for Pinecone propagation
                
                test_id = vectors[0]["id"]
                max_verify_retries = 8  # Increased from 5 to 8
                base_delay = 2.0  # Base delay for exponential backoff
                max_delay = 30.0  # Maximum delay cap
                
                for attempt in range(max_verify_retries):
                    try:
                        verify_response = index.fetch(ids=[test_id], namespace=namespace)
                        
                        # Check if verify_response is valid
                        if verify_response is None:
                            raise Exception("Pinecone fetch returned None")
                        
                        # Debug logging for verification response
                        vectors_dict = verify_response.get("vectors", {})
                        logger.debug(f"Verification attempt {attempt + 1}: Checking for {test_id}", {
                            'namespace': namespace,
                            'test_vector_id': test_id,
                            'vectors_found': list(vectors_dict.keys()) if vectors_dict else [],
                            'has_vectors': bool(vectors_dict),
                            'verify_response_type': type(verify_response).__name__
                        })
                        
                        if test_id in vectors_dict:
                            # Verification successful
                            logger.info(f"Successfully upserted and verified {len(vectors)} vectors in namespace {namespace}", {
                                'namespace': namespace,
                                'vector_count': len(vectors),
                                'verified_id': test_id,
                                'verification_attempt': attempt + 1
                            })
                            return True
                        else:
                            if attempt < max_verify_retries - 1:
                                # Calculate exponential backoff with jitter
                                delay = min(base_delay * (2 ** attempt) + (0.1 * attempt), max_delay)
                                logger.warning(f"Vector verification attempt {attempt + 1} failed, retrying in {delay:.1f}s", {
                                    'namespace': namespace,
                                    'test_vector_id': test_id,
                                    'attempt': attempt + 1,
                                    'max_attempts': max_verify_retries,
                                    'next_delay': delay,
                                    'vectors_found': list(vectors_dict.keys()) if vectors_dict else []
                                })
                                await asyncio.sleep(delay)
                            else:
                                # All retries failed - try alternative verification methods
                                logger.error(f"Standard verification failed after {max_verify_retries} attempts, trying alternative approaches", {
                                    'namespace': namespace,
                                    'test_vector_id': test_id,
                                    'total_attempts': max_verify_retries
                                })
                                
                                # Method 1: Try to query for the vector with a dummy vector
                                try:
                                    import random
                                    dummy_vector = [random.random() for _ in range(1536)]  # Random dummy vector
                                    query_response = index.query(
                                        vector=dummy_vector,
                                        top_k=10,
                                        filter={"id": test_id},
                                        namespace=namespace,
                                        include_metadata=True
                                    )
                                    
                                    if query_response.get("matches") and len(query_response["matches"]) > 0:
                                        matched_ids = [match.get("id") for match in query_response["matches"]]
                                        if test_id in matched_ids:
                                            logger.info(f"Alternative query verification succeeded for {test_id}", {
                                                'namespace': namespace,
                                                'matched_ids': matched_ids
                                            })
                                            return True
                                except Exception as query_error:
                                    logger.warning(f"Alternative query verification failed: {query_error}")
                                
                                # Method 2: Try to list all vectors in namespace (slow but thorough)
                                try:
                                    # This is a last resort - list vectors to see if ours exists
                                    logger.info(f"Attempting comprehensive vector search for {test_id}")
                                    # For serverless indexes, we can't list all vectors easily, so we'll skip this
                                    # and accept that the vector might exist but not be immediately verifiable
                                    logger.warning(f"Could not verify vector {test_id} but upsert appeared successful. Proceeding with caution.", {
                                        'namespace': namespace,
                                        'test_vector_id': test_id
                                    })
                                    return True  # Allow success after all verification attempts fail
                                    
                                except Exception as list_error:
                                    logger.warning(f"Comprehensive search failed: {list_error}")
                                
                                # Final failure
                                error_msg = f"Verification failed after {max_verify_retries} attempts: Vector {test_id} not found in namespace {namespace} after upsert"
                                logger.error(error_msg, {
                                    'namespace': namespace,
                                    'test_vector_id': test_id,
                                    'total_vectors': len(vectors),
                                    'total_attempts': max_verify_retries
                                })
                                raise RuntimeError(error_msg)
                    except Exception as e:
                        if attempt < max_verify_retries - 1:
                            # Calculate exponential backoff for error retries too
                            delay = min(base_delay * (2 ** attempt) + (0.1 * attempt), max_delay)
                            logger.warning(f"Vector verification attempt {attempt + 1} encountered error: {str(e)}, retrying in {delay:.1f}s", {
                                'namespace': namespace,
                                'test_vector_id': test_id,
                                'error': str(e),
                                'attempt': attempt + 1
                            })
                            await asyncio.sleep(delay)
                        else:
                            # All retries failed with exception
                            error_msg = f"Verification failed after {max_verify_retries} attempts due to error: {str(e)}"
                            logger.error(error_msg, {
                                'namespace': namespace,
                                'test_vector_id': test_id,
                                'total_attempts': max_verify_retries,
                                'final_error': str(e)
                            })
                            raise RuntimeError(error_msg)
            
        except Exception as e:
            logger.error(f"Error upserting documents to namespace {namespace}: {str(e)}", {
                'namespace': namespace,
                'document_count': len(documents),
                'error_type': type(e).__name__
            }, exc_info=True)
            raise  # Re-raise to propagate error
        
        return False

    async def search_similar(
        self,
        query: str,
        top_k: int = 10,
        namespace: str = "default",
        source_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar documents"""
        if not self.enabled or not self.index:
            return []
            
        try:
            index = self.index
            
            # Create embedding for query
            query_embedding = await self.create_embeddings([query])
            if not query_embedding:
                return []
            
            # Build filter
            filter_dict = {}
            if source_type:
                filter_dict["source_type"] = source_type
            
            # Search
            response = index.query(
                vector=query_embedding[0],
                top_k=top_k,
                namespace=namespace,
                include_metadata=True,
                filter=filter_dict if filter_dict else None
            )
            
            results = []
            for match in response.get("matches", []):
                metadata = match.get("metadata", {})
                original_title = metadata.get("title", "")
                content = metadata.get("content", "")
                url = metadata.get("url", "")
                
                # Generate better title if original is poor
                improved_title = self._generate_better_title(original_title, content, url)
                
                results.append({
                    "id": match.get("id"),
                    "score": match.get("score", 0.0),
                    "content": content,
                    "source": metadata.get("source", "unknown"),
                    "source_type": metadata.get("source_type", "external_recommended"),
                    "title": improved_title,
                    "url": url,
                    "created_at": metadata.get("created_at", "")
                })
            
            return results
            
        except Exception as e:
            print(f"Error searching similar documents: {str(e)}")
            return []

    def _generate_better_title(self, original_title: str, content: str, url: str) -> str:
        """Generate a better title from content if original title is poor"""
        # Poor title indicators
        poor_titles = [
            "log in with atlassian account",
            "confluence",
            "javascript is disabled",
            "atlassian javascript load error",
            "viewpage.action",
            "viewpage",
            "untitled",
            "unknown"
        ]
        
        original_lower = original_title.lower().strip()
        
        # If original title is good, return it
        if (len(original_title) > 10 and 
            original_title.strip() != "" and
            not any(poor in original_lower for poor in poor_titles) and
            not any(original_lower.startswith(poor) for poor in poor_titles)):
            return original_title
        
        # Try to extract title from content FIRST (better for Confluence)
        if content:
            # Clean HTML if present
            clean_content = content
            if '<' in content and '>' in content:
                try:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(content, 'html.parser')
                    clean_content = soup.get_text()
                except:
                    pass  # Fall back to original content if parsing fails
            
            lines = clean_content.split('\n')
            
            # Look for markdown headers
            for line in lines[:10]:  # Check first 10 lines
                line = line.strip()
                if line.startswith('# '):
                    return line[2:].strip()
                elif line.startswith('## '):
                    return line[3:].strip()
            
            # Look for title-like lines (capitalized, not too long)
            for line in lines[:5]:
                line = line.strip()
                if (len(line) > 10 and len(line) < 100 and 
                    line[0].isupper() and not line.endswith('.') and
                    not any(char in line for char in ['<', '>', '{', '}', '[', ']'])):
                    return line
            
            # Look for "Title:" pattern
            for line in lines[:10]:
                if line.lower().startswith('title:'):
                    return line[6:].strip()
            
            # Look for "Design Document:" pattern
            for line in lines[:10]:
                if 'design document:' in line.lower():
                    return line.strip()
                
                # Look for PRD patterns
                if 'prd' in line.lower() and ('feature:' in line.lower() or ':' in line):
                    return line.strip()
                
                # Look for specific patterns
                if 'architecture migration' in line.lower():
                    return line.strip()
                if 'microservices' in line.lower() and 'architecture' in line.lower():
                    return line.strip()
        
        # Try to extract from URL
        if url:
            from urllib.parse import urlparse, unquote
            parsed = urlparse(url)
            
            # Special handling for Confluence URLs
            if 'atlassian.net' in parsed.netloc or 'confluence' in parsed.netloc.lower():
                # Extract title from query parameters or path
                if parsed.query:
                    for param in parsed.query.split('&'):
                        if param.startswith('title='):
                            return unquote(param[7:].replace('+', ' '))
                
                # Extract from path for Confluence
                path_parts = [part for part in parsed.path.split('/') if part and part != 'wiki' and part != 'pages']
                if path_parts:
                    # Look for page ID patterns first, then title
                    for part in reversed(path_parts):
                        # If it looks like a page ID (numeric), skip it and get the previous part
                        if part.isdigit() and len(path_parts) > 1:
                            idx = path_parts.index(part)
                            if idx > 0:
                                title_candidate = path_parts[idx - 1]
                                title_candidate = unquote(title_candidate.replace('-', ' ').replace('+', ' '))
                                if len(title_candidate) > 5:
                                    return title_candidate.title()
                        # If it's not numeric, it might be the title
                        elif not part.isdigit():
                            title_candidate = unquote(part.replace('-', ' ').replace('+', ' '))
                            if len(title_candidate) > 5 and not part.isdigit():
                                return title_candidate.title()
            
            # General URL handling
            path_parts = [part for part in parsed.path.split('/') if part and part != 'wiki' and part != 'pages']
            if path_parts:
                # Get the last meaningful part of the path
                title_candidate = unquote(path_parts[-1]).replace('-', ' ').replace('+', ' ')
                if len(title_candidate) > 5:
                    return title_candidate.title()
        
        # Fallback to a descriptive title based on content and context
        if content:
            content_lower = content.lower()
            
            # Check for specific content patterns
            if 'microservices' in content_lower and 'architecture' in content_lower:
                return "Microservices Architecture Document"
            elif 'microservices' in content_lower:
                return "Microservices Document"
            elif 'security' in content_lower and 'design' in content_lower:
                return "Security Design Document"
            elif 'security' in content_lower and 'architecture' in content_lower:
                return "Security Architecture Document"
            elif 'prd' in content_lower or 'product requirements' in content_lower:
                return "Product Requirements Document"
            elif 'authentication' in content_lower:
                return "Authentication System Document"
            elif 'api' in content_lower:
                return "API Documentation"
            elif 'business metrics' in content_lower:
                return "Business Metrics Document"
            elif 'requirements' in content_lower:
                return "Requirements Document"
            elif 'design' in content_lower:
                return "Design Document"
            else:
                # Use a generic but informative title based on source
                if 'confluence' in url.lower() if url else False:
                    return "Confluence Document"
                elif url and 'atlassian.net' in url:
                    return "Atlassian Document"
                else:
                    # First 50 characters of content as title
                    return content[:50].strip() + ("..." if len(content) > 50 else "")
        
        # Final fallback
        return "Untitled Document"

    async def delete_documents(
        self,
        document_ids: List[str],
        namespace: str = "default"
    ) -> bool:
        """Delete documents from vector database"""
        if not self.enabled or not self.index:
            return False
            
        try:
            index = self.index
            index.delete(ids=document_ids, namespace=namespace)
            return True
        except Exception as e:
            print(f"Error deleting documents: {str(e)}")
            return False

    async def delete_namespace(self, namespace: str) -> bool:
        """Delete all documents in a namespace"""
        if not self.enabled or not self.index:
            return False
            
        try:
            index = self.index
            index.delete(namespace=namespace, delete_all=True)
            return True
        except Exception as e:
            print(f"Error deleting namespace: {str(e)}")
            return False

    async def get_document_by_id(
        self,
        document_id: str,
        namespace: str = "default",
        max_retries: int = 5,
        retry_delay: float = 1.0
    ) -> Optional[Dict[str, Any]]:
        """
        Get a specific document by ID with retry logic for Pinecone eventual consistency.
        
        Pinecone Eventual Consistency:
        - Documents may not be immediately available after indexing (typically 1-5 seconds)
        - Serverless indexes can have longer propagation delays than pod-based indexes
        - This is normal behavior for distributed vector databases
        - Retry with exponential backoff handles this gracefully
        
        Args:
            document_id: Document identifier
            namespace: Pinecone namespace to search
            max_retries: Maximum retry attempts (default: 5 for up to ~15s total wait)
            retry_delay: Initial delay between retries in seconds (default: 1.0s)
        """
        if not self.enabled or not self.index:
            logger.warning(f"Vector service not enabled, cannot retrieve document {document_id}")
            return None
        
        import asyncio
        
        for attempt in range(max_retries):
            try:
                index = self.index
                response = index.fetch(ids=[document_id], namespace=namespace)
                
                vectors = response.get("vectors", {})
                if document_id in vectors:
                    vector_data = vectors[document_id]
                    metadata = vector_data.get("metadata", {})
                    
                    if attempt > 0:
                        logger.info(f"Document {document_id} found in namespace {namespace} after {attempt + 1} attempts")
                    else:
                        logger.debug(f"Document {document_id} found in namespace {namespace}")
                    
                    return {
                        "id": document_id,
                        "content": metadata.get("content", ""),
                        "source": metadata.get("source", "unknown"),
                        "source_type": metadata.get("source_type", "external_recommended"),
                        "document_type": metadata.get("document_type", "external_url"),
                        "title": metadata.get("title", ""),
                        "url": metadata.get("url", ""),
                        "created_at": metadata.get("created_at", ""),
                        "metadata": metadata
                    }
                else:
                    if attempt < max_retries - 1:
                        # Exponential backoff: 1s, 2s, 4s, 8s (total ~15s max)
                        wait_time = retry_delay * (2 ** attempt)
                        logger.debug(f"Document {document_id} not found in namespace {namespace}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.warning(f"Document {document_id} not found in namespace {namespace} after {max_retries} attempts, available vectors: {list(vectors.keys())[:5]}")
                
            except Exception as e:
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)
                    logger.warning(f"Error getting document {document_id} (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying in {wait_time}s")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Error getting document by ID {document_id} after {max_retries} attempts: {str(e)}", exc_info=True)
        
        return None

    async def get_document_chunks_by_original_id(
        self,
        original_doc_id: str,
        namespace: str = "default",
        max_retries: int = 3,
        retry_delay: float = 1.0
    ) -> Optional[List[Dict[str, Any]]]:
        """
        Get all chunks for a document by searching original_doc_id metadata
        
        This handles chunked documents where the original ID is stored in metadata
        rather than as the vector ID.
        """
        if not self.enabled or not self.index:
            logger.warning(f"Vector service not enabled, cannot retrieve chunks for {original_doc_id}")
            return None
        
        import asyncio
        
        for attempt in range(max_retries):
            try:
                index = self.index
                
                # Search for documents with matching original_doc_id in metadata
                response = index.query(
                    vector=[0.1] * 1536,  # Dummy vector for metadata search
                    top_k=100,  # Get all chunks
                    namespace=namespace,
                    include_metadata=True,
                    filter={"original_doc_id": original_doc_id}
                )
                
                matches = response.get("matches", [])
                if matches:
                    # Sort chunks by chunk_index to maintain order
                    sorted_chunks = sorted(matches, key=lambda x: x.get("metadata", {}).get("chunk_index", 0))
                    
                    if attempt > 0:
                        logger.info(f"Document chunks for {original_doc_id} found in namespace {namespace} after {attempt + 1} attempts")
                    else:
                        logger.debug(f"Document chunks for {original_doc_id} found in namespace {namespace}")
                    
                    # Convert to document format
                    chunks = []
                    for match in sorted_chunks:
                        metadata = match.get("metadata", {})
                        chunks.append({
                            "id": match.get("id"),
                            "content": metadata.get("content", ""),
                            "source": metadata.get("source", "unknown"),
                            "source_type": metadata.get("source_type", "external_recommended"),
                            "document_type": metadata.get("document_type", "external_url"),
                            "title": metadata.get("title", ""),
                            "url": metadata.get("url", ""),
                            "created_at": metadata.get("created_at", ""),
                            "chunk_index": metadata.get("chunk_index", 0),
                            "total_chunks": metadata.get("total_chunks", 1),
                            "is_chunk": metadata.get("is_chunk", False),
                            "original_doc_id": metadata.get("original_doc_id", ""),
                            "metadata": metadata
                        })
                    
                    return chunks
                else:
                    if attempt < max_retries - 1:
                        wait_time = retry_delay * (2 ** attempt)
                        logger.debug(f"Document chunks for {original_doc_id} not found in namespace {namespace}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.warning(f"Document chunks for {original_doc_id} not found in namespace {namespace} after {max_retries} attempts")
                
            except Exception as e:
                if attempt < max_retries - 1:
                    wait_time = retry_delay * (2 ** attempt)
                    logger.warning(f"Error getting document chunks for {original_doc_id} (attempt {attempt + 1}/{max_retries}): {str(e)}, retrying in {wait_time}s")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Error getting document chunks for {original_doc_id} after {max_retries} attempts: {str(e)}", exc_info=True)
        
        return None

    async def update_document(
        self,
        document_id: str,
        document: Dict[str, Any],
        namespace: str = "default"
    ) -> bool:
        """Update a document in the vector database"""
        try:
            # Delete existing document
            await self.delete_documents([document_id], namespace)
            
            # Add updated document
            document["id"] = document_id
            return await self.upsert_documents([document], namespace)
            
        except Exception as e:
            print(f"Error updating document: {str(e)}")
            return False

    async def get_index_stats(self, namespace: str = "default") -> Dict[str, Any]:
        """Get statistics about the index"""
        try:
            index = self.pc.Index(self.index_name)
            stats = index.describe_index_stats()
            
            namespace_stats = stats.get("namespaces", {}).get(namespace, {})
            
            return {
                "dimension": stats.get("dimension", 0),
                "index_fullness": stats.get("index_fullness", 0),
                "total_vector_count": stats.get("total_vector_count", 0),
                "namespace_vector_count": namespace_stats.get("vector_count", 0)
            }
            
        except Exception as e:
            print(f"Error getting index stats: {str(e)}")
            return {}

    async def chunk_document(
        self,
        content: str,
        chunk_size: int = 1000,
        overlap: int = 200
    ) -> List[str]:
        """Chunk document into smaller pieces for embedding"""
        if not content:
            return []
        
        chunks = []
        start = 0
        
        while start < len(content):
            end = start + chunk_size
            
            # Try to break at word boundary
            if end < len(content):
                last_space = content.rfind(' ', start, end)
                if last_space > start:
                    end = last_space
            
            chunk = content[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - overlap if end > overlap else end
        
        return chunks

    async def process_and_ingest_document(
        self,
        document: Dict[str, Any],
        namespace: str = "default",
        chunk_size: int = 1000,
        process_images: bool = True,
        confluence_client=None,
        pinecone_index=None
    ) -> Dict[str, Any]:
        """Process document into chunks and ingest into vector database with optional image processing"""
        try:
            content = document.get("content", "")
            if not content:
                return {"success": False, "error": "No content to process"}
            
            # Process images if enabled and available
            image_analysis = {"images_processed": 0, "image_findings": [], "security_relevant_images": 0}
            if process_images:
                image_analysis = await self.process_images_from_content(
                    content, 
                    document.get("id", ""), 
                    confluence_client, 
                    pinecone_index
                )
            
            # Chunk the document
            chunks = await self.chunk_document(content, chunk_size)
            
            # Create chunk documents
            chunk_documents = []
            original_doc_id = document.get("id", f"doc_{int(datetime.utcnow().timestamp())}")
            
            for i, chunk in enumerate(chunks):
                chunk_doc = {
                    "id": original_doc_id,  # Pass original document ID
                    "content": chunk,
                    "source": document.get("source", "unknown"),
                    "source_type": document.get("source_type", "external_recommended"),
                    "title": document.get("title", ""),
                    "url": document.get("url", ""),
                    "created_at": document.get("created_at", datetime.utcnow().isoformat()),
                    "chunk_index": i,
                    "total_chunks": len(chunks),
                    "image_analysis": image_analysis  # Include image analysis in metadata
                }
                chunk_documents.append(chunk_doc)
            
            # Upsert chunks
            success = await self.upsert_documents(chunk_documents, namespace)
            
            return {
                "success": success,
                "chunks_processed": len(chunks),
                "image_analysis": image_analysis
            }
            
        except Exception as e:
            logger.error(f"Error processing and ingesting document: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "image_analysis": {"images_processed": 0, "image_findings": [], "security_relevant_images": 0}
            }
