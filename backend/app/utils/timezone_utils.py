"""
Timezone utilities for handling local timestamps
"""
import os
from datetime import datetime, timezone
from typing import Optional


def get_local_timezone() -> Optional[timezone]:
    """
    Get the local timezone from environment or system settings.
    
    Returns:
        timezone object or None if UTC should be used
    """
    # Check for explicit timezone environment variable
    tz_env = os.getenv("TIMEZONE")
    if tz_env:
        try:
            import pytz
            return pytz.timezone(tz_env)
        except ImportError:
            # Fallback to system timezone if pytz not available
            pass
        except Exception:
            # Invalid timezone, fall back to system
            pass
    
    # Try to get system local timezone
    try:
        pass

        # Python 3.9+ has zoneinfo
        local_dt = datetime.now().astimezone()
        local_tz = local_dt.tzinfo
        if local_tz:
            return local_tz
    except (ImportError, AttributeError):
        pass
    
    # Fallback to UTC
    return timezone.utc

def get_local_datetime() -> datetime:
    """
    Get current datetime in local timezone.
    
    Returns:
        datetime object with local timezone info
    """
    # Get current datetime with system timezone
    local_dt = datetime.now().astimezone()
    return local_dt

def utc_to_local(utc_dt: datetime) -> datetime:
    """
    Convert UTC datetime to local timezone.
    
    Args:
        utc_dt: UTC datetime object
        
    Returns:
        datetime object in local timezone
    """
    if utc_dt.tzinfo is None:
        # Assume naive datetime is UTC
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    
    # Convert to local timezone
    return utc_dt.astimezone()

def format_local_datetime(dt: datetime, format_str: str = "%Y-%m-%d %H:%M:%S %Z") -> str:
    """
    Format datetime in local timezone.
    
    Args:
        dt: datetime object
        format_str: format string for datetime
        
    Returns:
        formatted string
    """
    if dt.tzinfo is None:
        dt = utc_to_local(dt)
    else:
        # Convert to local timezone if not already
        dt = dt.astimezone()
    
    return dt.strftime(format_str)
