# Troubleshooting Guide

This guide helps you resolve common issues with Security Design Review Assistant.

## Authentication

**401 / redirected to login**
1. Use the app at http://localhost:3000 (Next.js rewrite + same-origin cookies). Calling the API origin alone will not send the UI cookie path correctly for browser features.
2. Sign in at `/login`. Tokens are HttpOnly cookies — not `localStorage`.
3. For scripts: `POST /api/auth/login/token` and send `Authorization: Bearer …`.

**Cannot create users**
- Self-registration is off by default (`ALLOW_SELF_REGISTRATION=false`). Use `python backend/scripts/create_admin.py` or Settings → Users as a superuser.

## Installation & Setup Issues

### Backend Won't Start

**Problem**: Backend fails to start with import errors
```bash
SyntaxError: invalid syntax in knowledge_integrations.py
```

**Solution**:
1. Check for syntax errors in router files
2. Ensure all dependencies are installed: `pip install -r requirements.txt`
3. Verify Python version: `python --version` (should be 3.12+)
4. Check database connection: Ensure PostgreSQL is running; run `alembic upgrade head`

### Frontend Build Errors

**Problem**: Next.js compilation fails
```
Module not found: Can't resolve '@/contexts/DarkModeContext'
```

**Solution**:
1. Install dependencies: `npm install`
2. Check if all context files exist in `/contexts/` directory
3. Verify `jsconfig.json` paths are correct
4. Clear Next.js cache: `rm -rf .next && npm run dev`

### Port Conflicts

**Problem**: Services can't start due to port conflicts
```
Port 3000 is already in use
Port 8000 is already in use
```

**Solution**:
1. Find processes using ports: `lsof -i :3000` and `lsof -i :8000`
2. Kill processes: `kill -9 <PID>`
3. Or use different ports in environment variables

## 🔑 Authentication & API Issues

### API Key Problems

**Problem**: "Invalid API key" errors
```
OpenAI API key is invalid or expired
```

**Solution**:
1. Verify API keys in `.env` file
2. Check if keys have sufficient credits
3. Ensure keys have correct permissions
4. Test keys with curl: `curl -H "Authorization: Bearer $OPENAI_API_KEY" https://api.openai.com/v1/models`

### Integration Authentication Failures

**Problem**: Confluence/Notion connections fail
```
Authentication failed - received login page
```

**Solution**:
1. Verify credentials in integration settings
2. Check if API tokens are expired
3. Ensure user has proper permissions
4. Test connection manually with curl

## 📄 Document Processing Issues

### Upload Failures

**Problem**: Document upload fails
```
File size exceeds limit
Unsupported file format
```

**Solution**:
1. Check file size limit (default: 10MB)
2. Ensure file is PDF, Markdown, or plain text
3. Verify file isn't corrupted
4. Check available disk space

### Analysis Timeouts

**Problem**: Security analysis takes too long or times out
```
Analysis timeout after 5 minutes
```

**Solution**:
1. Check if LLM APIs are responding
2. Reduce document size or split large documents
3. Verify internet connection
4. Check API rate limits

### Vector Database Issues

**Problem**: Pinecone connection errors
```
Pinecone connection timeout
Index not found
```

**Solution**:
1. Verify Pinecone API key and environment
2. Check if index exists in Pinecone dashboard
3. Ensure correct namespace configuration
4. Test connection manually

## 🌐 Network & Connectivity Issues

### CORS Errors

**Problem**: Browser shows CORS errors
```
Access to fetch at 'http://localhost:8000' has been blocked by CORS policy
```

**Solution**:
1. Check backend CORS configuration
2. Ensure frontend URL is in allowed origins
3. Verify both services are running
4. Check if using correct protocol (http vs https)

### Connection Refused

**Problem**: Can't connect to backend
```
ERR_CONNECTION_REFUSED
```

**Solution**:
1. Verify backend is running: `curl http://localhost:8000/health`
2. Check if correct port is used
3. Ensure no firewall blocking
4. Restart backend service

## 🗄️ Database Issues

### Connection Failures

**Problem**: Can't connect to MySQL
```
Connection to database failed
Unknown database "..." or connection refused
```

**Solution**:
1. If using Cloud SQL, ensure the Auth Proxy is running with your instance name: `CLOUD_SQL_INSTANCE=PROJECT:REGION:INSTANCE ./start-cloud-sql-proxy.sh`
2. Verify MySQL is reachable: `mysql -h 127.0.0.1 -P 3306 -u user -p -e "SELECT 1"`
3. Check database exists: `mysql ... -e "SHOW DATABASES;"`
4. Verify connection string in `.env` (use `mysql+pymysql://...@127.0.0.1:3306/security_review`)
5. Create database if needed: `mysql ... -e "CREATE DATABASE security_review;"`

### Migration Issues

**Problem**: Database schema out of date
```
Column "..." does not exist
```

**Solution**:
1. Apply Alembic migrations: `cd backend && alembic upgrade head`
2. Confirm revision: `alembic current` (expect `20260422_audit_logs` or newer)
3. In production-like envs keep `APPLY_LEGACY_SCHEMA_ALTERS=false`
4. Verify DB permissions; restore from backup if schema is corrupted (see [ops/BACKUP_RESTORE.md](ops/BACKUP_RESTORE.md))

## 🐛 Debugging Tips

### Enable Debug Mode

Set environment variable:
```bash
DEBUG=true
LOG_LEVEL=debug
```

### Check Logs

Backend logs:
```bash
tail -f backend/backend.log
```

Frontend logs:
```bash
# Check browser console
# Or check Next.js logs
```

### Test Individual Components

Test backend health:
```bash
curl http://localhost:8000/health
```

Test frontend:
```bash
curl http://localhost:3000
```

Test API endpoints:
```bash
curl http://localhost:8000/api/analysis/status
```

## 🆘 Getting Help

### Check System Status

1. **Backend Health**: Visit `http://localhost:8000/health`
2. **Frontend**: Visit `http://localhost:3000`
3. **Database**: Check PostgreSQL status
4. **External APIs**: Test OpenAI/Pinecone connections

### Collect Debug Information

When reporting issues, include:
1. Error messages (full stack traces)
2. System information (OS, Python/Node versions)
3. Configuration (redacted API keys)
4. Steps to reproduce
5. Expected vs actual behavior

### Contact Support

If you're still stuck:
1. **Email**: support@securityreview.com
2. **AI Chat**: Use the built-in chat assistant
3. **Documentation**: Check [FAQ](FAQ.md) and [Usage Guide](USAGE_GUIDE.md)
4. **Community**: Check GitHub issues and discussions

---

## 📋 Quick Reference

| Issue | Check | Solution |
|-------|--------|----------|
| Backend won't start | `python --version`, dependencies | Reinstall dependencies, check syntax |
| Frontend errors | `npm list`, browser console | Clear cache, reinstall packages |
| API key errors | `.env` file, API dashboard | Verify keys, check credits |
| Upload fails | File size, format | Check file limits and format |
| Analysis timeout | Network, API status | Check connection, reduce file size |
| Database errors | PostgreSQL status, connection string | Restart DB, verify config |

Remember: Most issues are resolved by checking configuration files and ensuring all services are running properly.
