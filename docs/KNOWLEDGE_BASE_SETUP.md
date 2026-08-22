# Integrations Setup Guide

## 📋 Overview

The Security Design Review Assistant integrates with your company's internal integrations to provide context-aware security analysis. This guide covers setup for Confluence and Notion integrations.

## 🔗 Supported Platforms

| Platform | Use Case | Setup Complexity | Features |
|----------|----------|------------------|----------|
| **Confluence** | Technical documentation, policies, meeting notes | Medium | Page content, comments, attachments, version history |
| **Notion** | Product specs, design docs, team wikis | Easy | Databases, pages, properties, relations |

## 🛠️ Confluence Integration

### Prerequisites
- Confluence Admin access or API token generation permissions
- Confluence Data Center or Cloud (version 7.0+)
- Network access to Confluence API

### Step 1: Generate API Token

1. **Log in to Confluence** as an admin
2. **Navigate to Account Settings**:
   - Click your profile picture → "Account settings"
   - Or go directly to: https://id.atlassian.com/manage-profile/security/api-tokens

3. **Create API Token**:
   - Click "Create API token"
   - Label: "Security Review Assistant"
   - Copy the token immediately (it won't be shown again)

### Step 2: Configure Integration

1. **Open the Application**: Navigate to Integrations tab
2. **Click "Add Integration"**
3. **Select "Confluence"**
4. **Enter Configuration**:
   ```
   Base URL: https://your-company.atlassian.net
   Username: your-email@company.com
   API Token: paste_token_here
   ```
5. **Click "Connect"**

### Step 3: Verify Connection

**Success Indicators**:
- Integration shows "Connected" status
- Document count appears
- Spaces are listed in integration details

**Troubleshooting**:
- Check API token validity
- Verify base URL format
- Ensure user has space permissions
- Check network/firewall settings

### Advanced Confluence Features

**Space Selection**:
- Browse available spaces
- Select specific spaces for analysis
- Exclude non-relevant spaces

**Content Types**:
- Page content extraction
- Blog posts and news
- Attachment metadata
- Comment analysis

**Search Capabilities**:
- Full-text search across pages
- CQL (Confluence Query Language) support
- Space-specific searches
- Date-based filtering

## 📝 Notion Integration

### Prerequisites
- Notion workspace access
- Ability to create integrations
- Page sharing permissions

### Step 1: Create Notion Integration

1. **Visit Notion Integrations**: https://www.notion.so/my-integrations
2. **Click "New integration"**:
   - Name: "Security Review Assistant"
   - Associated workspace: Select your workspace
   - Capabilities: Read content (no user info needed)
3. **Copy Integration Token**: Secret starts with `secret_`

### Step 2: Share Pages with Integration

1. **Select Pages to Share**:
   - Navigate to relevant pages/databases
   - Click "Share" → "Invite"
   - Add your integration email
   - Grant "Can read" permissions

2. **Bulk Sharing**:
   - Share parent pages (children inherit access)
   - Share entire workspaces if needed
   - Use "Anyone with link" for public content

### Step 3: Configure Integration

1. **In Application**: Integrations → "Add Integration" → "Notion"
2. **Enter API Token**: Paste the secret token
3. **Click "Connect"**

### What the Notion adapter supports

**Databases (scope)**:
- List databases shared with the integration
- Persist selected databases for search/index filtering
- Extract tags from select / multi-select properties

**Page content**:
- Rich-text blocks (paragraphs, headings, lists, to-dos, code, quotes)
- Recursive child block fetch (depth-limited)
- Title extraction from common title property names

**Not implemented** (ignore older docs that claimed these):
- Relation / rollup properties
- View-specific content
- Embedded media / file downloads
- Comments and discussion threads
- Notion webhooks

See also [NOTION_INTEGRATION_GUIDE.md](./NOTION_INTEGRATION_GUIDE.md) for URL import and Save to Notion.


## 🔍 Document Classification System

### Automatic Classification

The system automatically classifies documents into these types:

| Document Type | Security Priority | Common Content | Use Cases |
|---------------|-------------------|----------------|-----------|
| **PRD** | 10/10 | Requirements, user stories, features | Business requirement validation |
| **Design Doc** | 9/10 | Architecture, technical design | Design security review |
| **Architecture Diagram** | 8/10 | Infrastructure, deployment diagrams | Infrastructure security |
| **Technical Spec** | 7/10 | API specs, implementation details | Implementation security |
| **Security Policy** | 10/10 | Security controls, guidelines | Policy compliance |
| **Compliance Doc** | 9/10 | Regulations, standards, audits | Regulatory compliance |

### Metadata Extraction

**Components Identified**:
- Databases (PostgreSQL, MongoDB, Redis)
- APIs (REST, GraphQL, internal services)
- Infrastructure (Load balancers, firewalls, VPCs)
- Message Systems (Kafka, RabbitMQ, SQS)
- Storage (S3, Azure Blob, file systems)

**Technologies Detected**:
- Programming languages (Python, Java, JavaScript)
- Frameworks (React, Spring, Django)
- Cloud services (AWS, Azure, GCP)
- Container technologies (Docker, Kubernetes)

**Security Controls**:
- Authentication mechanisms (OAuth, JWT, SAML)
- Encryption methods (AES, TLS, field-level)
- Monitoring tools (SIEM, logging, alerting)
- Access controls (RBAC, ABAC, firewall rules)

**Compliance Standards**:
- GDPR, SOC2, ISO27001, PCI-DSS
- HIPAA, SOX, NIST, CIS controls
- Industry-specific regulations

### Security Relevance Scoring

**Scoring Factors**:
1. **Document Type Priority** (0-10 points)
2. **Security Keyword Density** (0-5 points)
3. **Component Security Impact** (0-3 points)
4. **Compliance References** (0-2 points)

**Score Interpretation**:
- **9-10**: Critical security documents
- **7-8**: High security relevance
- **5-6**: Moderate security relevance
- **0-4**: Low security relevance

## 🔧 Configuration Best Practices

### Security Considerations

**API Key Management**:
- Store credentials securely
- Use environment variables
- Rotate keys regularly
- Monitor API usage

**Access Control**:
- Principle of least privilege
- Regular permission audits
- Integration-specific accounts
- Access logging and monitoring

**Data Privacy**:
- Understand data residency
- Comply with company policies
- Consider data classification
- Implement appropriate safeguards

### Performance Optimization

**Search Efficiency**:
- Use specific search queries
- Apply relevant filters
- Limit search scope
- Cache frequent queries

**Document Processing**:
- Optimize document sizes
- Use appropriate formats
- Implement incremental updates
- Monitor processing times

**Resource Management**:
- Monitor API rate limits
- Implement retry logic
- Use connection pooling
- Scale horizontally if needed

### Maintenance

**Regular Updates**:
- Keep integrations current
- Update API tokens
- Refresh content indexes
- Monitor for changes

**Quality Assurance**:
- Validate document classifications
- Review search results
- Test integration connections
- Monitor error rates

## 🚨 Troubleshooting

### Common Connection Issues

**Confluence**:
```
Error: "Authentication failed"
Solution: Verify API token and username
Check: Token expiration, user permissions
```

**Notion**:
```
Error: "Integration not found"
Solution: Verify integration token
Check: Page sharing permissions, integration status
```

### Search Issues

**No Results Found**:
- Check integration status
- Verify search query format
- Review filter settings
- Confirm document access

**Slow Performance**:
- Reduce search scope
- Optimize queries
- Check network latency
- Consider caching

**Classification Errors**:
- Review document content
- Check classification rules
- Update keyword patterns
- Verify metadata extraction

### Monitoring and Logging

**Integration Health**:
- Connection status monitoring
- API usage tracking
- Error rate monitoring
- Performance metrics

**Content Quality**:
- Classification accuracy
- Search result relevance
- Metadata completeness
- User feedback collection

## 📚 Additional Resources

### Documentation
- [Confluence REST API](https://developer.atlassian.com/cloud/confluence/rest/api-group-content/)
- [Notion API Reference](https://developers.notion.com/docs/getting-started)
- [Microsoft Graph API](https://docs.microsoft.com/en-us/graph/api/overview)

### Best Practices
- [API Security Guidelines](https://owasp.org/www-project-api-security/)
- [Integration Architecture Patterns](https://microservices.io/patterns/)
- [Enterprise Integration](https://docs.microsoft.com/en-us/azure/architecture/)

### Community Support
- GitHub Issues: Report bugs and request features
- Community Forum: Share experiences and solutions
- Documentation Wiki: Contribute to knowledge base
