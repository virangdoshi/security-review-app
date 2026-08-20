# Custom Knowledge Sources Guide

This guide explains how to add and manage custom knowledge sources like OWASP Top 10, ASVS, NIST CSF, and ISO 27001 standards.

## 📚 Overview

Custom knowledge sources allow you to extend the system's security knowledge base with your organization's specific standards, policies, and best practices. These sources are automatically indexed and used to enhance security analysis findings.

## 🎯 Supported Knowledge Source Types

### Predefined Templates
- **OWASP Top 10** - Web Application Security Risks
- **ASVS** - Application Security Verification Standard
- **NIST CSF** - Cybersecurity Framework
- **ISO 27001** - Information Security Management

### Custom Sources
- **Internal Policies** - Company-specific security policies
- **Best Practices** - Team coding standards and guidelines
- **Compliance Requirements** - Regulatory requirements
- **Security Standards** - Custom security frameworks

## 🔧 Adding Custom Knowledge Sources

### Via API

```bash
curl -X POST "http://localhost:8000/api/user/knowledge-sources" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "name": "Company Security Policy",
    "description": "Our organization's security policies and procedures",
    "source_type": "custom",
    "content": "# Security Policy\n\n## Authentication\n- Multi-factor authentication required for all systems\n- Password complexity: minimum 12 characters\n- Session timeout: 30 minutes\n\n## Data Protection\n- All sensitive data must be encrypted at rest\n- Regular security audits quarterly\n- Data classification and labeling required",
    "security_category": "authentication",
    "tags": ["policy", "authentication", "company"]
  }'
```

### Via Frontend

1. Navigate to **Integrations** tab
2. Click **Add Knowledge Source**
3. Choose a template or create custom
4. Fill in the details and content
5. Click **Add Source**

## 📋 Predefined Templates

### OWASP Top 10
```markdown
# OWASP Top 10 Web Application Security Risks

## A01: Broken Access Control
Access control is only effective if enforced in trusted server-side code or server-less API, where the attacker cannot modify the access control check or metadata.

## A02: Cryptographic Failures
Failures related to cryptography (or lack thereof), often leading to exposure of sensitive data.

## A03: Injection
Injection flaws, such as SQL, NoSQL, OS, LDAP, injection, occur when untrusted data is sent to an interpreter as part of a command or query.

## A04: Insecure Design
This is a broad category representing different weaknesses, expressed as "missing or ineffective control design."

## A05: Security Misconfiguration
Improper implementation of controls intended to keep application data safe, such as misconfigured security headers.

## A06: Vulnerable and Outdated Components
Components, such as libraries, frameworks, and other software modules, run with the same privileges as the application.

## A07: Identification and Authentication Failures
Incorrectly implemented identity and authentication controls, allowing identity compromise.

## A08: Software and Data Integrity Failures
Code and infrastructure not protected against integrity violations.

## A09: Security Logging and Monitoring Failures
Insufficient logging and monitoring, combined with missing or ineffective integration with incident response.

## A10: Server-Side Request Forgery (SSRF)
Server-side request forgery occurs when an application fetches a remote resource without validating the user-supplied URL.
```

### ASVS
```markdown
# Application Security Verification Standard (ASVS)

## Verification Requirements

### 1. Architecture Security and Design
- 1.1: Define security requirements
- 1.2: Define and architect security controls
- 1.3: Perform security architecture review

### 2. Authentication Verification Requirements
- 2.1: Identity verification
- 2.2: Password management
- 2.3: Multi-factor authentication

### 3. Session Management Verification Requirements
- 3.1: Session handling
- 3.2: Session timeout
- 3.3: Session termination

### 4. Access Control Verification Requirements
- 4.1: Access control policy
- 4.2: Role-based access control
- 4.3: Attribute-based access control
```

## 🔍 Searching Knowledge Sources

### Basic Search
```bash
curl -X POST "http://localhost:8000/api/user/knowledge-sources/search" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "query": "authentication requirements",
    "limit": 10,
    "security_category": "authentication"
  }'
```

### Advanced Search with Filters
```bash
curl -X POST "http://localhost:8000/api/user/knowledge-sources/search" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "query": "password complexity requirements",
    "limit": 5,
    "source_type": "asvs",
    "security_category": "authentication"
  }'
```

## 📊 Managing Knowledge Sources

### List All Sources
```bash
curl -X GET "http://localhost:8000/api/user/knowledge-sources" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Get Specific Source
```bash
curl -X GET "http://localhost:8000/get-knowledge-sources/{source_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Update Source
```bash
curl -X PUT "http://localhost:8000/api/user/knowledge-sources/{source_id}" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "description": "Updated description",
    "content": "Updated content..."
  }'
```

### Delete Source
```bash
curl -X DELETE "http://localhost:8000/api/user/knowledge-sources/{source_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## 🏷️ Security Categorization

Knowledge sources are automatically categorized by security domain:

- **authentication** - Authentication, authorization, identity management
- **authorization** - Access control, permissions, privileges
- **encryption** - Cryptographic controls, key management
- **networking** - Network security, firewalls, protocols
- **data_protection** - Data classification, privacy controls
- **compliance** - Regulatory requirements, standards
- **general** - General security practices

## 🔄 Automatic Indexing

When you add a knowledge source:

1. **Content Analysis**: The system analyzes the content structure
2. **Chunking**: Large documents are split into manageable chunks
3. **Embedding**: Text is converted to vector embeddings
4. **Vector Storage**: Embeddings are stored in Pinecone for semantic search
5. **Metadata Tracking**: Index status and vector IDs are tracked in the database

### Indexing Status
- **Pending**: Content queued for indexing
- **In Progress**: Currently being processed
- **Completed**: Successfully indexed and searchable
- **Failed**: Indexing encountered an error

## 📈 Integration with Analysis

Custom knowledge sources are automatically used during security analysis:

1. **Component Analysis**: When analyzing system components, relevant knowledge is retrieved
2. **Threat Modeling**: Threat analysis is enhanced with domain-specific context
3. **Findings Enhancement**: Security findings are cited with relevant knowledge sources
4. **Chat Responses**: Chat queries leverage all available knowledge sources

## 🎛 Best Practices

### Content Quality
- **Structure**: Use clear headings and sections for better parsing
- **Specificity**: Include concrete examples and implementation details
- **Relevance**: Focus on actionable security requirements
- **Consistency**: Use consistent terminology and formatting

### Regular Updates
- **Version Control**: Track changes to knowledge sources
- **Review Cycles**: Regularly review and update content
- **Feedback Integration**: Incorporate analysis feedback to improve content
- **Compliance Updates**: Update when standards change

### Organization
- **Logical Grouping**: Group related content together
- **Clear Naming**: Use descriptive titles and sections
- **Tagging**: Use tags for categorization and searchability
- **Cross-Reference**: Link related concepts and standards

## 🔧 Advanced Features

### Bulk Import
```bash
curl -X POST "http://localhost:8000/api/user/knowledge-sources/bulk-import" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "sources": [
      {
        "name": "Security Policy v2.0",
        "description": "Updated security policies",
        "source_type": "custom",
        "content": "# Updated security policy...",
        "security_category": "general"
      }
    ]
  }'
```

### Export Knowledge Base
```bash
curl -X GET "http://localhost:8000/api/user/knowledge-sources/export" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -o knowledge_base.json
```

### Import from File
```bash
curl -X POST "http://localhost:8000/api/user/knowledge-sources/import" \
  -H "Content-Type: multipart/form-data" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -F "file=@knowledge_base.json"
```

## 📞 Troubleshooting

### Common Issues

**Source Not Indexing**
- Check content format and structure
- Verify vector database configuration
- Review moderation results for blocked content

**Search Not Working**
- Ensure sources are indexed successfully
- Check search query format
- Verify security category filters

**Performance Issues**
- Large documents may take longer to index
- Consider breaking down very large sources
- Monitor vector database usage

### Debug Mode
Enable debug mode to see detailed indexing logs:

```bash
# In .env.local
DEBUG=true
LOG_LEVEL=debug
```

## 📚 Additional Resources

- [API Reference](API_REFERENCE.md) - Complete API documentation
- [Moderation Guide](MODERATION_GUIDE.md) - Content safety policies
- [Threat Modeling Guide](THREAT_MODELING_GUIDE.md) - Multi-framework analysis
- [Knowledge Base Setup](KNOWLEDGE_BASE_SETUP.md) - Real-world integration examples
