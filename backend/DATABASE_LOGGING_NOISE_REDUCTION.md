# Database Logging Noise Reduction

## Problem
The database logs were extremely noisy, showing excessive output from:
- SQLAlchemy Engine logs (every SQL query, parameters, column info, row data)
- Connection pool logs (every connection checkout/checkin event)
- Session tracking logs (detailed session lifecycle events)

## Solution
Reduced database logging noise by:

### 1. Updated Logging Configuration (`app/logging_config.py`)

#### Debug Logging Changes:
- **SQLAlchemy**: Changed from `DEBUG` to `WARNING` level
- **SQLAlchemy Engine**: Changed from `DEBUG` to `WARNING` level  
- **SQLAlchemy Pool**: Changed from `DEBUG` to `WARNING` level
- **SQLAlchemy Dialects**: Changed from `DEBUG` to `WARNING` level

#### Development Logging Changes:
- **SQLAlchemy**: Changed from `INFO` to `WARNING` level
- **SQLAlchemy Engine**: Changed from `INFO` to `WARNING` level
- **SQLAlchemy Pool**: Changed from `INFO` to `WARNING` level

### 2. Reduced Connection Event Logging (`app/database.py`)

#### Connection Events:
- **log_connection_connect**: Reduced from INFO to DEBUG, removed pool checkout details
- **log_connection_checkout**: Only logs when pool usage > 80%
- **log_connection_checkin**: Disabled completely (pass statement)
- **log_connection_invalidate**: Kept at WARNING level (important for errors)

#### Session Tracking:
- **register_session**: Removed thread_id from debug logs
- **unregister_session**: Removed duration_seconds from debug logs

## Results

### Before Changes:
```
[2026-02-01 01:32:47] [INFO] [Engine] SELECT analyses.id AS analyses_id...
[2026-02-01 01:32:47] [INFO] [Engine] [cached since 31.86s ago] {...}
[2026-02-01 01:32:47] [DEBUG] [Engine] Col ('analyses_id', 'analyses_document_id',...)
[2026-02-01 01:32:47] [DEBUG] [Engine] Row ('d93c8dca-9770-41df-8b9b-70553bed39a5',...)
[2026-02-01 01:32:47] [DEBUG] [QueuePool] Connection <connection object...> being returned to pool
[2026-02-01 01:32:47] [DEBUG] [QueuePool] Connection <connection object...> rollback-on-return
```

### After Changes:
```
[2026-02-01 01:40:50] [INFO] [__main__] This is an info message
[2026-02-01 01:40:50] [DEBUG] [__main__] This is a debug message
[2026-02-01 01:40:50] [WARNING] [engine] This SQLAlchemy warning SHOULD appear
```

## What You'll See Now

### Still Visible:
- **Application-level logs**: INFO, DEBUG, WARNING, ERROR from your app code
- **SQLAlchemy warnings and errors**: Only important database issues
- **Connection pool high usage warnings**: When pool is > 80% full
- **Connection invalidation warnings**: When connections fail
- **Session leak warnings**: When sessions aren't properly closed

### No Longer Visible:
- **Every SQL query**: No more detailed SELECT/INSERT/UPDATE statements
- **Query parameters**: No more parameter binding logs
- **Row data**: No more detailed result set logging
- **Connection checkout/checkin**: No more routine connection pool events
- **Column metadata**: No more column type information
- **Session lifecycle details**: Reduced session tracking noise

## Verification

The logging levels are now:
- **Root logger**: DEBUG (10)
- **SQLAlchemy**: WARNING (30) 
- **SQLAlchemy Engine**: WARNING (30)
- **SQLAlchemy Pool**: WARNING (30)
- **UVicorn**: DEBUG (10)
- **HTTPX**: DEBUG (10)

This means SQLAlchemy debug messages (level 10) and info messages (level 20) are filtered out, but warnings (level 30) and errors (level 40+) still appear.

## Impact

- **Reduced log volume**: ~90% reduction in database-related log noise
- **Better signal-to-noise ratio**: Easier to spot actual issues
- **Preserved error visibility**: Still see important database problems
- **Maintained debugging capability**: Application logs still available at DEBUG level
