# Confluence Integration - Comprehensive Overview

## 🔗 Confluence Integration Architecture

The Confluence integration provides seamless access to your company's Confluence knowledge base for security analysis context.

### 🏗️ Core Components

#### **1. ConfluenceIntegration Class**
```python
class ConfluenceIntegration(KnowledgeBaseIntegration):
    """Integration with Atlassian Confluence"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = None
        self.auth_token = None
        self.classifier = DocumentClassifier()
```

#### **2. Authentication System**
```python
async def authenticate(self, credentials: Dict[str, str]) -> bool:
    """Authenticate with Confluence using API token"""
    logger.info("Starting Confluence authentication", {
        'username': credentials.get('username'),
        'base_url': self.base_url
    })
    
    # Basic Auth with API Token
    auth_string = f"{username}:{self.auth_token}"
    encoded_auth = base64.b64encode(auth_string.encode()).decode()
    
    headers = {
        'Authorization': f'Basic {encoded_auth}',
        'Accept': 'application/json',
        'Content-Type': 'application/json'
    }
```

#### **3. Document Search & Classification**
```python
@log_performance("confluence_search")
async def search_documents(self, query: str, limit: int = 50) -> List[KnowledgeDocument]:
    """Search Confluence pages with intelligent classification"""
    
    # CQL Query for Confluence Search
    params = {
        'cql': f'text ~ "{query}" and type=page',
        'limit': limit,
        'expand': 'space,version,body.storage'
    }
    
    # Document Classification & Metadata Extraction
    document_type = self.classifier.classify_document(
        result['title'], 
        clean_content, 
        result.get('title', '')
    )
    document_metadata = self.classifier.extract_metadata(
        result['title'], 
        clean_content, 
        document_type
    )
    
    # Security Relevance Scoring
    security_relevance = self.classifier.get_document_priority(document_type)
    if self.classifier.is_security_relevant(document_type, document_metadata):
        security_relevance = min(security_relevance + 3, 10)
```

## 📊 Enhanced Logging Features

### **🔍 Authentication Logging**
```
[2024-01-19T11:17:00.000Z] [INFO] [confluence] Starting Confluence authentication
[2024-01-19T11:17:00.001Z] [DEBUG] [confluence] Testing Confluence API connection
[2024-01-19T11:17:00.500Z] [INFO] [confluence] Confluence authentication result: True
[2024-01-19T11:17:00.501Z] [INFO] [confluence] ConfluenceIntegration initialized
```

### **📈 Search Operation Logging**
```
[2024-01-19T11:17:05.000Z] [INFO] [confluence] Starting Confluence search
[2024-01-19T11:17:05.001Z] [DEBUG] [confluence] Making Confluence search request
[2024-01-19T11:17:05.200Z] [DEBUG] [confluence] Confluence search results received
[2024-01-19T11:17:05.300Z] [DEBUG] [confluence] Confluence document processed
[2024-01-19T11:17:05.400Z] [INFO] [confluence] Confluence search completed
```

### **📋 Document Processing Logging**
```
[2024-01-19T11:17:06.000Z] [DEBUG] [confluence] Confluence document processed
{
  'title': 'Security Policy Document',
  'document_type': 'security_policy',
  'security_relevance': 10,
  'space_key': 'SEC',
  'version': 3,
  'author': 'security-team'
}
```

### **🚨 Error Handling & Troubleshooting**
```
[2024-01-19T11:17:10.000Z] [ERROR] [confluence] Confluence search failed
{
  'error': 'HTTP 401 Unauthorized',
  'error_type': 'ClientResponseError',
  'query': 'security policy',
  'status': 401,
  'base_url': 'https://company.atlassian.net'
}
```

## 🔧 Configuration & Setup

### **Environment Variables**
```env
# Confluence Integration
CONFLUENCE_BASE_URL=https://your-company.atlassian.net
CONFLUENCE_USERNAME=your-email@company.com
CONFLUENCE_API_TOKEN=your_confluence_api_token
```

### **API Token Setup**
1. **Generate API Token**:
   - Go to Confluence → Settings → Personal Access Tokens
   - Create token with appropriate permissions
   - Copy token for configuration

2. **Required Permissions**:
   - Read access to spaces
   - Content viewing permissions
   - Space and page access

### **Connection Testing**
```python
# Test authentication
async with self.session.get(f"{self.base_url}/rest/api/user/current") as response:
    success = response.status == 200
    logger.info(f"Confluence authentication result: {success}")
    return success
```

## 📚 Document Processing Pipeline

### **1. Content Extraction**
```python
# Extract content from Confluence HTML storage
content = result.get('body', {}).get('storage', {}).get('value', '')
clean_content = self._clean_html(content)
```

### **2. Document Classification**
```python
# Automatic classification into engineering document types
document_type = self.classifier.classify_document(
    title, 
    clean_content, 
    title
)

# Types: PRD, Design Doc, Architecture Diagram, Technical Spec, Security Policy, etc.
```

### **3. Metadata Extraction**
```python
# Extract rich metadata for enhanced search
document_metadata = self.classifier.extract_metadata(
    title, 
    clean_content, 
    document_type
)

# Includes: components, technologies, security controls, stakeholders, compliance
```

### **4. Security Relevance Scoring**
```python
# Calculate security relevance (0-10 scale)
security_relevance = self.classifier.get_document_priority(document_type)

# Boost security-relevant documents
if self.classifier.is_security_relevant(document_type, document_metadata):
    security_relevance = min(security_relevance + 3, 10)
```

## 🎯 API Endpoints & Operations

### **Search Operations**
```python
# CQL-based search with filters
params = {
    'cql': f'text ~ "{query}" and type=page',
    'limit': limit,
    'expand': 'space,version,body.storage'
}

# Search URL: {base_url}/rest/api/content/search
```

### **Document Retrieval**
```python
# Get specific page with full content
url = f"{self.base_url}/rest/api/content/{document_id}"
params = {'expand': 'space,version,body.storage'}
```

### **Space Management**
```python
# List available spaces
url = f"{self.base_url}/rest/api/space"

# Space-specific search
cql = f'text ~ "{query}" and type=page and space=SPACE_KEY'
```

## 📊 Performance Monitoring

### **Performance Decorators**
```python
@log_performance("confluence_search")
async def search_documents(self, query: str, limit: int = 50):
    # Automatic timing and logging
```

### **Metrics Tracked**
- **Request Duration**: API call timing
- **Document Processing**: Classification and extraction time
- **Success Rates**: Authentication and search success rates
- **Error Patterns**: Common failure modes and debugging

### **Performance Examples**
```
[2024-01-19T11:17:05.000Z] [DEBUG] [performance] confluence_search: Starting
[2024-01-19T11:17:05.500Z] [DEBUG] [performance] confluence_search: Completed
[2024-01-19T11:17:05.500Z] [DEBUG] [performance] confluence_search: {
  'duration': '0.500s',
  'success': True,
  'document_count': 15
}
```

## 🛠️ Advanced Features

### **1. Intelligent Document Classification**
- **PRD Detection**: Product Requirements Documents
- **Design Docs**: Technical design specifications
- **Architecture Diagrams**: System architecture documents
- **Security Policies**: Security and compliance documents
- **Technical Specs**: Implementation specifications

### **2. Security Relevance Scoring**
- **Base Scoring**: Document type priority (0-10)
- **Content Analysis**: Security keyword detection
- **Metadata Boost**: Security controls and compliance standards
- **Relevance Enhancement**: Security-relevant documents get +3 boost

### **3. Rich Metadata Extraction**
```python
metadata = {
    'space_key': space_key,
    'author': author_name,
    'version': page_version,
    'document_type': classified_type,
    'document_metadata': {
        'components': ['API Gateway', 'Database'],
        'technologies': ['PostgreSQL', 'Node.js'],
        'security_controls': ['MFA', 'Encryption'],
        'stakeholders': ['Security Team', 'Development'],
        'compliance': ['SOC2', 'GDPR']
    }
}
```

### **4. Cross-Platform Integration**
- **Unified Search**: Search across Confluence, Notion, SharePoint
- **Relevance Ranking**: Security relevance-based sorting
- **Deduplication**: Remove duplicate documents across sources
- **Citation Tracking**: Source attribution for findings

## 🔍 Debugging & Troubleshooting

### **Common Issues & Solutions**

#### **Authentication Failures**
```
[ERROR] Confluence authentication failed: missing credentials
```
**Solution**: Verify CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN

#### **Permission Issues**
```
[ERROR] Confluence search failed: HTTP 403 Forbidden
```
**Solution**: Check API token permissions and space access

#### **Network Issues**
```
[ERROR] Confluence search failed: Connection timeout
```
**Solution**: Verify network connectivity and firewall settings

#### **Rate Limiting**
```
[WARNING] Confluence API rate limit exceeded
```
**Solution**: Implement rate limiting and retry logic

### **Debug Commands**
```python
# Test connection
await confluence.authenticate(credentials)

# Test search
documents = await confluence.search_documents("security policy", 10)

# Check document classification
doc = await confluence.get_document("page-id")
print(f"Type: {doc.document_type}, Relevance: {doc.security_relevance}")
```

## 📈 Production Considerations

### **Rate Limiting**
- Confluence API has rate limits
- Implement exponential backoff
- Cache frequently accessed documents
- Use pagination for large result sets

### **Security**
- Store API tokens securely
- Use HTTPS for all connections
- Implement token rotation
- Audit access logs

### **Performance**
- Use async operations
- Implement connection pooling
- Cache classification results
- Monitor API usage

### **Monitoring**
- Track success/failure rates
- Monitor response times
- Log authentication events
- Alert on integration failures

## 🎯 Best Practices

### **1. Token Management**
- Use dedicated service accounts
- Rotate tokens regularly
- Store tokens in secure vaults
- Implement token expiration handling

### **2. Search Optimization**
- Use specific CQL queries
- Limit search scope to relevant spaces
- Implement result caching
- Use pagination for large datasets

### **3. Error Handling**
- Implement retry logic with exponential backoff
- Log detailed error information
- Provide user-friendly error messages
- Implement circuit breakers for failing integrations

### **4. Content Processing**
- Clean HTML content properly
- Handle special characters and encoding
- Implement content size limits
- Use efficient text processing

The Confluence integration provides comprehensive access to your organization's knowledge base with intelligent document classification, security relevance scoring, and detailed logging for troubleshooting and monitoring.
