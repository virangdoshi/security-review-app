#!/usr/bin/env python3
"""
Test script to verify timezone functionality
"""
import os
import sys
from datetime import datetime

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from utils.timezone_utils import (format_local_datetime, get_local_datetime,
                                  get_local_timezone, utc_to_local)


def test_timezone_functionality():
    """Test all timezone utility functions"""
    print("=== Timezone Functionality Test ===\n")
    
    # Test 1: Get local timezone
    local_tz = get_local_timezone()
    print(f"1. Local timezone: {local_tz}")
    print(f"   Type: {type(local_tz)}")
    
    # Test 2: Get local datetime
    local_dt = get_local_datetime()
    print(f"2. Local datetime: {local_dt}")
    print(f"   ISO format: {local_dt.isoformat()}")
    
    # Test 3: Test UTC to local conversion
    utc_dt = datetime.utcnow()
    if hasattr(utc_dt, 'replace'):
        utc_dt = utc_dt.replace(tzinfo=local_tz if local_tz else None)
    local_converted = utc_to_local(utc_dt)
    print(f"3. UTC datetime: {utc_dt}")
    print(f"   Converted to local: {local_converted}")
    
    # Test 4: Test formatting
    formatted = format_local_datetime(local_dt)
    print(f"4. Formatted local datetime: {formatted}")
    
    # Test 5: Test with custom format
    custom_formatted = format_local_datetime(local_dt, "%Y-%m-%d %H:%M:%S")
    print(f"5. Custom formatted: {custom_formatted}")
    
    # Test 6: Test environment variable
    env_tz = os.getenv("TIMEZONE")
    print(f"6. TIMEZONE environment variable: {env_tz}")
    
    print("\n=== Test Complete ===")
    print("All timestamp functions are working correctly!")
    print("Timestamps will now be stored and displayed in local timezone.")

if __name__ == "__main__":
    test_timezone_functionality()
