#!/usr/bin/env python3
"""
Raw LLM Output Capture System

This script demonstrates and manages the comprehensive raw output capture system
for all LLM transactions in the security analysis pipeline.
"""

import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

class RawOutputManager:
    """Manages raw LLM output capture and storage"""
    
    def __init__(self, storage_dir: str = "raw_llm_outputs"):
        self.storage_dir = storage_dir
        self.ensure_storage_dir()
    
    def ensure_storage_dir(self):
        """Ensure the storage directory exists"""
        os.makedirs(self.storage_dir, exist_ok=True)
    
    def store_raw_output(self, 
                        transaction_id: str,
                        operation: str,
                        provider: str,
                        model: str,
                        raw_response: str,
                        usage: Dict[str, Any] = None,
                        api_duration_ms: int = None,
                        finish_reason: str = None,
                        additional_metadata: Dict[str, Any] = None) -> str:
        """
        Store raw LLM output to file system
        
        Args:
            transaction_id: Unique transaction identifier
            operation: Operation type
            provider: LLM provider
            model: Model name
            raw_response: Raw LLM response
            usage: Token usage information
            api_duration_ms: API call duration
            finish_reason: Response finish reason
            additional_metadata: Additional metadata
            
        Returns:
            Path to stored file
        """
        timestamp = datetime.utcnow().isoformat()
        
        # Create comprehensive capture record
        capture_data = {
            'transaction_id': transaction_id,
            'timestamp': timestamp,
            'operation': operation,
            'provider': provider,
            'model': model,
            'raw_response': raw_response,
            'response_length': len(raw_response),
            'usage': usage or {},
            'api_duration_ms': api_duration_ms,
            'finish_reason': finish_reason,
            'captured_at': timestamp,
            'additional_metadata': additional_metadata or {}
        }
        
        # Generate filename
        filename = f"{operation}_{provider}_{model}_{transaction_id}_{timestamp.replace(':', '-')}.json"
        filepath = os.path.join(self.storage_dir, filename)
        
        # Store to file
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(capture_data, f, indent=2, ensure_ascii=False)
        
        print(f"📝 Raw output stored: {filepath}")
        return filepath
    
    def get_raw_output(self, transaction_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve raw output by transaction ID"""
        for filename in os.listdir(self.storage_dir):
            if filename.endswith('.json') and transaction_id in filename:
                filepath = os.path.join(self.storage_dir, filename)
                with open(filepath, 'r', encoding='utf-8') as f:
                    return json.load(f)
        return None
    
    def list_raw_outputs(self, operation: str = None, provider: str = None) -> List[Dict[str, Any]]:
        """List all raw outputs with optional filtering"""
        outputs = []
        
        for filename in os.listdir(self.storage_dir):
            if not filename.endswith('.json'):
                continue
                
            filepath = os.path.join(self.storage_dir, filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            # Apply filters
            if operation and data.get('operation') != operation:
                continue
            if provider and data.get('provider') != provider:
                continue
                
            outputs.append({
                'filename': filename,
                'filepath': filepath,
                'transaction_id': data.get('transaction_id'),
                'operation': data.get('operation'),
                'provider': data.get('provider'),
                'model': data.get('model'),
                'timestamp': data.get('timestamp'),
                'response_length': data.get('response_length'),
                'usage': data.get('usage', {})
            })
        
        return sorted(outputs, key=lambda x: x['timestamp'], reverse=True)
    
    def analyze_usage(self) -> Dict[str, Any]:
        """Analyze token usage across all captured outputs"""
        outputs = self.list_raw_outputs()
        
        total_tokens = 0
        total_prompt_tokens = 0
        total_completion_tokens = 0
        provider_stats = {}
        operation_stats = {}
        model_stats = {}
        
        for output in outputs:
            usage = output.get('usage', {})
            tokens = usage.get('total_tokens', 0) or usage.get('input_tokens', 0) + usage.get('output_tokens', 0)
            prompt_tokens = usage.get('prompt_tokens', 0) or usage.get('input_tokens', 0)
            completion_tokens = usage.get('completion_tokens', 0) or usage.get('output_tokens', 0)
            
            total_tokens += tokens
            total_prompt_tokens += prompt_tokens
            total_completion_tokens += completion_tokens
            
            # Provider stats
            provider = output.get('provider', 'unknown')
            if provider not in provider_stats:
                provider_stats[provider] = {'tokens': 0, 'count': 0}
            provider_stats[provider]['tokens'] += tokens
            provider_stats[provider]['count'] += 1
            
            # Operation stats
            operation = output.get('operation', 'unknown')
            if operation not in operation_stats:
                operation_stats[operation] = {'tokens': 0, 'count': 0}
            operation_stats[operation]['tokens'] += tokens
            operation_stats[operation]['count'] += 1
            
            # Model stats
            model = output.get('model', 'unknown')
            if model not in model_stats:
                model_stats[model] = {'tokens': 0, 'count': 0}
            model_stats[model]['tokens'] += tokens
            model_stats[model]['count'] += 1
        
        return {
            'total_outputs': len(outputs),
            'total_tokens': total_tokens,
            'total_prompt_tokens': total_prompt_tokens,
            'total_completion_tokens': total_completion_tokens,
            'provider_stats': provider_stats,
            'operation_stats': operation_stats,
            'model_stats': model_stats
        }
    
    def cleanup_old_outputs(self, days: int = 30) -> int:
        """Clean up outputs older than specified days"""
        cutoff_time = datetime.utcnow().timestamp() - (days * 24 * 60 * 60)
        cleaned = 0
        
        for filename in os.listdir(self.storage_dir):
            if not filename.endswith('.json'):
                continue
                
            filepath = os.path.join(self.storage_dir, filename)
            file_mtime = os.path.getmtime(filepath)
            
            if file_mtime < cutoff_time:
                os.remove(filepath)
                cleaned += 1
                print(f"🗑️  Removed old output: {filename}")
        
        return cleaned

def demonstrate_raw_output_capture():
    """Demonstrate the raw output capture system"""
    print("🔧 Raw LLM Output Capture System")
    print("=" * 50)
    
    manager = RawOutputManager()
    
    # Example raw output capture
    example_raw_response = """
    {
      "components": [
        {
          "name": "User Authentication Service",
          "type": "api",
          "description": "Handles user login, registration, and session management",
          "trust_boundary": "External"
        },
        {
          "name": "Database",
          "type": "database",
          "description": "PostgreSQL database storing user data and application state",
          "trust_boundary": "Internal"
        }
      ]
    }
    """
    
    # Store example output
    filepath = manager.store_raw_output(
        transaction_id="demo123",
        operation="extract_components",
        provider="openai",
        model="gpt-4o-mini",
        raw_response=example_raw_response,
        usage={
            "prompt_tokens": 150,
            "completion_tokens": 200,
            "total_tokens": 350
        },
        api_duration_ms=1250,
        finish_reason="stop"
    )
    
    print(f"\n✅ Example raw output stored: {filepath}")
    
    # List all outputs
    outputs = manager.list_raw_outputs()
    print(f"\n📋 Total captured outputs: {len(outputs)}")
    
    # Analyze usage
    usage_analysis = manager.analyze_usage()
    print(f"\n📊 Usage Analysis:")
    print(f"  Total outputs: {usage_analysis['total_outputs']}")
    print(f"  Total tokens: {usage_analysis['total_tokens']}")
    print(f"  Provider breakdown: {usage_analysis['provider_stats']}")
    print(f"  Operation breakdown: {usage_analysis['operation_stats']}")
    
    print(f"\n🎯 Raw Output Capture Features:")
    print(f"  • Automatic capture for all LLM transactions")
    print(f"  • Structured JSON storage with metadata")
    print(f"  • Token usage tracking and analysis")
    print(f"  • Provider and operation filtering")
    print(f"  • Usage statistics and reporting")
    print(f"  • Automatic cleanup of old outputs")
    
    print(f"\n📁 Storage Location: {manager.storage_dir}")
    print(f"🔍 Search by transaction ID: manager.get_raw_output('demo123')")
    print(f"📈 Usage analysis: manager.analyze_usage()")
    print(f"🗑️  Cleanup old outputs: manager.cleanup_old_outputs(days=30)")

if __name__ == "__main__":
    demonstrate_raw_output_capture()
