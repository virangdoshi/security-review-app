# API Key Management Guide

This guide explains how to configure and manage personal API keys for OpenAI, Anthropic, and Gemini with the Security Design Review Assistant.

**Auth for API examples:** obtain a token with `POST /api/auth/login/token`, then pass `Authorization: Bearer …`. Browser Settings UI uses the HttpOnly session cookie instead (no Bearer header). Routes also exist under `/api/v1/...`.

## Overview

The system supports using your personal API keys instead of environment variables, providing better control over costs, usage tracking, and security. All API keys are encrypted (`FERNET_KEY`) and stored in the database.

## 🛡️ Security Features

- **Encrypted Storage**: All API keys are encrypted using Fernet encryption
- **Usage Tracking**: Track when keys are used and how often
- **Key Validation**: Validate API keys before saving them
- **Access Control**: Only you can see and manage your API keys
- **Fail-Safe**: System continues working with environment keys if personal keys fail

## 🔧 Setting Up API Keys

### Via Frontend UI

1. Navigate to **Settings** tab
2. Click **API Keys** section
3. Add your OpenAI and/or Anthropic API keys
4. Test the connection to validate keys
5. Save your configuration

### Via API

#### Add OpenAI Key
```bash
curl -X POST "http://localhost:8000/api/user/api-keys" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "provider": "openai",
    "api_key": "sk-...",
    "key_name": "Personal OpenAI Key"
  }'
```

#### Add Anthropic Key
```bash
curl -X POST "http://localhost:8000/api/user/api-keys" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "provider": "anthropic",
    "api_key": "sk-ant-...",
    "key_name": "Personal Anthropic Key"
  }'
```

### Update Keys
```bash
curl -X PUT "http://localhost:8000/api/user/api-keys/{key_id}" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "key_name": "Updated Key Name"
  }'
```

### Delete Keys
```bash
curl -X DELETE "http://localhost:8000/api/user/api-keys/{key_id}" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## 📊 Managing API Keys

### List All Keys
```bash
curl -X GET "http://localhost:8000/api/user/api-keys" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

Response:
```json
{
  "openai": {
    "configured": true,
    "key_count": 2,
    "keys": [
      {
        "id": "key_123",
        "key_name": "Personal OpenAI Key",
        "last_used": "2024-01-15T10:30:00Z"
      }
    ]
  },
  "anthropic": {
    "configured": false,
    "key_count": 0,
    "keys": []
  }
}
```

### Get Key Status
```bash
curl -X GET "http://localhost:8000/api/user/llm-keys/status" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## 🔍 API Key Validation

The system validates API keys before saving them:

### OpenAI Validation
- Tests basic API connectivity
- Verifies the key format
- Checks account permissions

### Anthropic Validation
- Tests with a minimal API call
- Verifies the key format
- Checks account permissions

## 💰 Cost Management

### Usage Tracking
- **Last Used**: Timestamp of last usage
- **Usage Count**: Total number of times the key was used
- **Performance**: Response times and token usage

### Key Rotation
- **Multiple Keys**: Add multiple keys per provider for redundancy
- **Same-provider key selection**: The active key for the selected provider is used (no automatic hop to another vendor)
- **Manual Rotation**: Delete and re-add keys as needed

### Budget Control
- **Token Limits**: Monitor OpenAI token usage
- **Rate Limits**: Track API rate limits
- **Cost Alerts**: Set up notifications for usage thresholds

## 🔐 Environment Key Fallback (same provider only)

If a personal API key is not configured for the **selected** provider, the system uses that provider's environment variable:

```python
# Priority order (per provider — never switches OpenAI ↔ Gemini ↔ Anthropic):
1. User's personal API key for the selected provider
2. Matching env var (OPENAI_API_KEY, GEMINI_API_KEY, or ANTHROPIC_API_KEY)
3. For **local / Ollama**, configure base URL and model in Settings (see [LOCAL_LLM_GUIDE.md](LOCAL_LLM_GUIDE.md)); no cloud API key required
4. Error — configure that provider or switch provider in Settings
```

OpenAI model retries (e.g. empty completion → `OPENAI_SECURITY_FALLBACK_MODEL`) stay on OpenAI.
## 🚨 Best Practices

### Key Security
- **Never Share Keys**: Keep your API keys private
- **Regular Rotation**: Rotate keys periodically
- **Minimal Permissions**: Use keys with minimal required permissions
- **Monitor Usage**: Track unusual usage patterns

### Key Management
- **Descriptive Names**: Use clear, identifiable names
- **Multiple Keys**: Maintain backup keys for redundancy
- **Version Control**: Track key changes over time
- **Secure Storage**: Use password managers or secure storage

### Cost Optimization
- **Usage Monitoring**: Track token consumption
- **Rate Limiting**: Be aware of API rate limits
- **Provider Selection**: Choose cost-effective providers for different tasks
- **Token Efficiency**: Use appropriate models for each task

## 🔧 Configuration

### Environment Variables
```bash
# .env
OPENAI_API_KEY=your_environment_key_here
ANTHROPIC_API_KEY=your_environment_key_here
DEFAULT_LLM_PROVIDER=openai
```

### Default Provider
Set which LLM provider to use when both are available:

```bash
DEFAULT_LLM_PROVIDER=openai  # or "anthropic"
```

## 📱 Monitoring and Analytics

### Usage Statistics
```bash
curl -X GET "http://localhost:8000/api/user/api-keys/stats" \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Audit Logs
All API key operations are logged with:
- Timestamp
- User ID
- Operation type (add, update, delete, use)
- Provider
- Success/failure status

## 🛠️ Troubleshooting

### Common Issues

**API Key Not Working**
- Verify key format and permissions
- Check if key is active and valid
- Ensure proper network connectivity

**Key Validation Failed**
- Check API key format
- Verify account permissions
- Test with API provider directly

**Fallback Not Working**
- Ensure environment variables are set
- Check system logs for errors
- Verify API provider status

**Keys Not Persisting**
- Check database connection
- Verify encryption key availability
- Review system logs for errors

### Debug Mode
Enable debug mode for detailed logging:

```bash
# In .env.local
DEBUG=true
LOG_LEVEL=debug
```

## 🔗 API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/user/api-keys` | Add new API key |
| GET | `/api/user/api-keys` | List all API keys |
| PUT | `/api/user/api-keys/{id}` | Update API key |
| DELETE | `/api/user/api-keys/{id}` | Delete API key |
| GET | `/api/user/llm-keys/status` | Get key status |
| POST | `/api/user/llm-keys/update` | Update LLM keys |

### Response Formats

#### API Key Response
```json
{
  "id": "key_123",
  "provider": "openai",
  "key_name": "Personal OpenAI Key",
  "created_at": "2024-01-15T10:30:00Z",
  "last_used": "2024-01-15T15:45:00Z",
  "usage_count": 25
}
```

#### Status Response
```json
{
  "openai": {
    "configured": true,
    "key_count": 1,
    "keys": [...]
  },
  "anthropic": {
    "configured": false,
    "key_count": 0,
    "keys": []
  }
}
```

## 📚 Additional Resources

- [OpenAI API Documentation](https://platform.openai.com/docs/api-reference)
- [Anthropic API Documentation](https://docs.anthropic.com/claude/reference/)
- [Moderation Guide](MODERATION_GUIDE.md) - Content safety policies
- [Quick Start Guide](../README.md#run-the-application) - Environment setup
- [Troubleshooting Guide](TROUBLESHOOTING.md) - Common issues
