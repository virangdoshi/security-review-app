#!/usr/bin/env python3
"""
Script to enable verbose LLM logging for debugging
"""

import os
import sys

def enable_verbose_logging():
    """Enable verbose LLM logging environment variables"""
    
    print("🔧 Enabling Verbose LLM Logging")
    print("=" * 50)
    
    # Set environment variables for verbose logging
    env_vars = {
        "TRACE_LLM": "true",
        "TRACE_LLM_CONTEXT": "true", 
        "TRACE_LLM_FULL": "true",
        "TRACE_SECURITY_REVIEW": "true"
    }
    
    for var, value in env_vars.items():
        os.environ[var] = value
        print(f"✅ {var} = {value}")
    
    print("\n📝 Logging Levels Enabled:")
    print("  • TRACE_LLM: Basic LLM transaction logging")
    print("  • TRACE_LLM_CONTEXT: Request/response context logging")
    print("  • TRACE_LLM_FULL: Full request/response content logging")
    print("  • TRACE_SECURITY_REVIEW: Security review specific logging")
    
    print("\n🚀 To use these settings:")
    print("  1. Export these variables in your shell:")
    for var, value in env_vars.items():
        print(f"     export {var}={value}")
    
    print("\n  2. Or add them to your .env file:")
    for var, value in env_vars.items():
        print(f"     {var}={value}")
    
    print("\n  3. Or run the backend with these variables:")
    cmd = " ".join([f"{var}={value}" for var, value in env_vars.items()])
    print(f"     {cmd} python -m uvicorn app.main:app --reload")
    
    print("\n📊 What you'll see in logs:")
    print("  • 🤖 LLM Transaction Started/Completed")
    print("  • 📤 LLM Request Details (model, tokens, etc.)")
    print("  • 📄 LLM Request Context (content preview)")
    print("  • 📝 LLM Full Request Content (if enabled)")
    print("  • 📥 LLM Response Received (timing, usage stats)")
    print("  • 📖 LLM Full Response Content (if enabled)")
    print("  • 🔍 Input/Output moderation details")
    print("  • ✅ Success/❌ Failure with detailed error info")
    print("  • 🔄 Provider routing and validation")
    
    print("\n⚠️  Warning:")
    print("  • TRACE_LLM_FULL logs sensitive content")
    print("  • Only use in development/debugging environments")
    print("  • Disable in production with: unset TRACE_LLM_FULL")

if __name__ == "__main__":
    enable_verbose_logging()
