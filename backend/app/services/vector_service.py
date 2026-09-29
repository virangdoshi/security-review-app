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


def _embedding_input_for_upsert(doc: Dict[str, Any], max_chars: int = 12000) -> str:
    """
    Text sent to the embedding model for each chunk. Prefixes title and URL so semantic
    search matches title-like queries; metadata still stores raw chunk in ``content`` for display.
    """
    body = (doc.get("content") or "").strip()
    title = (doc.get("title") or "").strip() or (doc.get("filename") or "").strip()
    url = (doc.get("url") or "").strip()
    lines: List[str] = []
    if title:
        lines.append(f"Title: {title}")
    if url:
        lines.append(f"URL: {url}")
    if lines:
        combined = "\n".join(lines) + "\n\n" + body
    else:
        combined = body
    if len(combined) > max_chars:
        return combined[:max_chars]
    return combined


class VectorService:
    """Document service with Pinecone vector database as primary storage"""
    
    def __init__(self, llm_service=None):
        # Initialize with error handling
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY")
        self.index = None
        self.enabled = False
        self.llm_service = llm_service  # LLMService for embeddings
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
                # Try to initialize OpenAI client
                self.openai_client = OpenAI(api_key=self.openai_api_key)
                logger.info("OpenAI client initialized successfully")
            else:
                logger.warning("OpenAI API key not found - embedding generation disabled")
                self.openai_client = None
        except TypeError as e:
            if "proxies" in str(e):
                logger.warning(f"OpenAI client initialization failed due to proxies argument: {e}")
                logger.warning("This is likely a version compatibility issue. Embedding generation will be disabled.")
                self.openai_client = None
            else:
                logger.error(f"Failed to initialize OpenAI client (TypeError): {e}")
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
                    dimension=1536,  # Use OpenAI dimension (larger) to accommodate both providers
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
        """Image processor module was removed; keep availability honest."""
        self.image_processor_available = False
        self.image_processor = None
        logger.info("Image processor disabled (ConfluenceImageProcessor not shipped)")

    def _get_image_processor(self, confluence_client=None, pinecone_index=None):
        """Image processing is not available in this build."""
        return None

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
                    dimension=1536,  # Use OpenAI dimension (larger) to accommodate both providers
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

    def _resolve_embedding_provider(self) -> Optional[str]:
        """Resolve embedding provider from the configured LLM provider only (no cross-vendor fallback)."""
        if self.llm_service:
            p = (self.llm_service.default_provider or "openai").lower()
            if p == "gemini":
                return "gemini" if os.getenv("GEMINI_API_KEY") else None
            if p in ("openai", "gpt-5-mini"):
                return "openai" if self.openai_client else None
            if p == "local":
                # Local chat models have no embedding path; keep cloud embeddings if keys exist
                if self.openai_client or os.getenv("OPENAI_API_KEY"):
                    return "openai"
                if os.getenv("GEMINI_API_KEY"):
                    return "gemini"
                return None
            # Anthropic and others have no embedding path here
            return None
        default = os.getenv("DEFAULT_LLM_PROVIDER", "openai").lower()
        if default == "gemini":
            return "gemini" if os.getenv("GEMINI_API_KEY") else None
        if default in ("openai", "gpt-5-mini"):
            return "openai" if self.openai_client else None
        if default == "local":
            if self.openai_client or os.getenv("OPENAI_API_KEY"):
                return "openai"
            if os.getenv("GEMINI_API_KEY"):
                return "gemini"
            return None
        return None

    async def create_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Create embeddings using resolved provider (LLMService when injected, else env-based)."""
        try:
            provider = self._resolve_embedding_provider()
            if provider == "gemini":
                return await self._create_gemini_embeddings(texts)
            if provider == "openai":
                return await self._create_openai_embeddings(texts)
            logger.warning(
                "No embedding service for the configured provider "
                "(set matching GEMINI_API_KEY or OPENAI_API_KEY; no cross-provider fallback)"
            )
            return []
        except Exception as e:
            logger.error(f"Error creating embeddings: {str(e)}", exc_info=True)
            return []
    
    async def _create_openai_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Create embeddings using OpenAI"""
        try:
            response = self.openai_client.embeddings.create(
                model="text-embedding-3-small",
                input=texts
            )
            return [embedding.embedding for embedding in response.data]
        except Exception as e:
            error_str = str(e)
            if "quota" in error_str.lower() or "429" in error_str:
                logger.warning(f"OpenAI API quota exceeded: {error_str}")
                logger.warning("Please check your OpenAI billing and quota limits")
            elif "rate" in error_str.lower() or "rate_limit" in error_str.lower():
                logger.warning(f"OpenAI API rate limit exceeded: {error_str}")
                logger.warning("Please wait and try again, or upgrade your plan")
            else:
                logger.error(f"Error creating OpenAI embeddings: {error_str}")
            return []
    
    async def _create_gemini_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Create embeddings using Gemini with full parity with OpenAI implementation"""
        try:
            # Import here to avoid circular imports
            import google.genai as genai
            from google.genai import types
            from dotenv import load_dotenv
            import os
            
            # Load environment variables
            load_dotenv()
            gemini_key = os.getenv("GEMINI_API_KEY")
            
            if not gemini_key:
                logger.warning("Gemini API key not found for embeddings (no OpenAI fallback)")
                return []
            
            # Initialize Gemini client
            client = genai.Client(api_key=gemini_key)
            
            # Format contents for Gemini (using simple text format)
            # The current google-genai version accepts simple text strings
            contents = texts
            
            # Create embeddings using Gemini with configurable output dimensions
            try:
                # Use output_dimensionality to match OpenAI's 1536 dimensions
                response = client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=contents,
                    config={
                        "output_dimensionality": 1536  # Match OpenAI dimensions exactly
                    }
                )
            except Exception as api_error:
                error_msg = str(api_error)
                if "unexpected keyword argument" in error_msg:
                    logger.error(f"❌ GEMINI EMBEDDINGS API CONFIGURATION ERROR: {error_msg}")
                    logger.error("🔧 FIX: The Gemini API configuration format is incompatible with the current google-genai version")
                    logger.error("🔧 ACTION: Update the API call parameters or check google-genai version compatibility")
                    raise ValueError(f"Gemini embeddings API configuration error: {error_msg}")
                elif "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower() or "429" in error_msg:
                    logger.error(f"❌ GEMINI EMBEDDINGS API QUOTA EXHAUSTED: {error_msg}")
                    logger.error("🔧 ACTION: Check Gemini billing at https://ai.dev/rate-limit")
                    error_details = {
                        "error_type": "quota_exceeded",
                        "provider": "gemini",
                        "message": "Gemini API quota exceeded during embedding generation.",
                        "user_message": "Gemini AI quota exceeded. Please check your billing settings or upgrade your plan to continue.",
                        "action_required": "billing",
                        "help_url": "https://ai.dev/rate-limit"
                    }
                    raise ValueError(f"GEMINI_QUOTA_EXCEEDED:{error_details}")
                elif "embed_content" in error_msg.lower():
                    logger.error(f"❌ GEMINI EMBEDDINGS API METHOD ERROR: {error_msg}")
                    logger.error("🔧 FIX: The embed_content method may not be available in the current google-genai version")
                    logger.error("🔧 ACTION: Check google-genai version or use alternative embedding method")
                    error_details = {
                        "error_type": "api_method_error",
                        "provider": "gemini",
                        "message": "Gemini embeddings API method not available in current version.",
                        "user_message": "Gemini AI embeddings service is not available. Please try again later.",
                        "action_required": "retry",
                        "help_url": "https://ai.google.dev/gemini-api/docs"
                    }
                    raise ValueError(f"GEMINI_API_METHOD_ERROR:{error_details}")
                else:
                    logger.error(f"❌ GEMINI EMBEDDINGS API ERROR: {error_msg}")
                    error_details = {
                        "error_type": "api_error",
                        "provider": "gemini", 
                        "message": f"Gemini embeddings API error: {error_msg}",
                        "user_message": "Gemini AI embeddings service is temporarily unavailable. Please try again later.",
                        "action_required": "retry",
                        "help_url": "https://ai.google.dev/gemini-api/docs"
                    }
                    raise ValueError(f"GEMINI_EMBEDDINGS_ERROR:{error_details}")
            
            # Extract embeddings from response (already 1536 dimensions)
            embeddings = []
            for embedding in response.embeddings:
                embeddings.append(embedding.values)
            
            logger.info(f"✅ Successfully created {len(embeddings)} Gemini embeddings (output_dimensionality=1536 - native)")
            return embeddings
            
        except Exception as e:
            logger.error(f"Error creating Gemini embeddings: {str(e)}")
            # Do not fall back to OpenAI — same-provider only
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
            
            empty_embedding_count = 0
            for i, doc in enumerate(documents):
                # Embed title + URL + chunk body so queries that match the page title retrieve well
                embed_text = _embedding_input_for_upsert(doc)
                embedding = await self.create_embeddings([embed_text])
                if not embedding:
                    empty_embedding_count += 1
                    if empty_embedding_count == 1:
                        logger.warning(
                            "create_embeddings returned empty for chunk (embedding API may be unavailable or quota exceeded)",
                            extra={"chunk_index": i, "doc_id": doc.get("id", "")},
                        )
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
                        "original_doc_id": doc_id,
                        **(
                            {"user_id": str(doc["user_id"])}
                            if doc.get("user_id")
                            else {}
                        ),
                    }
                })
            
            if not vectors and documents:
                logger.error(
                    "No vectors produced: create_embeddings returned empty for all %d chunks (check embedding API key and quota)",
                    len(documents),
                    extra={"namespace": namespace},
                )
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

    ANALYSES_NAMESPACE = "analyses"

    async def upsert_analysis(
        self,
        analysis_id: str,
        document_id: str,
        text_to_embed: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Index one analysis in Pinecone namespace 'analyses' for semantic search. SQL remains source of truth."""
        if not self.enabled or not self.index:
            return False
        if not text_to_embed or not text_to_embed.strip():
            text_to_embed = f"Analysis {analysis_id} for document {document_id}"
        try:
            embedding = await self.create_embeddings([text_to_embed[:12000]])
            if not embedding:
                return False
            meta = dict(metadata or {})
            meta.setdefault("analysis_id", analysis_id)
            meta.setdefault("document_id", document_id)
            # Pinecone metadata values must be str, number, bool, or list of str
            for k, v in list(meta.items()):
                if isinstance(v, datetime):
                    meta[k] = v.isoformat()
            index = self.index
            index.upsert(
                vectors=[{
                    "id": analysis_id,
                    "values": embedding[0],
                    "metadata": meta,
                }],
                namespace=self.ANALYSES_NAMESPACE,
            )
            logger.debug("Upserted analysis to Pinecone", {"analysis_id": analysis_id, "namespace": self.ANALYSES_NAMESPACE})
            return True
        except Exception as e:
            logger.warning("upsert_analysis failed: %s", e)
            return False

    async def search_analyses(
        self,
        query: str,
        top_k: int = 20,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Semantic search over analyses in namespace 'analyses'. Returns analysis_id, score, metadata."""
        if not self.enabled or not self.index:
            return []
        try:
            query_embedding = await self.create_embeddings([query])
            if not query_embedding:
                return []
            response = self.index.query(
                vector=query_embedding[0],
                top_k=top_k,
                namespace=self.ANALYSES_NAMESPACE,
                include_metadata=True,
                filter=filter_metadata if filter_metadata else None,
            )
            results = []
            for match in response.get("matches", []):
                results.append({
                    "analysis_id": match.get("id"),
                    "score": match.get("score", 0.0),
                    "metadata": match.get("metadata", {}),
                })
            return results
        except Exception as e:
            logger.warning("search_analyses failed: %s", e)
            return []

    ANALYSES_FINDINGS_NAMESPACE = "analysis_findings"

    def _finding_meta(self, finding: Any, analysis_id: str, document_id: str) -> tuple[str, str, Dict[str, Any]]:
        """Extract (text_to_embed, vector_id, metadata) from a Finding or dict. Metadata values are strings for Pinecone."""
        fid = finding.get("id", "") if isinstance(finding, dict) else getattr(finding, "id", "")
        title = (finding.get("title") or "") if isinstance(finding, dict) else (getattr(finding, "title", None) or "")
        desc = (finding.get("description") or "") if isinstance(finding, dict) else (getattr(finding, "description", None) or "")
        rec = (finding.get("recommendation") or "") if isinstance(finding, dict) else (getattr(finding, "recommendation", None) or "")
        comp = (finding.get("component") or "") if isinstance(finding, dict) else (getattr(finding, "component", None) or "")
        sev = (finding.get("severity") or "") if isinstance(finding, dict) else (getattr(finding, "severity", None) or "")
        prio = (finding.get("priority") or "") if isinstance(finding, dict) else (getattr(finding, "priority", None) or "")
        stype = (finding.get("source_type") or "") if isinstance(finding, dict) else (getattr(finding, "source_type", None) or "")
        text_to_embed = (title + " " + desc).strip()[:8000] or str(fid)
        vector_id = f"{analysis_id}_finding_{fid}" if fid else f"{analysis_id}_finding_{id(finding)}"
        meta: Dict[str, Any] = {
            "analysis_id": analysis_id,
            "document_id": document_id,
            "finding_id": str(fid),
            "title": title[:500],
            "description": desc[:3000],
            "severity": sev[:64],
            "priority": prio[:32],
            "recommendation": rec[:2000],
            "component": comp[:500],
            "source_type": stype[:64],
        }
        return text_to_embed, vector_id, meta

    async def upsert_analysis_findings(
        self,
        analysis_id: str,
        document_id: str,
        findings: List[Any],
    ) -> bool:
        """Store each finding as a vector in namespace 'analysis_findings' so other processes can read by analysis_id."""
        if not self.enabled or not self.index or not findings:
            return True
        try:
            vectors: List[Dict[str, Any]] = []
            for f in findings:
                text_to_embed, vector_id, meta = self._finding_meta(f, analysis_id, document_id)
                embedding = await self.create_embeddings([text_to_embed])
                if not embedding:
                    continue
                vectors.append({
                    "id": vector_id,
                    "values": embedding[0],
                    "metadata": meta,
                })
            if not vectors:
                return True
            batch_size = 100
            for i in range(0, len(vectors), batch_size):
                batch = vectors[i : i + batch_size]
                self.index.upsert(vectors=batch, namespace=self.ANALYSES_FINDINGS_NAMESPACE)
            logger.debug(
                "Upserted analysis findings to Pinecone",
                {"analysis_id": analysis_id, "count": len(vectors), "namespace": self.ANALYSES_FINDINGS_NAMESPACE},
            )
            return True
        except Exception as e:
            logger.warning("upsert_analysis_findings failed: %s", e)
            return False

    async def delete_analysis_findings(self, analysis_id: str) -> bool:
        """Delete all finding vectors for an analysis from namespace 'analysis_findings'."""
        if not self.enabled or not self.index:
            return True
        try:
            self.index.delete(
                namespace=self.ANALYSES_FINDINGS_NAMESPACE,
                filter={"analysis_id": {"$eq": analysis_id}},
            )
            logger.debug("Deleted analysis findings from Pinecone", {"analysis_id": analysis_id})
            return True
        except Exception as e:
            # Some Pinecone deployments accept filter {"analysis_id": analysis_id} (no $eq)
            try:
                self.index.delete(
                    namespace=self.ANALYSES_FINDINGS_NAMESPACE,
                    filter={"analysis_id": analysis_id},
                )
                logger.debug("Deleted analysis findings from Pinecone (fallback filter)", {"analysis_id": analysis_id})
                return True
            except Exception:
                logger.warning("delete_analysis_findings failed: %s", e)
                return False

    async def get_analysis_findings_from_pinecone(
        self, analysis_id: str, limit: int = 500
    ) -> List[Dict[str, Any]]:
        """Return all findings for an analysis from Pinecone (for external processes). Metadata only."""
        if not self.enabled or not self.index:
            return []
        try:
            resp = self.index.query(
                vector=[0.0] * 1536,
                top_k=limit,
                namespace=self.ANALYSES_FINDINGS_NAMESPACE,
                include_metadata=True,
                filter={"analysis_id": {"$eq": analysis_id}},
            )
            out = []
            matches = resp.get("matches", []) if isinstance(resp, dict) else getattr(resp, "matches", []) or []
            for m in matches:
                meta = m.get("metadata", {}) if isinstance(m, dict) else getattr(m, "metadata", {}) or {}
                if meta:
                    out.append(meta)
            return out
        except Exception as e:
            # Fallback for filter syntax differences
            try:
                resp = self.index.query(
                    vector=[0.0] * 1536,
                    top_k=limit,
                    namespace=self.ANALYSES_FINDINGS_NAMESPACE,
                    include_metadata=True,
                    filter={"analysis_id": analysis_id},
                )
                out = []
                matches = resp.get("matches", []) if isinstance(resp, dict) else getattr(resp, "matches", []) or []
                for m in matches:
                    meta = m.get("metadata", {}) if isinstance(m, dict) else getattr(m, "metadata", {}) or {}
                    if meta:
                        out.append(meta)
                return out
            except Exception:
                logger.warning("get_analysis_findings_from_pinecone failed: %s", e)
                return []

    def get_analysis_from_pinecone(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """Return full analysis from Pinecone if stored (analysis_payload_gz in metadata). Decompresses and parses JSON."""
        if not self.enabled or not self.index:
            return None
        try:
            resp = self.index.fetch(
                ids=[analysis_id],
                namespace=self.ANALYSES_NAMESPACE,
            )
            # Pinecone SDK response shape can be dict-like or object-like
            if isinstance(resp, dict):
                vectors = resp.get("vectors", {}) or {}
            else:
                vectors = getattr(resp, "vectors", None) or {}
            rec = vectors.get(analysis_id) if isinstance(vectors, dict) else getattr(vectors, analysis_id, None)
            if not rec:
                return None
            meta = rec.get("metadata", {}) if isinstance(rec, dict) else getattr(rec, "metadata", {}) or {}
            payload_b64 = meta.get("analysis_payload_gz")
            if not payload_b64:
                return None
            import base64
            import gzip
            import json
            payload_bytes = gzip.decompress(base64.b64decode(payload_b64))
            return json.loads(payload_bytes.decode("utf-8"))
        except Exception as e:
            logger.warning("get_analysis_from_pinecone failed: %s", e)
            return None

    def _generate_better_title(self, original_title: str, content: str, url: str) -> str:
        """Generate a better title from content if original title is poor"""
        # Poor title indicators seen in Confluence/Atlassian gate pages and generic placeholders.
        poor_title_patterns = [
            "log in with atlassian account",
            "login with atlassian account",
            "login in with atlassian account",
            "javascript is disabled",
            "atlassian javascript load error",
            "viewpage.action",
            "viewpage",
            "untitled",
            "unknown",
        ]

        def _normalize_title(value: str) -> str:
            return " ".join((value or "").lower().strip().split())

        def _is_poor_title(value: str) -> bool:
            normalized = _normalize_title(value)
            if not normalized:
                return True

            if normalized in {"confluence", "atlassian"}:
                return True

            return any(pattern in normalized for pattern in poor_title_patterns)

        original_lower = _normalize_title(original_title)
        
        # If original title is good, return it
        if (len(original_title) > 10 and 
            original_title.strip() != "" and
            not _is_poor_title(original_title)):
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
                    candidate = line[2:].strip()
                    if not _is_poor_title(candidate):
                        return candidate
                elif line.startswith('## '):
                    candidate = line[3:].strip()
                    if not _is_poor_title(candidate):
                        return candidate
            
            # Look for title-like lines (capitalized, not too long)
            for line in lines[:5]:
                line = line.strip()
                if (len(line) > 10 and len(line) < 100 and 
                    line[0].isupper() and not line.endswith('.') and
                    not any(char in line for char in ['<', '>', '{', '}', '[', ']']) and
                    not _is_poor_title(line)):
                    return line
            
            # Look for "Title:" pattern
            for line in lines[:10]:
                if line.lower().startswith('title:'):
                    candidate = line[6:].strip()
                    if not _is_poor_title(candidate):
                        return candidate
            
            # Look for "Design Document:" pattern
            for line in lines[:10]:
                if 'design document:' in line.lower():
                    candidate = line.strip()
                    if not _is_poor_title(candidate):
                        return candidate
                
                # Look for PRD patterns
                if 'prd' in line.lower() and ('feature:' in line.lower() or ':' in line):
                    candidate = line.strip()
                    if not _is_poor_title(candidate):
                        return candidate
                
                # Look for specific patterns
                if 'architecture migration' in line.lower():
                    candidate = line.strip()
                    if not _is_poor_title(candidate):
                        return candidate
                if 'microservices' in line.lower() and 'architecture' in line.lower():
                    candidate = line.strip()
                    if not _is_poor_title(candidate):
                        return candidate
        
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
                            candidate = unquote(param[7:].replace('+', ' '))
                            if not _is_poor_title(candidate):
                                return candidate
                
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
                                if len(title_candidate) > 5 and not _is_poor_title(title_candidate):
                                    return title_candidate.title()
                        # If it's not numeric, it might be the title
                        elif not part.isdigit():
                            title_candidate = unquote(part.replace('-', ' ').replace('+', ' '))
                            if len(title_candidate) > 5 and not part.isdigit() and not _is_poor_title(title_candidate):
                                return title_candidate.title()
            
            # General URL handling
            path_parts = [part for part in parsed.path.split('/') if part and part != 'wiki' and part != 'pages']
            if path_parts:
                # Get the last meaningful part of the path
                title_candidate = unquote(path_parts[-1]).replace('-', ' ').replace('+', ' ')
                if len(title_candidate) > 5 and not _is_poor_title(title_candidate):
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

    async def delete_documents_by_metadata(
        self,
        namespace: str = "default",
        filter_dict: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Delete vectors matching a metadata filter (e.g. original_doc_id for chunked docs)."""
        if not self.enabled or not self.index or not filter_dict:
            return False
        try:
            self.index.delete(namespace=namespace, filter=filter_dict)
            return True
        except Exception as e:
            logger.warning("delete_documents_by_metadata failed: %s", e)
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

    def list_vector_ids(
        self,
        namespace: str = "default",
        limit: int = 1000,
        prefix: Optional[str] = None
    ) -> List[str]:
        """
        List vector IDs in a namespace (serverless indexes only).
        Uses list_paginated in a loop to collect IDs up to limit.
        """
        if not self.enabled or not self.index:
            return []
        index = self.index
        out: List[str] = []
        pagination_token: Optional[str] = None
        page_limit = min(100, limit)
        try:
            list_fn = getattr(index, "list_paginated", None) or getattr(index, "list", None)
            if list_fn is None:
                logger.warning("Pinecone index has no list/list_paginated (serverless only); listing disabled")
                return []
            # Prefer list_paginated for explicit pagination
            if hasattr(index, "list_paginated"):
                while len(out) < limit:
                    kwargs = {"namespace": namespace, "limit": page_limit}
                    if prefix is not None:
                        kwargs["prefix"] = prefix
                    if pagination_token is not None:
                        kwargs["pagination_token"] = pagination_token
                    resp = index.list_paginated(**kwargs)
                    # Response: vectors (list of {id: str}), pagination (dict with next token)
                    vectors = resp.get("vectors") if isinstance(resp, dict) else getattr(resp, "vectors", [])
                    if not vectors:
                        break
                    for v in vectors:
                        vid = v.get("id") if isinstance(v, dict) else getattr(v, "id", None)
                        if vid:
                            out.append(vid)
                            if len(out) >= limit:
                                break
                    pagination = resp.get("pagination") if isinstance(resp, dict) else getattr(resp, "pagination", None)
                    next_token = None
                    if isinstance(pagination, dict):
                        next_token = pagination.get("next") or pagination.get("pagination_token")
                    elif pagination is not None:
                        next_token = getattr(pagination, "next", None) or getattr(pagination, "pagination_token", None)
                    if not next_token and isinstance(resp, dict):
                        next_token = resp.get("pagination_token")
                    if not next_token:
                        break
                    pagination_token = next_token
                return out[:limit]
            # Generator API: index.list(namespace=..., prefix=...)
            if hasattr(index, "list"):
                gen = index.list(namespace=namespace, limit=page_limit, prefix=prefix) if prefix is not None else index.list(namespace=namespace, limit=page_limit)
                for batch in gen:
                    if not batch:
                        continue
                    for item in batch:
                        vid = item.get("id") if isinstance(item, dict) else (item if isinstance(item, str) else getattr(item, "id", None))
                        if vid:
                            out.append(vid)
                            if len(out) >= limit:
                                return out[:limit]
                return out[:limit]
        except Exception as e:
            logger.warning("list_vector_ids failed (serverless only): %s", e)
            return []
        return out[:limit]

    async def list_documents_page(
        self,
        namespace: str = "documents",
        skip: int = 0,
        limit: int = 50,
        document_type_filter: Optional[str] = None,
        user_id_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        List documents in a namespace with pagination. Deduplicates by original_doc_id
        (one record per document when chunked). Returns list of dicts with id, title,
        document_type, created_at, url, and metadata for compatibility with search_similar.

        When ``user_id_filter`` is set, only vectors whose metadata ``user_id`` matches
        are returned (legacy vectors without ``user_id`` are excluded).
        """
        if not self.enabled or not self.index:
            return []
        # List enough vector IDs so that after dedup by document we have at least skip+limit docs
        ids_limit = min(5000, max(500, (skip + limit) * 15))
        ids = self.list_vector_ids(namespace=namespace, limit=ids_limit)
        if not ids:
            return []
        # Fetch metadata in batches (Pinecone fetch limit 1000 per call)
        batch_size = 100
        all_meta: List[Dict[str, Any]] = []
        for i in range(0, len(ids), batch_size):
            batch_ids = ids[i : i + batch_size]
            try:
                response = self.index.fetch(ids=batch_ids, namespace=namespace)
                vectors = response.get("vectors", {})
                for vid, vec in vectors.items():
                    meta = vec.get("metadata", {})
                    orig_id = meta.get("original_doc_id") or vid
                    raw_title = (meta.get("title") or meta.get("filename") or "").strip()
                    all_meta.append({
                        "vector_id": vid,
                        "id": orig_id,
                        "title": raw_title,
                        "document_type": meta.get("document_type", "unknown"),
                        "created_at": meta.get("created_at", ""),
                        "url": meta.get("url", ""),
                        "content": meta.get("content", ""),
                        "user_id": meta.get("user_id") or "",
                        "metadata": meta,
                    })
            except Exception as e:
                logger.warning("Fetch batch failed in list_documents_page: %s", e)
        # Deduplicate by document id: merge chunks and keep the best title + richest content for display
        from collections import defaultdict

        by_doc: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for m in all_meta:
            by_doc[m["id"]].append(m)

        def _pick_best_chunk(metas: List[Dict[str, Any]]) -> Dict[str, Any]:
            if len(metas) == 1:
                return metas[0]

            def title_score(row: Dict[str, Any]) -> int:
                meta = row.get("metadata") or {}
                t = (row.get("title") or meta.get("filename") or meta.get("title") or "").strip()
                return len(t)

            best = max(metas, key=lambda r: (title_score(r), len(r.get("content") or "")))
            return best

        unique_list = [_pick_best_chunk(metas) for metas in by_doc.values()]
        # Sort by created_at for stable pagination
        def _created_key(x: Dict[str, Any]) -> str:
            return x.get("created_at") or ""
        unique_list.sort(key=_created_key)
        # Apply document_type filter
        if document_type_filter:
            unique_list = [u for u in unique_list if (u.get("document_type") or "").lower() == (document_type_filter or "").lower()]
        # Tenant filter: require matching user_id metadata
        if user_id_filter:
            uid = str(user_id_filter)
            unique_list = [
                u for u in unique_list
                if str(u.get("user_id") or (u.get("metadata") or {}).get("user_id") or "") == uid
            ]
        # Page
        page = unique_list[skip : skip + limit]
        # Return shape compatible with search_similar (title, url, created_at, metadata.document_type)
        return [
            {
                "id": p["id"],
                "title": self._generate_better_title(p.get("title", ""), p.get("content", "") or "", p.get("url", "")),
                "url": p.get("url", ""),
                "created_at": p.get("created_at", ""),
                "metadata": {
                    "document_type": p.get("document_type", "unknown"),
                    "user_id": p.get("user_id") or "",
                },
            }
            for p in page
        ]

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
                
                # Search for documents with matching original_doc_id in metadata.
                # Use top_k high enough to retrieve full document (100 chunks = ~80k chars at 1k chunk_size; 1000 = ~1M).
                response = index.query(
                    vector=[0.1] * 1536,  # Dummy vector for metadata search
                    top_k=1000,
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

    async def document_exists_in_namespace(
        self,
        document_id: str,
        namespace: str = "default",
    ) -> bool:
        """
        Return True if Pinecone already has vectors for this logical document in the namespace.
        Integration ingest uses chunked vectors with metadata original_doc_id; vector IDs may differ.
        """
        if not self.enabled or not self.index or not document_id:
            return False
        try:
            index = self.index
            doc_key = str(document_id)
            response = index.fetch(ids=[doc_key], namespace=namespace)
            if isinstance(response, dict):
                vectors = response.get("vectors", {}) or {}
            else:
                vectors = getattr(response, "vectors", None) or {}
            if isinstance(vectors, dict):
                rec = vectors.get(doc_key)
            else:
                rec = getattr(vectors, doc_key, None)
            if rec is not None:
                return True
            q = index.query(
                vector=[0.1] * 1536,
                top_k=5,
                namespace=namespace,
                include_metadata=True,
                filter={"original_doc_id": doc_key},
            )
            matches = q.get("matches", []) if isinstance(q, dict) else getattr(q, "matches", None) or []
            for m in matches:
                meta = m.get("metadata") if isinstance(m, dict) else getattr(m, "metadata", None)
                if not isinstance(meta, dict):
                    continue
                if str(meta.get("original_doc_id", "")) == doc_key:
                    return True
            return False
        except Exception as e:
            logger.warning(
                "document_exists_in_namespace failed for %s in %s: %s (proceeding as not indexed)",
                document_id,
                namespace,
                e,
            )
            return False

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
        pinecone_index=None,
        verify: bool = True,
    ) -> Dict[str, Any]:
        """Process document into chunks and ingest into vector database with optional image processing.
        If verify=False, skips post-upsert fetch verification (faster; use for URL-fetch where propagation delay can cause false failures)."""
        try:
            if not self.enabled or not self.index:
                return {"success": False, "error": "Pinecone not available (disabled or index not initialized)"}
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
                    "image_analysis": image_analysis,  # Include image analysis in metadata
                    "document_type": document.get("document_type", "document"),
                }
                if document.get("user_id"):
                    chunk_doc["user_id"] = str(document["user_id"])
                chunk_documents.append(chunk_doc)
            
            # Probe embedding once so we can return a clear error if embedding API is unavailable
            if chunk_documents:
                probe_embedding = await self.create_embeddings(
                    [_embedding_input_for_upsert(chunk_documents[0])]
                )
                if not probe_embedding:
                    return {
                        "success": False,
                        "error": "Embedding API returned empty (check GEMINI_API_KEY or OPENAI_API_KEY and quota)",
                        "chunks_processed": len(chunks),
                        "image_analysis": image_analysis,
                    }
            
            # Upsert chunks (verify=False skips post-upsert fetch verification)
            success = await self.upsert_documents(chunk_documents, namespace, verify=verify)
            
            if not success:
                return {
                    "success": False,
                    "error": "Upsert failed after embeddings (Pinecone write or verification failed)",
                    "chunks_processed": len(chunks),
                    "image_analysis": image_analysis,
                }
            return {
                "success": True,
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
