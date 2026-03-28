# Security Design Review Assistant

An AI-powered automated security architecture review system that leverages multiple LLMs with comprehensive threat modeling, RAG, and enterprise-grade moderation to provide instant, standardized feedback on design documents and PRDs. Enhanced with intelligent integrations, custom knowledge sources, and advanced security analysis.

## 🌟 Key Features

### 🔍 **Advanced Security Analysis**
- **Multi-Model Threat Analysis**: STRIDE, PASTA, DREAD, TRIKE, VAST, OCTAVE frameworks
- **Automated Component Extraction**: Identifies databases, APIs, queues, and other system components
- **Configurable Threat Modeling**: Enable/disable specific models with custom weights
- **Policy Enforcement**: Checks against internal security policies and external standards
- **Gap Analysis**: Identifies missing security requirements and unclear specifications
- **Confidence Scoring**: Provides confidence levels for analysis results
- **Context-Aware Findings**: Enhanced with company-specific integrations and custom knowledge sources

### 🤖 **Advanced AI Capabilities**
- **Multiple LLM Support**: OpenAI GPT-4o-mini and Anthropic Claude 3.5 Sonnet
- **User API Key Management**: Secure, encrypted storage of personal API keys
- **Comprehensive Moderation**: OpenAI omni-moderation with industry-standard guardrails
- **Retrieval-Augmented Generation (RAG)**: Context-aware responses using vector database
- **PII Protection**: Automatic detection and redaction of sensitive information
- **Cited Evidence**: Every finding references source policies and standards
- **Engineering Context**: Enhanced with company-specific technical documentation

### 📚 **Enterprise Knowledge Management**
- **Custom Knowledge Sources**: Add OWASP Top 10, ASVS, NIST CSF, ISO 27001 standards
- **Vector Database Integration**: Real Pinecone indexing with semantic search
- **Predefined Templates**: Industry-standard security frameworks ready to use
- **User-Specific Knowledge**: Personal knowledge base with full CRUD operations
- **Automatic Indexing**: Content chunking and embedding for efficient search
- **Multi-Source Search**: Unified search across integrations, custom sources, and vector DB

### 📚 **Enterprise Integrations**
- **Multi-Platform Support**: Confluence, Notion, SharePoint integration
- **Smart Document Classification**: Automatically categorizes PRDs, design docs, architecture diagrams
- **Security Relevance Scoring**: Prioritizes security-relevant documents (0-10 scale)
- **Component & Technology Extraction**: Identifies technologies, components, and security controls
- **Compliance Standard Mapping**: Maps to GDPR, SOC2, ISO27001, PCI-DSS requirements
- **Cross-Source Search**: Unified search across all connected integrations
- **Persistent Connections**: Integration state survives server restarts

### 🛡️ **Enterprise Security & Compliance**
- **Content Moderation**: OpenAI omni-moderation with configurable policies
- **Input Validation**: PII detection, injection prevention, data leakage protection
- **Output Filtering**: Post-processing of LLM responses for safety
- **Audit Logging**: Complete moderation event tracking and analytics
- **User-Specific Policies**: Per-user moderation configurations
- **Fail-Safe Mechanisms**: System continues operating if moderation fails
- **Industry Standards**: OWASP, NIST, ISO compliance built-in

### 💬 **Interactive Chat Interface**
- **Follow-up Questions**: Ask detailed questions about analysis results
- **Context-Aware Responses**: Chat understands your specific analysis context
- **Integrations Chat**: Query company policies and standards directly
- **Moderated Conversations**: Real-time content safety in chat interactions
- **Export Capabilities**: Save conversations and findings
- **Multi-Source Context**: Chat leverages all knowledge sources for responses

### 📄 **Document Processing**
- **PDF Support**: Extract and analyze PDF design documents
- **Markdown Support**: Process Markdown-based specifications
- **File Upload**: Drag-and-drop interface with progress tracking
- **Content Classification**: Automatic document type identification
- **Integrations Selection**: Choose documents from connected Confluence/Notion/SharePoint
- **Secure Processing**: All inputs pass through moderation guardrails

### 📊 **Analytics & Metrics**
- **Comprehensive Dashboard**: Security analysis metrics and trends
- **Threat Analytics**: Track threat patterns across analyses
- **Integration Statistics**: Monitor knowledge source usage
- **Moderation Metrics**: Track content safety events
- **User Analytics**: Per-user usage patterns and preferences
- **Performance Monitoring**: System health and response times

### 🔧 **Developer Features**
- **API-First Architecture**: RESTful APIs for all functionality
- **Webhook Support**: Integration with external systems
- **Custom Policies**: Configurable moderation and analysis policies
- **Database Persistence**: PostgreSQL with encrypted credential storage
- **Docker Support**: Containerized deployment with Docker Compose
- **Environment Configuration**: Flexible configuration management

## 🏗️ Technology Stack

- **Frontend**: Next.js 14 with React 18 and TailwindCSS
- **Backend**: FastAPI with Python 3.12+ and async/await patterns
- **Vector Database**: Pinecone for RAG and semantic search with namespace isolation
- **Database**: PostgreSQL with enhanced session management and connection pooling
- **LLM Integration**: OpenAI GPT-4o-mini and Anthropic Claude 3.5 Sonnet with fallback support
- **Moderation**: OpenAI omni-moderation with custom guardrails and PII protection
- **File Processing**: PDF and Markdown parsing with metadata extraction and classification
- **Knowledge Integration**: Confluence, Notion, SharePoint APIs with unified adapter pattern
- **Document Classification**: Intelligent engineering document categorization with security scoring
- **Containerization**: Docker and Docker Compose for deployment with health checks
- **Threat Modeling**: Multiple industry-standard frameworks (STRIDE, PASTA, DREAD, TRIKE, VAST, OCTAVE)
- **API Key Management**: Secure user-provided API key storage with Fernet encryption
- **Performance Monitoring**: Request tracking, session management, and comprehensive logging
- **Security**: Content moderation, PII redaction, encrypted storage, and audit trails

## Quick Start

### Prerequisites
- Docker and Docker Compose (for full stack)
- Node.js 18+ (for frontend only)
- Python 3.11+ (for backend only)

### 🎭 Mock Mode (UI Demo - No APIs Required)

**Perfect for exploring the UI and functionality without setup!**

1. Clone the repository
2. Run the mock launcher:
   ```bash
   ./start-mock.sh
   ```

3. Open http://localhost:3000 and toggle "🎭 Mock Mode" in the UI

**Mock Mode Features:**
- ✅ Complete UI flow demonstration
- ✅ Simulated file upload and analysis
- ✅ Interactive chat with pre-programmed responses
- ✅ Realistic security findings and recommendations
- ✅ No API keys or backend services needed

### Using Docker (Recommended)

1. Clone the repository
2. Copy `.env.example` to `.env` and fill in your API keys:
   ```bash
   cp .env.example .env
   ```
   
3. Run the startup script:
   ```bash
   ./start.sh
   ```

4. Access the application at http://localhost:3000

### Manual Setup

#### Frontend Only (Mock Mode Available)
```bash
cd frontend
npm install
npm run dev
# Visit http://localhost:3000 and enable Mock Mode
```

#### Backend Setup
```bash
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

#### Database Setup
```bash
# Initialize database with all new tables
cd backend
python3 init_db.py
```

#### Environment Configuration
```bash
# Copy environment files
cp .env.example .env
cp .env.example .env.local

# Configure your API keys
# OpenAI (required for moderation and LLM)
OPENAI_API_KEY=your_openai_api_key_here

# Anthropic (optional)
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Vector Database (for RAG)
PINECONE_API_KEY=your_pinecone_api_key_here
PINECONE_ENVIRONMENT=your_pinecone_environment

# Default LLM provider
DEFAULT_LLM_PROVIDER=openai
```

## 📚 Documentation

### 🚀 Getting Started
- **[Quick Start Guide](docs/QUICK_START.md)** - Get running in 5 minutes
- **[Complete Usage Guide](docs/USAGE_GUIDE.md)** - Comprehensive feature documentation
- **[Installation Guide](docs/INSTALLATION.md)** - Detailed setup instructions
- **[New Features Guide](docs/NEW_FEATURES_GUIDE.md)** - Latest features documentation

### 🏗️ Architecture & System Design
- **[Architecture Overview](docs/ARCHITECTURE_OVERVIEW.md)** - Complete system architecture and design patterns
- **[Data Flow Diagram](docs/DATA_FLOW_DIAGRAM.md)** - Complete system data flow with Mermaid diagrams
- **[Database Relationships](docs/DATABASE_RELATIONSHIPS.md)** - Database schema and relationship diagrams
- **[Architectural Refactoring Summary](docs/ARCHITECTURAL_REFACTORING_SUMMARY.md)** - Recent architectural changes and improvements

### 🔧 Configuration & Setup
- **[Integrations Setup](docs/KNOWLEDGE_BASE_SETUP.md)** - Confluence, Notion, SharePoint integration
- **[Custom Knowledge Sources](docs/CUSTOM_KNOWLEDGE_GUIDE.md)** - Add OWASP, ASVS, NIST standards
- **[API Key Management](docs/API_KEY_GUIDE.md)** - User API key configuration
- **[Moderation Configuration](docs/MODERATION_GUIDE.md)** - Content safety and policies
- **[Threat Modeling Guide](docs/THREAT_MODELING_GUIDE.md)** - Multi-framework threat analysis
- **[Environment Configuration](docs/CONFIGURATION.md)** - Environment variables and settings
- **[Docker Deployment](docs/DOCKER_SETUP.md)** - Container deployment guide

### 📖 Feature Guides
- **[Security Analysis Guide](docs/SECURITY_ANALYSIS_GUIDE.md)** - Understanding analysis features
- **[Chat Interface Guide](docs/CHAT_INTERFACE_GUIDE.md)** - Master the chat interface
- **[Document Classification](docs/DOCUMENT_CLASSIFICATION.md)** - Engineering document types
- **[Export Guide](docs/EXPORT_GUIDE.md)** - PDF/DOCX export and customization
- **[Metrics Dashboard Guide](docs/METRICS_GUIDE.md)** - Analytics and trends usage
- **[Confluence Integration Guide](docs/CONFLUENCE_INTEGRATION_GUIDE.md)** - Save analysis to Confluence
- **[Jira Integration Guide](docs/JIRA_INTEGRATION_GUIDE.md)** - Create tickets for findings

### 🛠️ Advanced Topics
- **[API Documentation](docs/API_REFERENCE.md)** - REST API reference
- **[Troubleshooting](docs/TROUBLESHOOTING.md)** - Common issues and solutions
- **[Best Practices](docs/BEST_PRACTICES.md)** - Security review recommendations
- **[FAQ](docs/FAQ.md)** - Frequently asked questions

### 📊 Examples & Templates
- **[Example Analyses](docs/EXAMPLES.md)** - Sample security reviews
- **[Integration Examples](docs/INTEGRATION_EXAMPLES.md)** - Integrations examples
- **[Custom Rules](docs/CUSTOM_RULES.md)** - Create custom analysis rules
- **[Threat Modeling Examples](docs/THREAT_MODELING_EXAMPLES.md)** - Multi-framework examples
- **[Knowledge Source Templates](docs/KNOWLEDGE_TEMPLATES.md)** - Pre-built security standards

## 🔒 Security Features

### 🛡️ Content Safety & Moderation
- **OpenAI Omni-Moderation**: Industry-standard content safety with configurable policies
- **Multi-Layer Protection**: Input validation, PII detection, injection prevention
- **Output Filtering**: Post-processing of LLM responses for safety
- **Audit Logging**: Complete moderation event tracking and analytics
- **User-Specific Policies**: Per-user moderation configurations
- **Fail-Safe Mechanisms**: System continues operating if moderation fails

### 🔐 Data Protection & Privacy
- **PII Redaction**: Automatic detection and redaction of sensitive data
- **Encrypted Storage**: All API keys and credentials encrypted at rest
- **User API Key Management**: Secure storage of personal API keys
- **Zero Data Retention**: Configurable LLM privacy policies
- **Secure File Handling**: Isolated processing environment
- **Input Validation**: Comprehensive validation and sanitization

### 🔒 Enterprise Compliance
- **Industry Standards**: OWASP Top 10, ASVS, NIST CSF, ISO 27001 templates
- **Compliance Mapping**: GDPR, SOC2, PCI-DSS requirement mapping
- **Audit Trail**: Complete audit trail of all analyses and moderation events
- **Access Control**: Role-based permissions and user management
- **Corporate SSO**: Okta/Entra ID integration support
- **VPC Deployment**: Secure cloud deployment ready

### 🚨 Advanced Security Analysis
- **Multi-Model Threat Analysis**: STRIDE, PASTA, DREAD, TRIKE, VAST, OCTAVE
- **Risk-Based Findings**: Prioritized security recommendations
- **Component Risk Scoring**: Identify high-risk system components
- **Threat Pattern Recognition**: Track common attack patterns
- **Security Gap Analysis**: Identify missing controls and requirements

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

Internal Use Only - Copyright AppSec Engineering Team
