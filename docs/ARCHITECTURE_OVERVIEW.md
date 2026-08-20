# System Architecture Overview

## Current Architecture Status (February 2026)

This document provides a comprehensive overview of the Security Design Review Assistant system architecture, incorporating recent refactoring improvements and current implementation details.

## Executive Summary

The Security Design Review Assistant has undergone significant architectural improvements to enhance performance, security, and maintainability. The system now features:

- **Refactored Service Architecture**: Eliminated duplicate entry points and circular dependencies
- **Enhanced Database Management**: Proper session lifecycle management with leak detection
- **Comprehensive Data Flow**: Clear separation of concerns with async processing
- **Advanced Security Features**: Multi-layer content protection and audit trails
- **Enterprise Integrations**: Unified adapter pattern for multiple knowledge sources

## High-Level Architecture

```mermaid
graph TB
    subgraph "Presentation Layer"
        WebUI[Web Frontend]
        API[REST API Gateway]
    end
    
    subgraph "Application Layer"
        Routers[API Routers]
        Services[Business Services]
        Security[Security & Moderation]
    end
    
    subgraph "Integration Layer"
        LLM[LLM Services]
        Vector[Vector Database]
        External[External Integrations]
    end
    
    subgraph "Data Layer"
        SQL[(PostgreSQL)]
        Cache[(Redis Cache)]
        Files[File Storage]
    end
    
    WebUI --> API
    API --> Routers
    Routers --> Services
    Services --> Security
    Services --> LLM
    Services --> Vector
    Services --> External
    Services --> SQL
    Services --> Cache
    Services --> Files
```

## Key Architectural Improvements

### 1. Service Layer Refactoring

#### Before Refactoring
- Duplicate main.py files causing confusion
- Circular dependencies between services
- Inconsistent database session management
- Multiple integration managers with different interfaces

#### After Refactoring
- Single entry point: `/backend/app/main.py`
- Clear dependency hierarchy with injection pattern
- Enhanced session management with leak detection
- Unified `IntegrationsManager` with consistent interface

### 2. Database Architecture Enhancements

#### Connection Management
```python
# Enhanced session tracking with proper lifecycle management
_active_sessions: Dict[int, Dict] = {}
_connection_pool_stats = {
    "total_created": 0,
    "total_closed": 0,
    "peak_active": 0,
    "leaks_detected": 0,
    "forced_cleanups": 0
}

# Context manager for automatic cleanup
@contextmanager
def managed_session(session_factory):
    # Automatic session lifecycle management
    # Leak detection and prevention
    # Performance tracking
```

#### Schema Enhancements
- Performance tracking fields in `AnalysisTable`
- Enhanced metadata storage with JSON columns
- Improved indexing strategy for query optimization
- Encrypted credential storage with Fernet encryption

### 3. Security Architecture

#### Multi-Layer Protection
```mermaid
graph LR
    Input[User Input] --> Validation[Input Validation]
    Validation --> PII[PII Detection]
    PII --> Moderation[Content Moderation]
    Moderation --> LLM[LLM Processing]
    LLM --> Filter[Output Filtering]
    Filter --> Response[Safe Response]
    
    classDef security fill:#ffebee
    class Input,Validation,PII,Moderation,LLM,Filter,Response security
```

#### Security Features
- **Content Moderation**: OpenAI omni-moderation with configurable policies
- **PII Protection**: Automatic detection and redaction of sensitive data
- **Encrypted Storage**: All API keys and credentials encrypted at rest
- **Audit Logging**: Complete audit trail with request tracking
- **Session Security**: Proper session lifecycle management

## Service Architecture Details

### Core Services

#### 1. Analysis Service
```python
class AnalysisService:
    """Main analysis orchestrator with enhanced lifecycle management"""
    
    def __init__(self, db: Session, user_id: str = "default"):
        self.db = db
        self.user_id = user_id
        # Dependency injection for sub-services
        self.document_service = DocumentService(db)
        self.knowledge_service = KnowledgeService(db)
        self.integrations_manager = IntegrationsManager()
        self.llm_service = LLMService()
```

#### 2. Integration Manager
```python
class IntegrationsManager:
    """Unified integration management with adapter pattern"""
    
    async def index_document_with_vectorization(self, document, namespace):
        # Document classification
        # Content chunking
        # Vector embedding
        # Pinecone indexing
        # Database storage
```

#### 3. Vector Service
```python
class VectorService:
    """Enhanced vector database operations with caching"""
    
    async def upsert_vectors(self, vectors, namespace):
        # Batch processing
        # Namespace isolation
        # Performance tracking
        # Error handling
```

### Data Flow Patterns

#### 1. Document Analysis Pipeline
```mermaid
sequenceDiagram
    participant UI as Frontend
    participant API as API Gateway
    participant Doc as Document Service
    participant Analysis as Analysis Service
    participant LLM as LLM Service
    participant Vector as Vector Service
    participant DB as Database
    
    UI->>API: Upload Document
    API->>Doc: Process Document
    Doc->>DB: Store Document
    Doc->>Analysis: Trigger Analysis
    Analysis->>LLM: Extract Components
    Analysis->>Vector: Search Knowledge
    Analysis->>LLM: Generate Analysis
    LLM->>Analysis: Return Results
    Analysis->>DB: Store Analysis
    Analysis->>API: Return Results
    API->>UI: Display Analysis
```

#### 2. Chat Interaction Flow
```mermaid
sequenceDiagram
    participant UI as Chat Interface
    participant API as Chat Router
    participant Analysis as Analysis Service
    participant Knowledge as Knowledge Service
    participant LLM as LLM Service
    participant Moderation as Moderation Service
    
    UI->>API: Send Message
    API->>Analysis: Get Context
    Analysis->>Knowledge: Search Knowledge
    Knowledge->>Analysis: Return Results
    Analysis->>LLM: Generate Response
    LLM->>Moderation: Check Safety
    Moderation->>API: Safe Response
    API->>UI: Display Response
```

## Performance Optimizations

### 1. Database Optimizations
- **Connection Pooling**: Enhanced connection management with leak detection
- **Query Optimization**: Strategic indexing for frequently accessed data
- **Session Management**: Proper lifecycle management with automatic cleanup
- **Batch Operations**: Efficient bulk processing for large datasets

### 2. Async Processing
- **Background Tasks**: Analysis processing moved to background workers
- **Non-blocking I/O**: All external API calls use async/await patterns
- **Concurrent Processing**: Multiple integrations processed simultaneously
- **Resource Management**: Proper cleanup of async resources

### 3. Caching Strategy
- **Application Cache**: Frequently accessed data cached in memory
- **Vector Cache**: Pinecone query results cached for performance
- **Integration Cache**: External API responses cached to reduce calls
- **Session Cache**: User session data cached for quick access

## Security Architecture

### 1. Authentication & Authorization

- **Browser**: `POST /api/auth/login` sets an **HttpOnly** JWT cookie; the Next.js app calls same-origin `/api/*` via `frontend/lib/apiClient.ts` (`credentials: 'include'`). Middleware redirects unauthenticated users to `/login`.
- **API clients**: `POST /api/auth/login/token` returns a Bearer token. Claims include `iss`, `aud`, and `tv` (token version; bumped on password change).
- **Optional refresh**: `ENABLE_REFRESH_TOKENS=true` stores opaque refresh tokens in Redis; `POST /api/auth/refresh`.
- **RBAC**: Superuser gates for admin user management; `require_role(...)` helper for role checks. Analyses are **tenant-scoped** by `analyses.user_id`.
- **Transport / headers**: CORS from settings, TrustedHost, optional HSTS, Next.js CSP; rate limits on login and sensitive routes.

### 2. Data Protection
- **Encryption at Rest**: Fernet / MultiFernet (`FERNET_KEY`, optional `FERNET_KEY_PREVIOUS`) for integration credentials and stored API keys
- **Encryption in Transit**: HTTPS/TLS in production deployments
- **PII Redaction**: Automatic detection and redaction hooks
- **Data Minimization**: Only collect necessary data

### 3. Compliance Features
- **Audit Logging**: Append-only `audit_logs` (login, admin user changes, etc.) + request IDs
- **Access Controls**: Superuser admin UI (activate/deactivate users) and role helper
- **Schema migrations**: Alembic (`alembic upgrade head`); legacy ALTER bridge off in production-like envs

## Integration Architecture

### 1. External Service Integration
```mermaid
graph TB
    subgraph "Integration Adapters"
        Confluence[Confluence Adapter]
        Notion[Notion Adapter]
        Jira[Jira Adapter]
    end
    
    subgraph "External Services"
        ConfluenceAPI[Confluence API]
        NotionAPI[Notion API]
        JiraAPI[Jira API]
    end
    
    Manager[Integrations Manager] --> Confluence
    Manager --> Notion
    Manager --> Jira
    
    Confluence --> ConfluenceAPI
    Notion --> NotionAPI
    Jira --> JiraAPI
```

### 2. Knowledge Management
- **Unified Search**: Single search interface across all sources
- **Document Classification**: Automatic categorization and relevance scoring
- **Vector Indexing**: Semantic search with embeddings
- **Custom Sources**: User-defined knowledge bases

## Monitoring & Observability

### Health and metrics
- **`GET /health/live`** — liveness (no DB)
- **`GET /health/ready`** — readiness (DB required; Redis/vector reported)
- **`GET /metrics`** — Prometheus text exposition
- Optional **OpenTelemetry** when `ENABLE_OTEL=true` and OTEL packages are installed

### Request Tracking
```python
# Unique request ID generation and tracking
request_id = f"req_{int(time.time() * 1000)}_{str(uuid.uuid4())[:8]}"
set_request_id(request_id)

# Comprehensive request logging
logger.info(f"API Request Started: {request.method} {request.url.path}", {
    "request_id": request_id,
    "method": request.method,
    "path": request.url.path,
    "client_host": request.client.host,
    "user_agent": request.headers.get("user-agent"),
    "timestamp": datetime.utcnow().isoformat()
})
```

### 2. Performance Monitoring
- **Response Time Tracking**: Request duration measurement
- **Database Metrics**: Connection pool and query performance
- **Error Tracking**: Comprehensive error logging and alerting
- **Resource Monitoring**: Memory and CPU usage tracking

### 3. Health Checks
```python
@app.get("/health")
async def health_check():
    """Comprehensive health check endpoint"""
    db_status = get_db_status()
    return {
        "status": "healthy",
        "database": db_status,
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.1.0"
    }
```

## Deployment Architecture

### 1. Containerization
```yaml
# Docker Compose configuration
services:
  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      - NODE_ENV=production
  
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=${DATABASE_URL}
      - OPENAI_API_KEY=${OPENAI_API_KEY}
    depends_on:
      - postgres
      - redis
  
  postgres:
    image: postgres:15
    environment:
      - POSTGRES_DB=${DB_NAME}
      - POSTGRES_USER=${DB_USER}
      - POSTGRES_PASSWORD=${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
```

### 2. Scalability Considerations
- **Horizontal Scaling**: Stateless services for easy scaling
- **Load Balancing**: Multiple backend instances support
- **Database Scaling**: Read replicas for query performance
- **Caching Layer**: Redis for distributed caching

## Future Architecture Roadmap

### Short-term Improvements (1-3 months)
1. **Microservices Migration**: Gradual migration to microservices architecture
2. **Event Streaming**: Kafka/RabbitMQ for async event processing
3. **Advanced Caching**: Multi-layer caching strategy
4. **API Gateway**: Dedicated API gateway with rate limiting

### Medium-term Enhancements (3-6 months)
1. **Real-time Features**: WebSocket support for real-time updates
2. **Machine Learning**: Custom ML models for document classification
3. **Advanced Analytics**: Comprehensive analytics dashboard
4. **Multi-tenant Support**: Full multi-tenant architecture

### Long-term Vision (6-12 months)
1. **Cloud Native**: Full cloud-native deployment
2. **Edge Computing**: Edge processing for improved performance
3. **AI Integration**: Advanced AI features and automation
4. **Global Deployment**: Multi-region deployment strategy

## Conclusion

The Security Design Review Assistant now features a robust, scalable, and secure architecture that supports enterprise-grade requirements. The recent refactoring has addressed technical debt, improved performance, and established a solid foundation for future development.

Key achievements:
- ✅ Eliminated architectural debt and duplicate code
- ✅ Enhanced security with multi-layer protection
- ✅ Improved performance with async processing
- ✅ Established clear separation of concerns
- ✅ Implemented comprehensive monitoring and observability

The architecture is now well-positioned to support future growth and feature development while maintaining high standards of security, performance, and maintainability.
