# Frequently Asked Questions (FAQ)

## 🚀 Getting Started

### Q: What's the fastest way to try the system?
**A:** Run `./start.sh` from the repository root after copying `.env.example` to `.env` and adding at least one LLM API key. See the [Quick Start Guide](QUICK_START.md).

### Q: Do I need all the API keys to start?
**A:** No. For real analysis you need at least one LLM provider (OpenAI, Anthropic, or Gemini). Pinecone and integrations are optional for many flows.

### Q: Can I run this without Docker?
**A:** Yes! Use the manual setup option. See the [Quick Start Guide](QUICK_START.md) for detailed instructions.

### Q: What are the system requirements?
**A:** 
- **Minimum**: 4GB RAM, 2 CPU cores
- **Recommended**: 8GB RAM, 4 CPU cores
- **Storage**: 10GB free space
- **OS**: Linux, macOS, or Windows with WSL2

## 📁 Document Upload & Analysis

### Q: What file types are supported?
**A:** PDF and Markdown files (.md, .markdown). Maximum file size is 50MB.

### Q: Why did my document upload fail?
**A:** Common reasons:
- File size exceeds 50MB limit
- Corrupted or password-protected PDF
- Unsupported file format
- Network connectivity issues

### Q: How long does analysis take?
**A:** Typically 30-60 seconds, depending on:
- Document size and complexity
- LLM provider response times
- Knowledge base search scope
- System load

### Q: Can I analyze multiple documents at once?
**A:** Currently, one document at a time. You can upload multiple documents sequentially and compare results.

### Q: What happens to my uploaded documents?
**A:** Documents are:
- Processed in memory during analysis
- Stored in your database for reference
- Automatically redacted for PII before LLM processing
- Never shared with third parties

## 🔍 Knowledge Base Integration

### Q: Which knowledge bases are supported?
**A:** Confluence and Notion. Each requires specific setup - see the [Knowledge Base Setup Guide](KNOWLEDGE_BASE_SETUP.md).

### Q: Do I need all three integrations?
**A:** No. Use whatever your team uses. Even one integration significantly enhances analysis quality.

### Q: How secure are the knowledge base connections?
**A:** Connections use:
- HTTPS/TLS encryption
- API token authentication
- Principle of least privilege
- No credential storage in logs
- Secure token management

### Q: Can I connect multiple instances of the same platform?
**A:** Yes! You can connect multiple Confluence spaces or Notion workspaces.

### Q: How often is knowledge base content updated?
**A:** Content is fetched in real-time during searches. No caching of sensitive content.

## 🤖 Analysis Features

### Q: What security frameworks are used?
**A:** Primary framework is STRIDE for threat modeling. Also references OWASP ASVS, NIST, and custom policies.

### Q: How accurate are the findings?
**A:** Accuracy depends on:
- Document completeness and clarity
- Knowledge base quality
- LLM provider capabilities
- Confidence scoring (shown in results)

### Q: What do the priority levels (P0-P3) mean?
**A:** 
- **P0 (Critical)**: Immediate action required, high risk
- **P1 (High)**: Address in next sprint, significant risk
- **P2 (Medium)**: Plan for future releases, moderate risk
- **P3 (Low)**: Best practice improvements, low risk

### Q: Can I customize the analysis rules?
**A:** Yes! You can create custom rules and policies. See the [Usage Guide](USAGE_GUIDE.md) and [Custom Knowledge Guide](CUSTOM_KNOWLEDGE_GUIDE.md).

### Q: How are components identified?
**A:** Using pattern matching and NLP to detect:
- Databases, APIs, message queues
- Authentication systems, storage
- Infrastructure components
- Technology stacks

## 💬 Chat Interface

### Q: What can I ask the chat interface?
**A:** Anything about your analysis:
- "What are the high priority findings?"
- "Explain the authentication issues"
- "How do I implement MFA?"
- "Are we GDPR compliant?"

### Q: Does the chat remember previous conversations?
**A:** Chat history is saved per analysis session. You can reference previous questions and build on discussions.

### Q: Can I export chat conversations?
**A:** Yes! You can export conversations to Markdown for sharing and documentation.

### Q: How does the chat use my knowledge base?
**A:** The chat searches your connected knowledge bases to provide context-aware answers with policy citations.

### Q: Can I ask questions not related to my analysis?
**A:** Yes! You can query your knowledge base directly for policies, standards, and best practices.

## 🔧 Technical Issues

### Q: The analysis is stuck on "Processing..."
**A:** Try these steps:
1. Check your internet connection
2. Verify API keys are valid
3. Refresh the page and try again
4. Check system resources (memory/CPU)

### Q: I'm getting "API key invalid" errors
**A:** Verify:
- API keys are correctly copied (no extra spaces)
- Keys have necessary permissions
- Keys haven't expired
- Environment variables are set correctly

### Q: Knowledge base connection failed
**A:** Check:
- Integration credentials are correct
- User has necessary permissions
- Network/firewall allows access
- Service is available and healthy

### Q: Search returns no results
**A:** Common solutions:
- Check integration status
- Verify document access permissions
- Try broader search terms
- Check if documents exist in the connected source

### Q: The frontend is not loading
**A:** Troubleshoot:
1. Check if the backend is running (port 8000)
2. Verify NEXT_PUBLIC_API_URL is correct
3. Check browser console for errors
4. Try clearing browser cache

## 🔒 Security & Privacy

### Q: Is my data secure?
**A:** Yes. Security features include:
- PII redaction before LLM processing
- Encrypted data storage
- Secure API connections
- No data retention with LLM providers
- Audit logging for all actions

### Q: What PII is redacted?
**A:** Automatically redacted:
- Email addresses and phone numbers
- Social Security Numbers
- Credit card numbers
- API keys and secrets
- Personal identifiers

### Q: Can I run this on-premises?
**A:** Yes. Supported path is Docker Compose on a VM — see [ops/PRODUCTION_DEPLOYMENT.md](ops/PRODUCTION_DEPLOYMENT.md). Kubernetes is possible by mapping the same services; charts are not shipped.

### Q: Are my documents shared with third parties?
**A:** No. Documents are processed locally. Only anonymized content is sent to LLM providers with zero data retention policies.

### Q: How are API keys stored?
**A:** API keys are stored in environment variables and never logged or exposed in responses.

## 📊 Performance & Scaling

### Q: How many concurrent analyses can I run?
**A:** Limited by your LLM provider rate limits and system resources. Typically 5-10 concurrent analyses on standard hardware.

### Q: Can I use this for large documents?
**A:** Yes, but very large documents (>100 pages) may take longer to process. Consider splitting into smaller sections.

### Q: How does the system perform with many knowledge base connections?
**A:** Performance scales with the number of documents. Consider using specific space/project selections for large organizations.

### Q: What are the database requirements?
**A:** PostgreSQL is recommended. For production:
- 2GB RAM minimum
- SSD storage preferred
- Regular backups recommended
- Connection pooling for multiple users

## 🏢 Enterprise Features

### Q: Can I integrate with corporate SSO?
**A:** Local auth is email/password JWT (HttpOnly cookie in the browser, Bearer for API clients). Enterprise SSO/OIDC is not in the current prod-ready v1 scope.

### Q: Can I deploy this in a VPC?
**A:** Absolutely. The system is VPC-ready with no external dependencies except LLM providers.

### Q: Is this compliant with our security policies?
**A:** The system is designed to meet common enterprise security requirements:
- No data retention with LLMs
- Encrypted storage and transit
- Audit logging
- Access controls
- PII protection

### Q: Can I get support for custom requirements?
**A:** Yes! Contact the security team for custom integrations, rules, and deployment assistance.

## 🔄 Updates & Maintenance

### Q: How often is the system updated?
**A**: Regular updates include:
- Security patches (as needed)
- Feature enhancements (monthly)
- LLM provider updates (quarterly)
- Knowledge base connector updates (as needed)

### Q: Do I need to update my knowledge base connections?
**A**: Generally no, but if API providers change their authentication or APIs, you may need to update credentials.

### Q: How do I backup my data?
**A**: Backup components:
- PostgreSQL database (analyses, chat history)
- Configuration files (.env)
- Knowledge base connection settings
- Custom rules and policies

### Q: What happens to my data during updates?
**A**: Data is preserved during updates. Database migrations handle schema changes automatically.

## 🆘 Troubleshooting

### Q: Where can I find error logs?
**A**: Check:
- Backend console/terminal output
- Docker logs: `docker-compose logs`
- Browser developer console
- Application logs in `/logs` directory

### Q: The system feels slow, what can I do?
**A**: Performance tips:
- Use specific search queries
- Limit knowledge base search scope
- Clear chat history periodically
- Restart services if memory usage is high

### Q: I found a bug, how do I report it?
**A**: Report issues via:
- GitHub Issues (for open source)
- Internal ticketing system (for enterprise)
- Email to security team
- Include steps to reproduce

### Q: How do I request new features?
**A**: Feature requests:
- GitHub Discussions
- Product feedback sessions
- Direct contact with product team
- User community forums

## 📈 Best Practices

### Q: How should I prepare documents for analysis?
**A**: Best practices:
- Use clear, structured formats
- Include security sections
- Provide technical details
- Maintain version control
- Remove sensitive information when possible

### Q: What makes a good knowledge base for this system?
**A**: Effective knowledge bases:
- Are regularly updated
- Use consistent naming conventions
- Include security policies and standards
- Have proper access controls
- Are well-organized and searchable

### Q: How can I improve analysis quality?
**A**: Quality improvement tips:
- Connect relevant knowledge bases
- Provide detailed documents
- Use specific questions in chat
- Give feedback on findings
- Update knowledge base with new policies

### Q: How should I integrate this into our workflow?
**A**: Integration strategies:
- Early in design process
- Regular security reviews
- Team training and adoption
- Process documentation
- Continuous improvement

## 🎓 Learning & Training

### Q: Where can I learn more about security analysis?
**A**: Resources:
- [Security Analysis Guide](SECURITY_ANALYSIS_GUIDE.md)
- [Usage Guide](USAGE_GUIDE.md)
- OWASP documentation
- NIST Cybersecurity Framework
- Industry-specific security guidelines

### Q: How can I train my team to use this system?
**A**: Training approaches:
- Hands-on workshops with mock documents
- Knowledge base setup sessions
- Analysis review meetings
- Chat interface demonstrations
- Regular security discussions

### Q: What skills should my team have?
**A**: Recommended skills:
- Basic security knowledge
- Understanding of system architecture
- Familiarity with company policies
- Document review experience
- Collaborative communication

---

## 🤝 Still Have Questions?

If your question isn't answered here:

- **Check the Documentation**: Browse our comprehensive guides
- **Search Issues**: Look for similar questions on GitHub
- **Join the Community**: Participate in discussions
- **Contact Support**: Reach out to the security team
- **Request a Demo**: Schedule a personalized walkthrough

We're continuously improving this FAQ based on user feedback. If you have suggestions for additional questions, please let us know!
