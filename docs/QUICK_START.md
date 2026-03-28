# Quick Start Guide

## 🚀 Get Started in 5 Minutes

### Option 1: Try the Mock UI (Fastest - No Setup Required)

```bash
# Clone the repository
git clone https://github.com/your-org/security-design-review-assistant.git
cd security-design-review-assistant

# Start the mock interface
./start-mock.sh
```

**What you get:**
- ✅ Complete UI demonstration
- ✅ Simulated document upload and analysis
- ✅ Interactive chat with pre-programmed responses
- ✅ No API keys or backend services needed
- ✅ Full feature exploration

**Access:** http://localhost:3000 (toggle "🎭 Mock Mode")

---

### Option 2: Full Docker Setup (Production Ready)

```bash
# Clone the repository
git clone https://github.com/your-org/security-design-review-assistant.git
cd security-design-review-assistant

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Start all services
./start.sh
```

**What you get:**
- ✅ Complete production system
- ✅ Real AI-powered analysis
- ✅ Knowledge base integration
- ✅ Database and vector storage
- ✅ All features enabled

**Access:** http://localhost:3000

---

### Option 3: Manual Development Setup

```bash
# Backend (Terminal 1)
cd backend
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload

# Frontend (Terminal 2)
cd frontend
npm install
npm run dev
```

**Access:** 
- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## 🎯 First Steps

### 1. Upload Your First Document

1. **Navigate to Upload Tab**
2. **Drag & Drop** a PDF or Markdown file
3. **Wait for processing** (automated)
4. **Start Security Analysis**

**Try these sample documents:**
- Product Requirements Document (PRD)
- Technical Design Document
- Architecture Diagram
- API Specification

### 2. Explore Analysis Results

After analysis completes, you'll see:

**📊 Components Identified**
- Databases, APIs, Infrastructure
- Technologies and frameworks
- Security controls

**🎭 Threats Detected**
- STRIDE framework analysis
- Risk levels and impacts
- Attack surface mapping

**🔍 Findings Generated**
- Prioritized security issues (P0-P3)
- Policy compliance gaps
- Actionable recommendations

### 3. Chat with Your Analysis

1. **Go to Chat Tab**
2. **Ask questions** like:
   - "What are the high priority findings?"
   - "Tell me about authentication issues"
   - "What should I fix first?"

### 4. Connect Knowledge Base (Optional)

1. **Go to Knowledge Base Tab**
2. **Click "Add Integration"**
3. **Choose your platform:**
   - Confluence (company documentation)
   - Notion (team wikis)
   - SharePoint (enterprise docs)

## 🔧 Essential Configuration

### Environment Variables (.env)

```env
# LLM Providers (choose one or both)
OPENAI_API_KEY=sk-your-openai-key
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key

# Vector Database
PINECONE_API_KEY=your-pinecone-key
PINECONE_ENVIRONMENT=your-pinecone-env

# Database (Cloud SQL proxy: run ./start-cloud-sql-proxy.sh, then use 127.0.0.1:3306)
DATABASE_URL=mysql+pymysql://user:pass@127.0.0.1:3306/security_review

# Frontend URL
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### Minimum Required Setup

For quick testing, you only need:
- One LLM API key (OpenAI OR Anthropic)
- Pinecone API key (for vector search)
- MySQL database (Cloud SQL or local on port 3306)

## 📚 Documentation

### Essential Reading
- **[Complete Usage Guide](USAGE_GUIDE.md)** - Comprehensive feature documentation
- **[Knowledge Base Setup](KNOWLEDGE_BASE_SETUP.md)** - Connect your documentation
- **[Security Analysis Guide](SECURITY_ANALYSIS_GUIDE.md)** - Understand analysis features
- **[Chat Interface Guide](CHAT_INTERFACE_GUIDE.md)** - Master the chat interface

### Quick Reference
- **[Troubleshooting](TROUBLESHOOTING.md)** - Common issues and solutions
- **[FAQ](FAQ.md)** - Frequently asked questions
- **[API Documentation](../backend/docs/api.md)** - REST API reference

## 🎯 Common Use Cases

### Security Review of PRD
1. Upload Product Requirements Document
2. Review automated findings
3. Chat about specific requirements
4. Export findings for team review

### Architecture Security Assessment
1. Upload architecture diagrams
2. Analyze infrastructure security
3. Query knowledge base for standards
4. Generate compliance report

### API Security Review
1. Upload API specifications
2. Review authentication findings
3. Check against security policies
4. Get implementation guidance

### Compliance Validation
1. Connect compliance documentation
2. Upload design documents
3. Run compliance analysis
4. Generate compliance report

## 🆘 Need Help?

### Quick Fixes

**Upload Issues:**
- Check file size (<50MB)
- Ensure PDF/Markdown format
- Try a different file

**Analysis Problems:**
- Verify API keys in .env
- Check internet connection
- Restart services

**Knowledge Base Issues:**
- Verify integration credentials
- Check permissions
- Review setup guide

### Get Support

- **Documentation**: Check the guides above
- **Issues**: Report on GitHub
- **Community**: Join our Discord
- **Email**: support@example.com

## 🎉 Success Indicators

You're successfully using the system when:

✅ **Document Upload**: Files upload and process successfully  
✅ **Analysis Results**: Components, threats, and findings appear  
✅ **Chat Interface**: You can ask questions and get answers  
✅ **Knowledge Base**: Connected to your documentation (optional)  
✅ **Export Features**: You can save and share results  

## 🔄 Next Steps

### Explore Advanced Features
- Connect multiple knowledge bases
- Set up automated workflows
- Integrate with CI/CD pipelines
- Customize analysis rules

### Team Integration
- Share analysis results
- Set up team workflows
- Train team members
- Establish best practices

### Production Deployment
- Configure production environment
- Set up monitoring and logging
- Implement backup strategies
- Plan for scalability

---

**🎉 Congratulations!** You're ready to start using the Security Design Review Assistant. 

For detailed guidance, check out our comprehensive documentation in the `/docs` folder.
