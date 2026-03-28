# Security Analysis Platform

A comprehensive security analysis platform that uses **one-shot LLM optimization** to perform fast, efficient security assessments of documents and applications.

## 🚀 Key Features

### One-Shot LLM Optimization
- **75%+ reduction** in LLM API calls (1 vs 4+ calls)
- **Faster analysis** with single comprehensive request
- **Token efficiency** through optimized prompts
- **Consistent quality** with structured JSON responses

### Comprehensive Analysis
- **Component extraction** - Identify system components and architectures
- **STRIDE threat modeling** - Systematic threat identification
- **Security findings** - OWASP Top 10 based vulnerability detection
- **Document summarization** - Executive and technical summaries
- **Risk assessment** - Detailed risk analysis and scoring

### Integration Capabilities
- **Confluence integration** - Export analysis to Confluence pages
- **Jira integration** - Create tickets for security findings
- **PDF/DOCX export** - Generate formatted reports
- **API access** - RESTful API for integration

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   Frontend      │    │   Backend API    │    │   LLM Service   │
│   (Next.js)     │◄──►│   (FastAPI)      │◄──►│   (OpenAI)      │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │   Database      │
                       │   (MySQL)       │
                       └─────────────────┘
```

### One-Shot Optimization Flow
```
Document Input → Single LLM Call → Comprehensive Analysis Results
                    ├── Components
                    ├── Threats  
                    ├── Findings
                    └── Summary
```

## 📦 Installation

### Prerequisites
- Python 3.12+
- Node.js 18+
- MySQL 8+ (or Cloud SQL with Auth Proxy on port 3306)
- OpenAI API key

### Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your configuration

# Initialize database
alembic upgrade head

# Start backend server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

## 🔧 Configuration

### Environment Variables
```bash
# Database (Cloud SQL proxy: ./start-cloud-sql-proxy.sh then 127.0.0.1:3306)
DATABASE_URL=mysql+pymysql://user:password@127.0.0.1:3306/security_review

# LLM Services
OPENAI_API_KEY=your_openai_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key  # Optional

# Vector Database (Optional)
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=your_pinecone_environment

# Integrations (Optional)
CONFLUENCE_URL=https://your-domain.atlassian.net
CONFLUENCE_USERNAME=your_email
CONFLUENCE_API_TOKEN=your_api_token

JIRA_URL=https://your-domain.atlassian.net
JIRA_USERNAME=your_email
JIRA_API_TOKEN=your_api_token
```

### Copy data from local Postgres to Cloud SQL (MySQL)

To migrate existing data from a local PostgreSQL database to Cloud SQL (MySQL):

1. Start the Cloud SQL Auth Proxy: `./start-cloud-sql-proxy.sh`
2. Ensure the target MySQL schema exists: set `DATABASE_URL` to the Cloud SQL URL and run `cd backend && python init_db.py`
3. From `backend/`, run the copy script:

```bash
export SOURCE_DATABASE_URL='postgresql://user:password@127.0.0.1:5432/security_review'
export TARGET_DATABASE_URL='mysql+pymysql://user:password@127.0.0.1:3306/security_review'
python copy_postgres_to_cloud_sql.py [--truncate] [--dry-run]
```

Use `--dry-run` to list table row counts; use `--truncate` to clear each target table before copying.

## 📚 Usage

### API Usage

#### Analyze Document
```bash
curl -X POST "http://localhost:8000/analyze" \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "doc_123",
    "analysis_type": "security",
    "options": {"sync": true}
  }'
```

#### Get Analysis Results
```bash
curl -X GET "http://localhost:8000/analyze/{analysis_id}"
```

#### Export to PDF
```bash
curl -X POST "http://localhost:8000/export" \
  -H "Content-Type: application/json" \
  -d '{
    "analysis_id": "analysis_id",
    "format": "pdf",
    "audience": "technical"
  }'
```

### Python SDK
```python
import requests

# Analyze document
response = requests.post("http://localhost:8000/analyze", json={
    "document_id": "doc_123",
    "analysis_type": "security",
    "options": {"sync": true}
})

analysis = response.json()
print(f"LLM calls required: {analysis['analysis_metadata']['llm_calls_required']}")
print(f"Findings: {len(analysis['findings'])}")
```

## 🧪 Testing

### Run Tests
```bash
cd backend

# Run unit tests
pytest test_one_shot_optimization.py -v

# Run integration tests
pytest test_integration_optimized.py -v

# Run all tests with coverage
pytest test_*_optimized.py -v --cov=app.services --cov=app.routers
```

### Performance Testing
```bash
# Benchmark analysis performance
python -c "
import asyncio
from test_one_shot_optimization import TestOneShotOptimization
test = TestOneShotOptimization()
asyncio.run(test.test_one_shot_analysis_performance())
"
```

## 📊 Performance

### One-Shot Optimization Benefits
- **LLM calls**: 1 per analysis (vs 4+ traditional)
- **Response time**: 10-30 seconds (vs 60-120 seconds)
- **Cost reduction**: ~75% lower API costs
- **Token efficiency**: Optimized prompts reduce usage

### Quality Metrics
- **Components extracted**: Comprehensive coverage
- **Threats identified**: STRIDE-based analysis
- **Findings generated**: OWASP Top 10 focused
- **Confidence scores**: 0.3-0.95 range

## 🔍 Documentation

- [One-Shot Optimization Guide](docs/ONE_SHOT_OPTIMIZATION_GUIDE.md)
- [API Reference](docs/API_REFERENCE.md)
- [Testing Guide](docs/TESTING_GUIDE.md)
- [Integration Guides](docs/)

## 🛠️ Development

### Project Structure
```
├── backend/                 # FastAPI backend
│   ├── app/
│   │   ├── services/       # Business logic
│   │   ├── routers/        # API endpoints
│   │   ├── models/         # Data models
│   │   └── database/       # Database configuration
│   └── tests/              # Test files
├── frontend/               # Next.js frontend
│   ├── app/               # App pages
│   ├── components/        # React components
│   └── lib/               # Utilities
├── docs/                  # Documentation
└── README.md
```

### Key Services
- **OptimizedAnalysisService** - Main analysis service with one-shot optimization
- **OptimizedLLMService** - Single-call LLM service
- **DocumentService** - Document management
- **VectorService** - Vector database operations

### Adding New Features
1. Create service in `backend/app/services/`
2. Add router in `backend/app/routers/`
3. Update models in `backend/app/models/`
4. Add tests in `backend/tests/`
5. Update documentation

## 🚀 Deployment

### Docker Deployment
```bash
# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Production Considerations
- Use HTTPS in production
- Configure proper database connections
- Set up monitoring and logging
- Implement rate limiting
- Use environment-specific configurations

## 🤝 Contributing

1. Fork the repository
2. Create feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open Pull Request

### Code Standards
- Use Python type hints
- Follow PEP 8 style guide
- Add tests for new features
- Update documentation
- Use meaningful commit messages

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

For questions and support:
- Check the [documentation](docs/)
- Review [testing guide](docs/TESTING_GUIDE.md)
- Consult [API reference](docs/API_REFERENCE.md)
- Open an issue for bugs or feature requests

## 🔄 Version History

### v3.0.0 - One-Shot Optimization (Current)
- ✅ Implemented one-shot LLM optimization
- ✅ 75%+ reduction in LLM calls
- ✅ Enhanced performance and efficiency
- ✅ Comprehensive test coverage
- ✅ Updated documentation

### v2.0.0 - Enhanced Features
- Added vector database integration
- Improved threat modeling
- Enhanced export capabilities

### v1.0.0 - Initial Release
- Basic security analysis
- Component extraction
- Findings generation

---

**Built with ❤️ for security professionals**
