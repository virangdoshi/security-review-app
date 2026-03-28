# Database Schema and Relationships

## Overview

This document provides comprehensive database relationship diagrams and schema documentation for the Security Design Review Assistant system, reflecting the current database structure after recent enhancements.

## Database Relationship Diagram

```mermaid
erDiagram
    %% Core Entity Tables
    DocumentTable {
        string id PK
        string filename
        string document_type
        text content
        string file_path
        datetime uploaded_at
        integer size_bytes
        string status
        string source_url
    }

    AnalysisTable {
        string id PK
        string document_id FK
        datetime timestamp
        string status
        json components
        json threats
        json findings
        json detailed_risks
        json gap_analysis
        json summary
        float confidence_score
        json analysis_metadata
        text raw_llm_output
        datetime started_at
        datetime completed_at
        float duration_seconds
        float processing_duration_seconds
        float setup_duration_seconds
    }

    %% User Management Tables
    UserTable {
        string id PK
        string email UK
        string name
        string role
        datetime created_at
        datetime last_login
    }

    ChatSessionTable {
        string id PK
        string user_id FK
        datetime created_at
        datetime last_activity
        json analysis_context
    }

    ChatMessageTable {
        string id PK
        string session_id FK
        string role
        text content
        datetime timestamp
        json analysis_context
    }

    %% Knowledge Management Tables
    KnowledgeSourceTable {
        string id PK
        string name
        string type
        string url
        string source_type
        datetime last_updated
        string status
    }

    CustomKnowledgeSourceTable {
        string id PK
        string user_id FK
        string name
        text description
        string source_type
        text content
        string url
        json tags
        string security_category
        boolean is_active
        datetime created_at
        datetime updated_at
        datetime indexed_at
        json vector_ids
    }

    %% Integration Tables
    IntegrationCredentialsTable {
        string id PK
        string integration_name
        string integration_type
        text encrypted_credentials
        boolean is_active
        datetime created_at
        datetime updated_at
        datetime last_tested
        string connection_status
        json test_results
    }

    IntegrationStateTable {
        string integration_name PK
        string integration_type
        boolean is_active
        datetime last_connected
        integer document_count
        datetime last_sync
        string sync_status
        text sync_error
        json integration_metadata
    }

    DocumentIndexTable {
        string id PK
        string integration_name FK
        string source_document_id
        string title
        string content_hash
        datetime indexed_at
        datetime last_updated
        string vector_id
        json document_metadata
        boolean is_active
    }

    %% Configuration and Settings Tables
    ThreatModelConfigTable {
        string id PK
        string user_id FK
        string threat_model
        boolean is_enabled
        json config
        datetime created_at
        datetime updated_at
    }

    UserSettingsTable {
        string id PK
        string user_id FK
        string setting_key
        string setting_value
        datetime created_at
        datetime updated_at
    }

    UserApiKeysTable {
        string id PK
        string user_id FK
        string provider
        text encrypted_api_key
        string key_name
        boolean is_active
        datetime created_at
        datetime last_used
        integer usage_count
    }

    SystemSettingsTable {
        string setting_key PK
        text setting_value
        datetime created_at
        datetime updated_at
    }

    %% Feedback and Analytics Tables
    FeedbackTable {
        string id PK
        string finding_id
        string session_id FK
        string feedback_type
        text comment
        datetime timestamp
    }

    %% Relationships
    DocumentTable ||--o{ AnalysisTable : "has_analyses"
    UserTable ||--o{ ChatSessionTable : "has_sessions"
    UserTable ||--o{ CustomKnowledgeSourceTable : "owns_knowledge"
    UserTable ||--o{ ThreatModelConfigTable : "has_configs"
    UserTable ||--o{ UserSettingsTable : "has_settings"
    UserTable ||--o{ UserApiKeysTable : "has_api_keys"
    
    ChatSessionTable ||--o{ ChatMessageTable : "has_messages"
    ChatSessionTable ||--o{ FeedbackTable : "receives_feedback"
    
    IntegrationCredentialsTable ||--|| IntegrationStateTable : "configures"
    IntegrationStateTable ||--o{ DocumentIndexTable : "indexes_documents"
    
    KnowledgeSourceTable }o--|| DocumentIndexTable : "references"
```

## Detailed Table Relationships

### 1. Document Analysis Flow
```mermaid
graph LR
    Document[DocumentTable] --> Analysis[AnalysisTable]
    Analysis --> Components[components JSON]
    Analysis --> Threats[threats JSON]
    Analysis --> Findings[findings JSON]
    Analysis --> Risks[detailed_risks JSON]
    Analysis --> Gap[gap_analysis JSON]
    Analysis --> Summary[summary JSON]
    Analysis --> Metadata[analysis_metadata JSON]
    
    classDef entity fill:#e3f2fd
    classDef data fill:#f3e5f5
    class Document,Analysis entity
    class Components,Threats,Findings,Risks,Gap,Summary,Metadata data
```

### 2. User Management Flow
```mermaid
graph TB
    User[UserTable] --> Session[ChatSessionTable]
    User --> Knowledge[CustomKnowledgeSourceTable]
    User --> Config[ThreatModelConfigTable]
    User --> Settings[UserSettingsTable]
    User --> APIKeys[UserApiKeysTable]
    
    Session --> Messages[ChatMessageTable]
    Session --> Feedback[FeedbackTable]
    
    classDef user fill:#e8f5e8
    classDef related fill:#fff3e0
    class User user
    class Session,Knowledge,Config,Settings,APIKeys,Messages,Feedback related
```

### 3. Integration Management Flow
```mermaid
graph LR
    Creds[IntegrationCredentialsTable] --> State[IntegrationStateTable]
    State --> Index[DocumentIndexTable]
    Index --> Source[KnowledgeSourceTable]
    
    classDef integration fill:#fce4ec
    class Creds,State,Index,Source integration
```

## Schema Evolution and Migration History

### Recent Enhancements (Post-Refactoring)

#### Performance Tracking Fields
```sql
-- Added to AnalysisTable
ALTER TABLE analyses ADD COLUMN started_at TIMESTAMP;
ALTER TABLE analyses ADD COLUMN completed_at TIMESTAMP;
ALTER TABLE analyses ADD COLUMN duration_seconds FLOAT;
ALTER TABLE analyses ADD COLUMN processing_duration_seconds FLOAT;
ALTER TABLE analyses ADD COLUMN setup_duration_seconds FLOAT;
```

#### Enhanced Analysis Storage
```sql
-- Added to AnalysisTable
ALTER TABLE analyses ADD COLUMN raw_llm_output TEXT;
ALTER TABLE analyses ADD COLUMN detailed_risks JSON;
ALTER TABLE analyses ADD COLUMN analysis_metadata JSON;
```

#### Integration Enhancements
```sql
-- Added to IntegrationCredentialsTable
ALTER TABLE integration_credentials ADD COLUMN last_tested TIMESTAMP;
ALTER TABLE integration_credentials ADD COLUMN connection_status VARCHAR(50);
ALTER TABLE integration_credentials ADD COLUMN test_results JSON;

-- Added to IntegrationStateTable
ALTER TABLE integration_states ADD COLUMN sync_error TEXT;
ALTER TABLE integration_states ADD COLUMN integration_metadata JSON;
```

## Data Integrity Constraints

### Primary Key Relationships
- **DocumentTable.id** → **AnalysisTable.document_id** (One-to-Many)
- **UserTable.id** → **ChatSessionTable.user_id** (One-to-Many)
- **ChatSessionTable.id** → **ChatMessageTable.session_id** (One-to-Many)
- **UserTable.id** → **CustomKnowledgeSourceTable.user_id** (One-to-Many)
- **IntegrationStateTable.integration_name** → **DocumentIndexTable.integration_name** (One-to-Many)

### Unique Constraints
- **UserTable.email** - Unique email addresses
- **IntegrationCredentialsTable.integration_name** - Unique integration names
- **UserSettingsTable.(user_id, setting_key)** - Composite unique for user settings

### Foreign Key Constraints
- All foreign key relationships maintain referential integrity
- Cascading deletes configured for dependent records
- ON UPDATE CASCADE for primary key changes

## Indexing Strategy

### Primary Indexes
```sql
-- Document Table Indexes
CREATE INDEX idx_documents_type ON documents(document_type);
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_uploaded_at ON documents(uploaded_at);

-- Analysis Table Indexes
CREATE INDEX idx_analyses_document_id ON analyses(document_id);
CREATE INDEX idx_analyses_status ON analyses(status);
CREATE INDEX idx_analyses_timestamp ON analyses(timestamp);
CREATE INDEX idx_analyses_started_at ON analyses(started_at);

-- Chat Session Indexes
CREATE INDEX idx_chat_sessions_user_id ON chat_sessions(user_id);
CREATE INDEX idx_chat_sessions_last_activity ON chat_sessions(last_activity);

-- Chat Message Indexes
CREATE INDEX idx_chat_messages_session_id ON chat_messages(session_id);
CREATE INDEX idx_chat_messages_timestamp ON chat_messages(timestamp);
```

### Performance Indexes
```sql
-- Integration Performance Indexes
CREATE INDEX idx_integration_states_sync_status ON integration_states(sync_status);
CREATE INDEX idx_integration_states_last_sync ON integration_states(last_sync);

-- Document Index Performance
CREATE INDEX idx_document_indices_integration_name ON document_indices(integration_name);
CREATE INDEX idx_document_indices_content_hash ON document_indices(content_hash);
CREATE INDEX idx_document_indices_indexed_at ON document_indices(indexed_at);

-- User Performance Indexes
CREATE INDEX idx_user_api_keys_provider ON user_api_keys(provider);
CREATE INDEX idx_user_api_keys_is_active ON user_api_keys(is_active);
```

## JSON Schema Definitions

### Analysis Components Schema
```json
{
  "type": "object",
  "properties": {
    "system_components": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "name": {"type": "string"},
          "type": {"type": "string"},
          "description": {"type": "string"},
          "security_relevance": {"type": "number", "minimum": 0, "maximum": 10}
        }
      }
    },
    "data_flows": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "source": {"type": "string"},
          "destination": {"type": "string"},
          "data_type": {"type": "string"},
          "protocol": {"type": "string"}
        }
      }
    }
  }
}
```

### Threat Analysis Schema
```json
{
  "type": "object",
  "properties": {
    "threats": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "id": {"type": "string"},
          "title": {"type": "string"},
          "description": {"type": "string"},
          "category": {"type": "string"},
          "severity": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
          "likelihood": {"type": "string", "enum": ["low", "medium", "high"]},
          "impact": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
          "mitigation": {"type": "string"},
          "references": {"type": "array", "items": {"type": "string"}}
        }
      }
    }
  }
}
```

### Security Findings Schema
```json
{
  "type": "object",
  "properties": {
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "id": {"type": "string"},
          "title": {"type": "string"},
          "description": {"type": "string"},
          "category": {"type": "string"},
          "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
          "recommendation": {"type": "string"},
          "evidence": {"type": "array", "items": {"type": "string"}},
          "compliance_mapping": {
            "type": "object",
            "properties": {
              "standards": {"type": "array", "items": {"type": "string"}},
              "controls": {"type": "array", "items": {"type": "string"}}
            }
          }
        }
      }
    }
  }
}
```

## Security Considerations

### Data Encryption
- **IntegrationCredentialsTable.encrypted_credentials** - Fernet encryption
- **UserApiKeysTable.encrypted_api_key** - Fernet encryption
- All sensitive data encrypted at rest using AES-256

### Access Control
- Row-level security for user-specific data
- Role-based access control through UserTable.role
- Session-based authentication for chat operations

### Audit Trail
- All tables include created_at/updated_at timestamps
- AnalysisTable includes raw_llm_output for audit purposes
- FeedbackTable tracks user interactions with findings

## Performance Optimization

### Connection Pooling
- Database connections managed through SQLAlchemy connection pool
- Session lifecycle tracking with leak detection
- Automatic cleanup of abandoned sessions

### Query Optimization
- Indexed foreign key relationships
- JSON columns with GIN indexes for complex queries
- Partitioning strategy for large analysis tables

### Caching Strategy
- Application-level caching for frequently accessed data
- Vector database caching for semantic search results
- Integration state caching to reduce API calls

## Backup and Recovery

### Critical Data Tables
1. **DocumentTable** - Uploaded documents and content
2. **AnalysisTable** - Security analysis results
3. **UserTable** - User accounts and authentication
4. **IntegrationCredentialsTable** - Encrypted integration credentials

### Backup Strategy
- Daily full backups of all tables
- Incremental backups for high-volume tables (AnalysisTable, ChatMessageTable)
- Point-in-time recovery capability
- Cross-region backup replication

### Recovery Procedures
- Priority recovery order: User data → Integration credentials → Documents → Analyses
- Verification procedures for data integrity
- Rollback capabilities for failed migrations

This database schema provides a robust foundation for the Security Design Review Assistant with proper normalization, security controls, and performance optimizations.
