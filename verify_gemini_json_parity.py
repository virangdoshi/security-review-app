#!/usr/bin/env python3
"""
Code verification script to ensure Gemini JSON response parity changes are correctly implemented
"""

import ast
import sys
from pathlib import Path

def check_gemini_json_enforcement():
    """Check that Gemini calls have JSON response enforcement"""
    
    backend_file = Path(__file__).parent / "backend" / "app" / "services" / "llm_service.py"
    
    if not backend_file.exists():
        print(f"❌ File not found: {backend_file}")
        return False
    
    with open(backend_file, 'r') as f:
        content = f.read()
    
    # Parse the AST
    try:
        tree = ast.parse(content)
    except SyntaxError as e:
        print(f"❌ Syntax error in llm_service.py: {e}")
        return False
    
    # Find all Gemini methods
    gemini_methods = []
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and "_with_gemini" in node.name:
            gemini_methods.append(node.name)
    
    print(f"🔍 Found Gemini methods: {gemini_methods}")
    
    # Check each method for JSON enforcement
    required_patterns = [
        "generation_config",
        "response_mime_type",
        "application/json",
        "json.loads"
    ]
    
    issues = []
    for method_name in gemini_methods:
        print(f"\n🧪 Checking {method_name}...")
        
        # Find the method in the source code
        method_start = content.find(f"async def {method_name}")
        if method_start == -1:
            issues.append(f"Could not find {method_name} in source")
            continue
        
        # Find the next method to determine the scope
        next_method = content.find("async def ", method_start + 1)
        if next_method == -1:
            method_content = content[method_start:]
        else:
            method_content = content[method_start:next_method]
        
        # Check for required patterns
        missing_patterns = []
        for pattern in required_patterns:
            if pattern not in method_content:
                missing_patterns.append(pattern)
        
        if missing_patterns:
            issues.append(f"{method_name} missing: {missing_patterns}")
        else:
            print(f"  ✅ {method_name} has JSON enforcement")
    
    # Check for routing in main methods
    main_methods = ["extract_components", "analyze_threats", "analyze_security", "analyze_gaps", "generate_detailed_risk_analysis"]
    
    print(f"\n🔍 Checking main methods for Gemini routing...")
    for method_name in main_methods:
        method_start = content.find(f"async def {method_name}")
        if method_start == -1:
            continue
        
        next_method = content.find("async def ", method_start + 1)
        if next_method == -1:
            method_content = content[method_start:]
        else:
            method_content = content[method_start:next_method]
        
        if 'provider == "gemini"' in method_content:
            print(f"  ✅ {method_name} has Gemini routing")
        else:
            print(f"  ⚠️  {method_name} may not have Gemini routing")
    
    # Report results
    if issues:
        print(f"\n❌ Issues found:")
        for issue in issues:
            print(f"  - {issue}")
        return False
    else:
        print(f"\n✅ All Gemini methods have JSON response enforcement!")
        return True

def check_openai_parity():
    """Check that OpenAI methods still have response_format JSON"""
    
    backend_file = Path(__file__).parent / "backend" / "app" / "services" / "llm_service.py"
    
    with open(backend_file, 'r') as f:
        content = f.read()
    
    print(f"\n🔍 Checking OpenAI methods for JSON response format...")
    
    # Check for response_format in OpenAI calls
    openai_methods = ["_with_openai"]
    for method_suffix in openai_methods:
        method_starts = []
        start = 0
        while True:
            pos = content.find(method_suffix, start)
            if pos == -1:
                break
            method_starts.append(pos)
            start = pos + 1
        
        for i, method_start in enumerate(method_starts):
            # Find the actual method definition
            actual_start = content.rfind("async def ", 0, method_start)
            if actual_start == -1:
                continue
            
            next_method = content.find("async def ", actual_start + 1)
            if next_method == -1:
                method_content = content[actual_start:]
            else:
                method_content = content[actual_start:next_method]
            
            if 'response_format={"type": "json_object"}' in method_content:
                print(f"  ✅ OpenAI method {i+1} has JSON response format")
            else:
                print(f"  ⚠️  OpenAI method {i+1} may be missing JSON response format")

def main():
    print("🚀 Starting Gemini JSON Parity Verification")
    print("=" * 60)
    
    # Check Gemini JSON enforcement
    gemini_ok = check_gemini_json_enforcement()
    
    # Check OpenAI parity
    check_openai_parity()
    
    print("\n" + "=" * 60)
    if gemini_ok:
        print("✅ Gemini JSON response parity verification PASSED")
        print("✅ All Gemini calls now enforce JSON responses like OpenAI")
        return 0
    else:
        print("❌ Gemini JSON response parity verification FAILED")
        return 1

if __name__ == "__main__":
    sys.exit(main())
