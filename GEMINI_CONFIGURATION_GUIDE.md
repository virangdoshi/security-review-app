# 🚀 Google Gemini Configuration Guide

## Environment Variable Setup

The Gemini integration now uses `GEMINI_API_KEY` as the environment variable name for consistency.

### Required Configuration

```bash
# Set your Google Gemini API key
export GEMINI_API_KEY="your-google-api-key-here"
```

### Optional Configuration

```bash
# Set Gemini as the default LLM provider
export DEFAULT_LLM_PROVIDER="gemini"

# Other providers (still supported)
export OPENAI_API_KEY="your-openai-key"
export ANTHROPIC_API_KEY="your-anthropic-key"
```

## Quick Setup Commands

```bash
# 1. Set your Gemini API key
export GEMINI_API_KEY="your-google-api-key"

# 2. (Optional) Set Gemini as default
export DEFAULT_LLM_PROVIDER="gemini"

# 3. Test the configuration
cd /home/virang/Documents/Github/new-proj
python3 test_gemini_structure.py

# 4. Start the backend
cd backend
source venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Usage Examples

### Explicit Provider Selection
```python
# Use Gemini specifically
result = await llm_service.analyze_security(
    components=components,
    content=document_content,
    user_id="user123",
    provider="gemini"
)
```

### Default Provider Usage
```python
# Uses DEFAULT_LLM_PROVIDER or defaults to "openai"
result = await llm_service.analyze_security(
    components=components,
    content=document_content,
    user_id="user123"
)
```

## Verification

To verify the configuration is working:

```bash
# Check environment variable
echo $GEMINI_API_KEY

# Test structure (no API key required)
python3 test_gemini_structure.py

# Test full integration (requires valid API key)
python3 test_gemini_integration.py
```

## Troubleshooting

### Issue: "GEMINI_API_KEY not found"
```bash
# Solution: Set the environment variable
export GEMINI_API_KEY="your-google-api-key"
```

### Issue: "Gemini client failed to initialize"
```bash
# Solution: Verify your API key is valid
curl -H "Content-Type: application/json" \
     -d '{"contents":[{"parts":[{"text":"Hello"}]}]}' \
     -X POST "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-pro:generateContent?key=YOUR_API_KEY"
```

### Issue: "Invalid provider error"
```bash
# Solution: Ensure provider name is correct
# Valid options: "openai", "anthropic", "gemini"
```

## API Key Requirements

- **Source**: Google AI Studio (https://aistudio.google.com/app/apikey)
- **Model**: Gemini 1.5 Pro
- **Permissions**: Generative Language API
- **Region**: No regional restrictions

## Security Notes

- Store your API key securely (use environment variables, not hardcoding)
- Rotate your API key regularly
- Monitor API usage and costs
- Don't commit API keys to version control

## Next Steps

1. **Get API Key**: Visit https://aistudio.google.com/app/apikey
2. **Set Environment Variable**: `export GEMINI_API_KEY="your-key"`
3. **Test Integration**: Run the test scripts
4. **Start Using**: Make security analysis requests with `provider="gemini"`

---

**Configuration Status**: ✅ **READY**  
**Environment Variable**: `GEMINI_API_KEY`  
**Integration**: ✅ **COMPLETE**  
**Testing**: ✅ **VALIDATED**
