# System Architecture and Data Flow

## Overview

This document provides comprehensive data flow diagrams and database relationship diagrams for the Security Design Review Assistant system, reflecting the current architecture after the recent refactoring.

## Data Flow Diagram

```mermaid
graph TB
    %% Frontend Components
    subgraph "Frontend (Next.js)"
        UI[User Interface]
        Upload[File Upload Component]
        ChatUI[Chat Interface]
        AnalysisUI[Analysis Results]
        SettingsUI[Settings Management]
    end

    %% API Gateway
    subgraph "API Layer (FastAPI)"
        Gateway[API Gateway]
        Auth[Authentication Middleware]
        RateLimit[Rate Limiting]
        Logging[Request Logging]
        Security[Security Headers]
    end

    %% Router Layer
    subgraph "Router Layer"
        AnalysisRouter[/api/analysis]
        ChatRouter[/api/chat]
        DocsRouter[/api/documents]
        KnowledgeRouter[/api/knowledge]
        IntegrationsRouter[/api/integrations]
        SettingsRouter[/api/settings]
        ExportRouter[/api/export]
    end

    %% Service Layer
    subgraph "Service Layer"
        AnalysisService[Analysis Service]
        LLMService[LLM Service]
        VectorService[Vector Service]
        KnowledgeService[Knowledge Service]
        DocumentService[Document Service]
        IntegrationManager[Integrations Manager]
        PIIService[PII Service]
        ModerationService[Moderation Service]
        CustomKnowledgeService[Custom Knowledge Service]
    end

    %% External Integrations
    subgraph "External Services"
        OpenAI[OpenAI API]
        Anthropic[Anthropic API]
        Pinecone[Pinecone Vector DB]
        Confluence[Confluence API]
        Notion[Notion API]
        SharePoint[SharePoint API]
        Jira[Jira API]
    end

    %% Database Layer
    subgraph "Database Layer (PostgreSQL)"
        MainDB[(Main Database)]
        ConnectionPool[Connection Pool]
        SessionManager[Session Manager]
    end

    %% Data Flow Connections
    UI --> Gateway
    Upload --> Gateway
    ChatUI --> Gateway
    AnalysisUI --> Gateway
    SettingsUI --> Gateway

    Gateway --> Auth
    Auth --> RateLimit
    RateLimit --> Logging
    Logging --> Security
    Security --> AnalysisRouter
    Security --> ChatRouter
    Security --> DocsRouter
    Security --> KnowledgeRouter
    Security --> IntegrationsRouter
    Security --> SettingsRouter
    Security --> ExportRouter

    %% Analysis Flow
    AnalysisRouter --> AnalysisService
    AnalysisService --> LLMService
    AnalysisService --> VectorService
    AnalysisService --> KnowledgeService
    AnalysisService --> DocumentService
    AnalysisService --> PIIService
    AnalysisService --> ModerationService

    %% Chat Flow
    ChatRouter --> AnalysisService
    ChatRouter --> KnowledgeService

    %% Document Flow
    DocsRouter --> DocumentService
    DocumentService --> AnalysisService

    %% Knowledge Flow
    KnowledgeRouter --> KnowledgeService
    KnowledgeRouter --> CustomKnowledgeService

    %% Integrations Flow
    IntegrationsRouter --> IntegrationManager
    IntegrationManager --> VectorService

    %% Settings Flow
    SettingsRouter --> KnowledgeService
    SettingsRouter --> CustomKnowledgeService

    %% Export Flow
    ExportRouter --> AnalysisService
    ExportRouter --> KnowledgeService

    %% External Service Connections
    LLMService --> OpenAI
    LLMService --> Anthropic
    VectorService --> Pinecone
    IntegrationManager --> Confluence
    IntegrationManager --> Notion
    IntegrationManager --> SharePoint
    IntegrationManager --> Jira

    %% Database Connections
    AnalysisService --> MainDB
    LLMService --> MainDB
    VectorService --> MainDB
    KnowledgeService --> MainDB
    DocumentService --> MainDB
    IntegrationManager --> MainDB
    PIIService --> MainDB
    ModerationService --> MainDB
    CustomKnowledgeService --> MainDB

    %% Database Management
    MainDB --> ConnectionPool
    ConnectionPool --> SessionManager

    %% Styling
    classDef frontend fill:#e1f5fe
    classDef api fill:#f3e5f5
    classDef service fill:#e8f5e8
    classDef external fill:#fff3e0
    classDef database fill:#fce4ec

    class UI,Upload,ChatUI,AnalysisUI,SettingsUI frontend
    class Gateway,Auth,RateLimit,Logging,Security api
    class AnalysisRouter,ChatRouter,DocsRouter,KnowledgeRouter,IntegrationsRouter,SettingsRouter,ExportRouter api
    class AnalysisService,LLMService,VectorService,KnowledgeService,DocumentService,IntegrationManager,PIIService,ModerationService,CustomKnowledgeService service
    class OpenAI,Anthropic,Pinecone,Confluence,Notion,SharePoint,Jira external
    class MainDB,ConnectionPool,SessionManager database
```

## Key Data Flow Patterns

### 1. Document Analysis Flow
1. **Upload**: User uploads document via UI → API Gateway → Documents Router
2. **Processing**: Document Service processes and stores in database
3. **Analysis**: Analysis Service coordinates LLM calls, vector search, and knowledge retrieval
4. **Storage**: Results stored with performance metrics and metadata
5. **Response**: Structured analysis results returned to frontend

### 2. Chat Interaction Flow
1. **Query**: User sends chat message → Chat Router
2. **Context**: Analysis Service retrieves relevant analysis context
3. **Knowledge**: Knowledge Service searches custom sources and integrations
4. **LLM**: LLM Service generates contextual response
5. **Response**: Moderated response returned to chat interface

### 3. Integration Synchronization Flow
1. **Authentication**: Integration Manager handles credential validation
2. **Document Fetch**: Retrieves documents from external sources
3. **Classification**: Document Classifier categorizes and scores relevance
4. **Vectorization**: Vector Service creates embeddings and stores in Pinecone
5. **Indexing**: Document indices created and maintained in database

### 4. Knowledge Management Flow
1. **Custom Sources**: Users add custom knowledge via Settings Router
2. **Processing**: Custom Knowledge Service processes and chunks content
3. **Embedding**: Vector Service creates semantic embeddings
4. **Storage**: Stored in both Pinecone (vectors) and PostgreSQL (metadata)
5. **Retrieval**: Knowledge Service provides unified search across all sources

## Security and Compliance Flow

### Content Moderation Pipeline
```mermaid
graph LR
    Input[User Input] --> PII[PII Detection]
    PII --> Redaction[Data Redaction]
    Redaction --> Moderation[Content Moderation]
    Moderation --> LLM[LLM Processing]
    LLM --> OutputFilter[Output Filtering]
    OutputFilter --> Response[Safe Response]
    
    classDef security fill:#ffebee
    class Input,PII,Redaction,Moderation,LLM,OutputFilter,Response security
```

### Database Session Management
```mermaid
graph TB
    Request[API Request] --> SessionGen[Session Generator]
    SessionGen --> Session[Database Session]
    Session --> Operations[Database Operations]
    Operations --> Commit[Commit/Rollback]
    Commit --> Cleanup[Session Cleanup]
    Cleanup --> Tracking[Session Tracking]
    Tracking --> Close[Session Close]
    
    classDef db fill:#e8eaf6
    class Request,SessionGen,Session,Operations,Commit,Cleanup,Tracking,Close db
```

## Performance Monitoring Flow

### Request Lifecycle Tracking
```mermaid
graph LR
    Start[Request Start] --> ID[Assign Request ID]
    ID --> Log[Request Logging]
    Log --> Process[Request Processing]
    Process --> Metrics[Performance Metrics]
    Metrics --> Response[Response Generation]
    Response --> End[Request End]
    
    classDef monitoring fill:#f1f8e9
    class Start,ID,Log,Process,Metrics,Response,End monitoring
```

## Error Handling and Recovery Flow

### Exception Handling Pipeline
```mermaid
graph TB
    Error[Exception Occurs] --> Context[Error Context Collection]
    Context --> Logging[Structured Logging]
    Logging --> Cleanup[Resource Cleanup]
    Cleanup --> Response[Error Response]
    Response --> Monitoring[Error Monitoring]
    
    classDef error fill:#ffebee
    class Error,Context,Logging,Cleanup,Response,Monitoring error
```

## Data Flow Characteristics

### High-Performance Features
- **Async Processing**: All I/O operations use async/await patterns
- **Connection Pooling**: Database connections managed with pooling and leak detection
- **Vector Caching**: Pinecone queries cached for frequently accessed content
- **Background Tasks**: Analysis processing moved to background workers
- **Rate Limiting**: API endpoints protected with configurable rate limits

### Security Features
- **Request Tracking**: Unique request IDs for audit trails
- **Content Sanitization**: PII detection and redaction
- **Moderation Pipeline**: Multi-layer content safety checks
- **Encrypted Storage**: Credentials encrypted at rest
- **Session Management**: Proper database session lifecycle management

### Reliability Features
- **Circuit Breakers**: External API calls with timeout and retry logic
- **Graceful Degradation**: System continues operating when optional services fail
- **Health Checks**: Comprehensive health monitoring
- **Resource Cleanup**: Automatic cleanup of sessions and connections
- **Error Recovery**: Structured error handling with detailed logging

## Technology Stack Integration

### Frontend to Backend Communication
- **Protocol**: HTTP/HTTPS with REST API design
- **Authentication**: JWT tokens with secure cookie handling
- **Data Format**: JSON with structured error responses
- **Real-time**: WebSocket support for future real-time features

### Backend Service Communication
- **Internal APIs**: Service-to-service communication via dependency injection
- **External APIs**: HTTP clients with retry logic and error handling
- **Database**: SQLAlchemy ORM with connection pooling
- **Vector Database**: Pinecone client with namespace isolation

### Integration Architecture
- **Adapter Pattern**: Consistent interface across different integration types
- **Factory Pattern**: Dynamic integration instantiation based on type
- **Observer Pattern**: Event-driven updates for integration status
- **Strategy Pattern**: Pluggable authentication mechanisms per integration

This data flow architecture ensures high performance, security, and reliability while maintaining clean separation of concerns and enabling easy extension of functionality.
