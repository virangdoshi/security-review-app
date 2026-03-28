# Security Design Review Assistant - Usage Guide

## 📚 Table of Contents

1. [Getting Started](#getting-started)
2. [Document Upload & Analysis](#document-upload--analysis)
3. [Knowledge Base Integration](#knowledge-base-integration)
4. [Security Analysis Features](#security-analysis-features)
5. [Chat Interface](#chat-interface)
6. [Engineering Document Management](#engineering-document-management)
7. [Advanced Features](#advanced-features)
8. [Troubleshooting](#troubleshooting)

## 🚀 Getting Started

### Prerequisites
- Docker and Docker Compose (recommended)
- Node.js 18+ (for frontend development)
- Python 3.11+ (for backend development)

### Quick Setup Options

#### Option 1: Mock Mode (Fastest - No APIs Required)
```bash
./start-mock.sh
```
- Perfect for exploring the UI and functionality
- No API keys or backend services needed
- Simulated data for demonstration

#### Option 2: Full Docker Setup
```bash
./start.sh
```
- Complete production-ready setup
- All services included (backend, frontend, database, vector DB)
- Requires API keys configuration

#### Option 3: Manual Development Setup
```bash
# Backend
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

### First Time Configuration

1. **Environment Setup**: Copy `.env.example` to `.env` and configure:
   ```env
   # LLM Providers
   OPENAI_API_KEY=your_openai_key
   ANTHROPIC_API_KEY=your_anthropic_key
   
   # Vector Database
   PINECONE_API_KEY=your_pinecone_key
   PINECONE_ENVIRONMENT=your_pinecone_env
   
   # Database (Cloud SQL proxy: 127.0.0.1:3306)
   DATABASE_URL=mysql+pymysql://user:pass@127.0.0.1:3306/security_review
   ```

2. **Access the Application**: Open http://localhost:3000

3. **Toggle Mock Mode**: Use the "🎭 Mock Mode" toggle to switch between simulated and real data

## 📁 Document Upload & Analysis

### Supported Document Types
- **PDF Documents**: Design documents, architecture diagrams, specifications
- **Markdown Files**: Technical specs, README files, documentation
- **File Size Limit**: 50MB per document

### Upload Process

1. **Navigate to Upload Tab**: Click "Upload Document" in the main navigation

2. **Drag & Drop or Browse**:
   - Drag files directly onto the upload area
   - Or click "browse" to select files

3. **File Validation**: System automatically validates:
   - File type (PDF/Markdown only)
   - File size limits
   - Content readability

4. **Processing Status**: Real-time progress indicators show:
   - Upload progress
   - Content extraction
   - PII redaction
   - Analysis initiation

### Analysis Workflow

1. **Start Analysis**: After upload, click "Start Security Analysis"

2. **Analysis Progress**: Monitor real-time progress:
   ```
   Extracting document content... (0-20%)
   Identifying system components... (20-40%)
   Performing threat modeling... (40-60%)
   Analyzing security requirements... (60-80%)
   Generating findings... (80-100%)
   ```

3. **Results Overview**: Analysis completion shows:
   - Components identified
   - Threats detected
   - Findings generated
   - Confidence score

### Analysis Results

**Components Section**: Shows identified system elements:
- Databases (PostgreSQL, MongoDB, Redis)
- APIs (REST, GraphQL, internal services)
- Infrastructure (Load balancers, CDNs, firewalls)
- Message Queues (Kafka, RabbitMQ, SQS)

**Threats Section**: STRIDE framework analysis:
- **Spoofing**: Identity falsification risks
- **Tampering**: Data integrity threats
- **Repudiation**: Non-repudiation issues
- **Information Disclosure**: Data exposure risks
- **Denial of Service**: Availability threats
- **Elevation of Privilege**: Access control issues

**Findings Section**: Security issues with priorities:
- **P0 (Critical)**: Immediate action required
- **P1 (High)**: Address in next sprint
- **P2 (Medium)**: Plan for future releases
- **P3 (Low)**: Best practice improvements

Each finding includes:
- Title and description
- Affected component
- Severity level
- Source citation (internal/external)
- Recommendation

## 🔗 Knowledge Base Integration

### Supported Platforms

#### Confluence Integration
**Setup Requirements**:
- Confluence API token
- Base URL (e.g., https://company.atlassian.net)
- Username/email

**Connection Steps**:
1. Click "Add Integration" in Knowledge Base tab
2. Select "Confluence"
3. Enter credentials:
   ```
   Base URL: https://your-company.atlassian.net
   Username: your-email@company.com
   API Token: generated_from_confluence_settings
   ```
4. Click "Connect"

**Features**:
- Space browsing and selection
- Page content extraction
- Comment and attachment support
- Version history tracking

#### Notion Integration
**Setup Requirements**:
- Notion API integration token
- Page sharing permissions

**Connection Steps**:
1. Create integration at https://www.notion.so/my-integrations
2. Copy the integration token
3. Share relevant pages with the integration
4. In app: Select "Notion" → Enter API token → Connect

**Features**:
- Database and page access
- Property extraction
- Block content parsing
- Relation and rollup support

#### SharePoint Integration
**Setup Requirements**:
- Azure AD app registration
- SharePoint API permissions
- Tenant ID and credentials

**Connection Steps**:
1. Register app in Azure AD
2. Configure SharePoint permissions
3. In app: Select "SharePoint" → Enter credentials → Connect

**Features**:
- Site and document library access
- File metadata extraction
- Version control support
- Permission-aware access

### Document Classification

The system automatically classifies documents into:

**PRDs (Product Requirements Documents)**:
- Keywords: requirements, specifications, user stories
- Priority: High (10/10 security relevance)
- Use Case: Business requirements analysis

**Design Documents**:
- Keywords: design, architecture, technical specification
- Priority: High (9/10 security relevance)
- Use Case: Technical design validation

**Architecture Diagrams**:
- Keywords: architecture, infrastructure, deployment
- Priority: High (8/10 security relevance)
- Use Case: Infrastructure security review

**Technical Specifications**:
- Keywords: API, interface, implementation
- Priority: Medium-High (7/10 security relevance)
- Use Case: Implementation security checks

**Security Policies**:
- Keywords: security, policy, control, guideline
- Priority: Highest (10/10 security relevance)
- Use Case: Policy compliance verification

**Compliance Documents**:
- Keywords: compliance, regulation, audit, standard
- Priority: High (9/10 security relevance)
- Use Case: Regulatory compliance

### Advanced Search Features

**Search Filters**:
- **Document Type**: Filter by classification (PRD, Design, etc.)
- **Security Relevance**: Only show security-relevant documents
- **Source Platform**: Search specific integrations
- **Date Range**: Filter by last modified date
- **Tags**: Filter by extracted tags

**Search Operators**:
- Exact phrases: `"security policy"`
- Wildcards: `auth*` (matches authentication, authorization)
- Exclusions: `design -security` (design docs without security)

**Search Results Display**:
- Document type badges with color coding
- Security relevance score (0-10 visual indicator)
- Component and technology tags
- Compliance standard indicators
- Direct links to source documents

## 🤖 Security Analysis Features

### Component Extraction

**Automatic Detection**:
- **Databases**: PostgreSQL, MongoDB, Redis, Elasticsearch
- **APIs**: REST, GraphQL, gRPC, internal services
- **Infrastructure**: Load balancers, CDNs, firewalls, VPCs
- **Message Systems**: Kafka, RabbitMQ, SQS, event buses
- **Storage**: S3, Azure Blob, file systems
- **Authentication**: OAuth, JWT, SAML, SSO systems

**Component Metadata**:
- Technology stack identification
- Trust boundary analysis
- Data flow mapping
- Security control assessment

### Threat Modeling (STRIDE)

**Spoofing Analysis**:
- Identity verification mechanisms
- Authentication strength assessment
- Credential management review
- Multi-factor authentication requirements

**Tampering Analysis**:
- Data integrity controls
- API input validation
- Database protection mechanisms
- Code signing requirements

**Repudiation Analysis**:
- Audit logging capabilities
- Non-repudiation controls
- Transaction tracking
- Digital signature requirements

**Information Disclosure Analysis**:
- Data encryption requirements
- Access control mechanisms
- PII handling procedures
- Data classification enforcement

**Denial of Service Analysis**:
- Availability controls
- Rate limiting mechanisms
- Redundancy and failover
- DDoS protection measures

**Elevation of Privilege Analysis**:
- Authorization controls
- Privilege escalation prevention
- Role-based access control
- Administrative access management

### Gap Analysis

**Missing Information Detection**:
- Security monitoring strategies
- Backup and disaster recovery
- Secret management approaches
- Network security controls
- Compliance requirements

**Unclear Requirements**:
- Authentication token policies
- Data retention periods
- Incident response procedures
- Third-party security assessments

**Security Gaps Identification**:
- Security testing in CI/CD
- Code review processes
- Security training requirements
- Vulnerability management

### Confidence Scoring

**Scoring Factors**:
- Document completeness (0-25%)
- Technical detail level (0-25%)
- Security consideration depth (0-25%)
- Knowledge base support (0-25%)

**Score Interpretation**:
- **90-100%**: High confidence, comprehensive analysis
- **70-89%**: Good confidence, some areas unclear
- **50-69%**: Moderate confidence, significant gaps
- **Below 50%**: Low confidence, major missing information

## 💬 Chat Interface

### Analysis Chat Features

**Context-Aware Responses**:
- Understands your specific analysis
- References identified components
- Cites relevant findings
- Provides targeted recommendations

**Question Types**:
- "What are the high priority findings?"
- "Tell me about authentication issues"
- "What security monitoring is missing?"
- "Explain the database security concerns"
- "What should I fix first?"

**Response Features**:
- Structured answers with bullet points
- Direct references to findings
- Actionable recommendations
- Priority-based guidance

### Knowledge Base Chat

**Direct Policy Queries**:
- "What are our MFA requirements?"
- "Show me our encryption standards"
- "What are the GDPR compliance rules?"
- "Find authentication best practices"

**Technical Documentation Search**:
- "Find design documents for user service"
- "Show me architecture diagrams"
- "What are our API security standards?"
- "Find database security policies"

### Chat History Management

**Session Persistence**:
- Chat history saved per analysis
- Context maintained across sessions
- Export capabilities for conversations
- Search through chat history

**Feedback System**:
- Thumbs up/down on responses
- Comment on helpfulness
- Improve future responses

## 📊 Engineering Document Management

### Document Metadata Extraction

**Automated Extraction**:
- **Components**: System elements and dependencies
- **Technologies**: Programming languages, frameworks, cloud services
- **Security Controls**: Authentication, encryption, monitoring mechanisms
- **Stakeholders**: Product managers, architects, security teams
- **Compliance Standards**: GDPR, SOC2, ISO27001, PCI-DSS references
- **Version Information**: Document version, author, last reviewed date

**Metadata Display**:
- Visual component tags
- Technology stack indicators
- Security control badges
- Compliance standard markers
- Document metadata cards

### Security Relevance Scoring

**Scoring Algorithm**:
- Document type priority (0-10)
- Security keyword density
- Component security impact
- Compliance standard references
- Stakeholder security relevance

**Score Visualization**:
- 10-point visual indicator
- Color-coded relevance levels
- Security relevance badges
- Priority-based sorting

### Advanced Filtering

**Multi-Dimensional Filters**:
- Document type classification
- Security relevance threshold
- Technology stack filtering
- Compliance standard selection
- Component-based filtering
- Date range selection

**Filter Combinations**:
- "Show PRDs with authentication controls"
- "Find design docs with GDPR compliance"
- "Security-relevant architecture diagrams"
- "Technical specs mentioning encryption"

## 🔧 Advanced Features

### PII Redaction

**Automatic Detection**:
- Email addresses
- Phone numbers
- Social Security Numbers
- Credit card numbers
- API keys and secrets
- Personal identifiers

**Redaction Methods**:
- Pattern-based detection
- Contextual analysis
- Custom redaction rules
- Audit logging of redactions

### Vector Database Integration

**Semantic Search**:
- Document similarity matching
- Context-aware recommendations
- Policy-document correlation
- Technology-based clustering

**Embedding Generation**:
- Document content embeddings
- Query semantic understanding
- Relevance scoring algorithms
- Cross-source matching

### Compliance Mapping

**Standards Support**:
- GDPR (General Data Protection Regulation)
- SOC2 (Service Organization Control 2)
- ISO27001 (Information Security Management)
- PCI-DSS (Payment Card Industry Data Security)
- HIPAA (Health Insurance Portability)
- SOX (Sarbanes-Oxley Act)

**Mapping Features**:
- Automatic standard identification
- Requirement mapping
- Gap analysis
- Compliance scoring

### API Integration

**RESTful APIs**:
- Document upload and processing
- Analysis initiation and monitoring
- Knowledge base management
- Search and retrieval
- Chat interface

**Webhook Support**:
- Analysis completion notifications
- Integration with CI/CD pipelines
- Slack/Teams notifications
- Custom workflow triggers

## 🛠️ Troubleshooting

### Common Issues

**Upload Problems**:
- **Issue**: File upload fails
- **Solution**: Check file size (<50MB), ensure PDF/Markdown format
- **Check**: File permissions, disk space, network connectivity

**Analysis Errors**:
- **Issue**: Analysis fails to complete
- **Solution**: Verify API keys, check LLM service availability
- **Check**: Vector database connection, document content readability

**Knowledge Base Connection**:
- **Issue**: Cannot connect to Confluence/Notion/SharePoint
- **Solution**: Verify credentials, check API permissions
- **Check**: Network connectivity, service availability

**Search Issues**:
- **Issue**: Search returns no results
- **Solution**: Check integration status, verify document access
- **Check**: Search query format, filter settings

### Performance Optimization

**Large Documents**:
- Split into smaller sections
- Use summary documents
- Optimize PDF quality
- Consider document preprocessing

**Search Performance**:
- Use specific search terms
- Apply relevant filters
- Limit search scope
- Cache frequent queries

**Memory Usage**:
- Clear chat history regularly
- Limit concurrent analyses
- Optimize document storage
- Monitor system resources

### Support Resources

**Documentation**:
- API documentation: `/docs` endpoint
- Integration guides: Platform-specific setup
- Best practices: Security review guidelines

**Community Support**:
- GitHub issues for bug reports
- Feature requests and discussions
- Community examples and templates

**Enterprise Support**:
- Dedicated support channels
- Custom integration assistance
- On-premises deployment guidance
- Training and consulting services

## 📈 Best Practices

### Document Preparation
- Use clear, structured formats
- Include security sections
- Provide technical details
- Maintain version control

### Knowledge Base Management
- Regular content updates
- Consistent naming conventions
- Proper access controls
- Document classification

### Security Review Process
- Early integration in development
- Regular analysis cycles
- Findings tracking and resolution
- Continuous improvement

### Team Collaboration
- Share analysis results
- Collaborative review processes
- Knowledge base contributions
- Security training integration
