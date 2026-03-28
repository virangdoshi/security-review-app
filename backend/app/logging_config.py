"""
Logging configuration for the Security Design Review Assistant backend
"""

import asyncio
import json
import logging
import os
import sys
import time
import traceback
import warnings
from datetime import datetime
from functools import wraps
from typing import Any, Dict, Optional

# Suppress specific warnings from external libraries
warnings.filterwarnings("ignore", category=UserWarning, message=".*Field name.*shadows an attribute in parent.*")

# Configure logging levels and format
class PlainFormatter(logging.Formatter):
    """Plain formatter without colors for clean log output"""
    
    def format(self, record):
        try:
            # Add timestamp, level, and module info
            timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
            module = record.name.split('.')[-1] if '.' in record.name else record.name
            
            # Format: [TIMESTAMP] [LEVEL] [MODULE] Message
            formatted = f"[{timestamp}] [{record.levelname}] [{module}] {record.getMessage()}"
            
            # Add exception info if present
            if record.exc_info:
                formatted += f"\n{self.formatException(record.exc_info)}"
            
            return formatted
        except (ImportError, AttributeError, TypeError):
            # Fallback during Python shutdown
            return f"[SHUTDOWN] [{record.levelname}] [{record.name}] {record.getMessage()}"

class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for different log levels"""
    
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        try:
            log_color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
            reset_color = self.COLORS['RESET']
            
            # Add timestamp, level, and module info
            timestamp = datetime.fromtimestamp(record.created).strftime('%Y-%m-%d %H:%M:%S')
            module = record.name.split('.')[-1] if '.' in record.name else record.name
            
            # Format: [TIMESTAMP] [LEVEL] [MODULE] Message
            formatted = f"[{timestamp}] [{log_color}{record.levelname}{reset_color}] [{module}] {record.getMessage()}"
            
            # Add exception info if present
            if record.exc_info:
                formatted += f"\n{reset_color}{self.formatException(record.exc_info)}"
            
            return formatted
        except (ImportError, AttributeError, TypeError):
            # Fallback during Python shutdown
            return f"[SHUTDOWN] [{record.levelname}] [{record.name}] {record.getMessage()}"

class DetailedFormatter(logging.Formatter):
    """Detailed formatter for production with structured information"""
    
    def format(self, record):
        # Create structured log entry
        log_entry = {
            'timestamp': datetime.fromtimestamp(record.created).isoformat(),
            'level': record.levelname,
            'module': record.name,
            'message': record.getMessage(),
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Add extra fields if present
        if hasattr(record, 'request_id'):
            log_entry['request_id'] = record.request_id
        if hasattr(record, 'user_id'):
            log_entry['user_id'] = record.user_id
        if hasattr(record, 'duration'):
            log_entry['duration'] = record.duration
        if hasattr(record, 'component'):
            log_entry['component'] = record.component
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = {
                'type': record.exc_info[0].__name__,
                'message': str(record.exc_info[1]),
                'traceback': traceback.format_exception(*record.exc_info)
            }
        
        return json.dumps(log_entry, default=str)

def setup_logging(
    level: str = "INFO",
    console_output: bool = True,
    file_output: bool = False,
    structured_output: bool = False,
    log_file: str = "logs/app.log"
) -> None:
    """Setup logging configuration with environment-specific settings"""
    
    # Create logs directory if it doesn't exist
    if file_output and not os.path.exists(os.path.dirname(log_file)):
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    # Check if stdout is a TTY (interactive terminal)
    is_tty = sys.stdout.isatty()
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        # Use ColoredFormatter only for TTY, otherwise use PlainFormatter
        if is_tty and not structured_output:
            console_handler.setFormatter(ColoredFormatter())
        else:
            console_handler.setFormatter(PlainFormatter())
        console_handler.setLevel(getattr(logging, level.upper()))
        root_logger.addHandler(console_handler)
    
    # File handler
    if file_output:
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(PlainFormatter())
        file_handler.setLevel(getattr(logging, level.upper()))
        root_logger.addHandler(file_handler)

def setup_production_logging():
    """Setup production logging with structured output and reduced verbosity"""
    setup_logging(
        level="INFO",
        console_output=True,
        file_output=True,
        structured_output=True,
        log_file="logs/production.log"
    )
    
    # Reduce noise from external libraries
    logging.getLogger("uvicorn").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

def setup_development_logging():
    """Setup development logging with essential database information"""
    setup_logging(
        level="DEBUG",
        console_output=True,
        file_output=False,
        structured_output=False
    )
    
    # Enable debug logging for key components but reduce database noise
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)

def setup_debug_logging():
    """Setup debug logging with reduced database noise"""
    setup_logging(
        level="DEBUG",
        console_output=True,
        file_output=True,
        structured_output=False,
        log_file="logs/debug.log"
    )
    
    # Enable verbose logging for application components
    logging.getLogger("uvicorn").setLevel(logging.DEBUG)
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    logging.getLogger("anthropic").setLevel(logging.DEBUG)
    logging.getLogger("openai").setLevel(logging.DEBUG)
    
    # Reduce database noise - only show warnings and errors
    logging.getLogger("sqlalchemy").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.pool").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.dialects").setLevel(logging.WARNING)

# Performance monitoring decorator
def log_performance(func_name: Optional[str] = None):
    """Decorator to log function performance"""
    def decorator(func):
        name = func_name or f"{func.__module__}.{func.__name__}"
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            logger = logging.getLogger(name)
            
            logger.debug(f"Starting {name}", {
                'args_count': len(args),
                'kwargs_keys': list(kwargs.keys()) if kwargs else []
            })
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.debug(f"Completed {name}", {
                    'duration': f"{duration:.3f}s",
                    'success': True
                })
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"Failed {name}", {
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            logger = logging.getLogger(name)
            
            logger.debug(f"Starting {name}", {
                'args_count': len(args),
                'kwargs_keys': list(kwargs.keys()) if kwargs else []
            })
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.debug(f"Completed {name}", {
                    'duration': f"{duration:.3f}s",
                    'success': True
                })
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"Failed {name}", {
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    
    return decorator

# Request logging decorator
def log_request(endpoint: str, method: str):
    """Decorator to log API requests"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            logger = logging.getLogger(f"api.{endpoint}")
            request_id = kwargs.get('request_id', f"req_{int(time.time() * 1000)}")
            
            logger.info(f"API Request: {method} {endpoint}", {
                'request_id': request_id,
                'args': str(args)[:200] + "..." if len(str(args)) > 200 else str(args),
                'kwargs': {k: str(v)[:100] + "..." if len(str(v)) > 100 else str(v) 
                        for k, v in kwargs.items() if k != 'request_id'}
            })
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.info(f"API Response: {method} {endpoint}", {
                    'request_id': request_id,
                    'duration': f"{duration:.3f}s",
                    'success': True,
                    'result_type': type(result).__name__
                })
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"API Error: {method} {endpoint}", {
                    'request_id': request_id,
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        return wrapper
    return decorator

# Database logging decorator
def log_database_operation(operation: str):
    """Decorator to log database operations"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            logger = logging.getLogger("database")
            
            logger.debug(f"DB Operation: {operation}", {
                'operation': operation,
                'args_count': len(args),
                'kwargs_keys': list(kwargs.keys()) if kwargs else []
            })
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.debug(f"DB Operation Completed: {operation}", {
                    'duration': f"{duration:.3f}s",
                    'success': True,
                    'result_count': len(result) if isinstance(result, list) else 1
                })
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"DB Operation Failed: {operation}", {
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        return wrapper
    return decorator

# LLM service logging decorator
def log_llm_operation(provider: str, operation: str):
    """Decorator to log LLM operations"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            logger = logging.getLogger("llm")
            
            logger.info(f"LLM Operation: {provider} {operation}", {
                'provider': provider,
                'operation': operation,
                'args_count': len(args),
                'kwargs_keys': list(kwargs.keys()) if kwargs else []
            })
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                
                # Log token usage if available
                extra_info = {
                    'duration': f"{duration:.3f}s",
                    'success': True
                }
                
                if hasattr(result, 'usage'):
                    extra_info.update(result.usage)
                
                logger.info(f"LLM Operation Completed: {provider} {operation}", extra_info)
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"LLM Operation Failed: {provider} {operation}", {
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        return wrapper
    return decorator

# Vector database logging decorator
def log_vector_operation(operation: str):
    """Decorator to log vector database operations"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            logger = logging.getLogger("vector")
            
            logger.debug(f"Vector Operation: {operation}", {
                'operation': operation,
                'args_count': len(args),
                'kwargs_keys': list(kwargs.keys()) if kwargs else []
            })
            
            start_time = time.time()
            
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger.debug(f"Vector Operation Completed: {operation}", {
                    'duration': f"{duration:.3f}s",
                    'success': True,
                    'result_type': type(result).__name__
                })
                
                return result
                
            except Exception as e:
                duration = time.time() - start_time
                
                logger.error(f"Vector Operation Failed: {operation}", {
                    'duration': f"{duration:.3f}s",
                    'error': str(e),
                    'error_type': type(e).__name__
                })
                
                raise
        
        return wrapper
    return decorator

# Utility functions
def get_logger(name: str) -> logging.Logger:
    """Get a logger with the specified name"""
    return logging.getLogger(name)

def log_exception(logger: logging.Logger, exception: Exception, context: Optional[Dict[str, Any]] = None):
    """Log an exception with context"""
    logger.error(f"Exception occurred: {type(exception).__name__}: {exception}", {
        'exception_type': type(exception).__name__,
        'exception_message': str(exception),
        'context': context or {},
        'traceback': traceback.format_exc()
    })

def log_function_entry(logger: logging.Logger, func_name: str, **kwargs):
    """Log function entry with parameters"""
    logger.debug(f"Entering {func_name}", kwargs)

def log_function_exit(logger: logging.Logger, func_name: str, result=None, **kwargs):
    """Log function exit with result"""
    log_data = {'function': func_name}
    if result is not None:
        log_data['result_type'] = type(result).__name__
    if kwargs:
        log_data.update(kwargs)
    
    logger.debug(f"Exiting {func_name}", log_data)

# Initialize logging on import
def initialize_logging():
    """Initialize logging configuration based on environment"""
    # Get environment variables
    log_level = os.getenv('LOG_LEVEL', 'INFO')
    console_output = os.getenv('LOG_CONSOLE', 'true').lower() == 'true'
    file_output = os.getenv('LOG_FILE', 'false').lower() == 'true'
    structured_output = os.getenv('LOG_STRUCTURED', 'false').lower() == 'true'
    debug_mode = os.getenv('DEBUG', 'false').lower() == 'true'
    environment = os.getenv('ENVIRONMENT', 'development').lower()
    
    # Choose logging configuration based on environment
    if environment == 'production':
        setup_production_logging()
        logger = get_logger(__name__)
        logger.info("Production logging initialized", {
            'environment': environment,
            'log_level': 'INFO',
            'file_logging': True,
            'structured_output': True
        })
    elif debug_mode or log_level == 'DEBUG':
        setup_debug_logging()
        logger = get_logger(__name__)
        logger.info("Debug logging initialized", {
            'environment': environment,
            'log_level': 'DEBUG',
            'file_logging': True,
            'structured_output': False
        })
    else:
        setup_development_logging()
        logger = get_logger(__name__)
        logger.info("Development logging initialized", {
            'environment': environment,
            'log_level': log_level,
            'file_logging': file_output,
            'structured_output': structured_output
        })
    
    # Log system information for debugging
    logger.info("System information", {
        'python_version': sys.version,
        'platform': os.name,
        'environment': environment,
        'debug_mode': debug_mode,
        'active_services_tracking': True
    })

# Auto-initialize when module is imported
initialize_logging()

# Request context management
import contextvars

request_id_var = contextvars.ContextVar('request_id', default=None)
user_id_var = contextvars.ContextVar('user_id', default=None)

def get_request_id() -> Optional[str]:
    """Get current request ID from context"""
    return request_id_var.get()

def set_request_id(request_id: str):
    """Set request ID in context"""
    request_id_var.set(request_id)

def get_user_id() -> Optional[str]:
    """Get current user ID from context"""
    return user_id_var.get()

def set_user_id(user_id: str):
    """Set user ID in context"""
    user_id_var.set(user_id)

class RequestAwareLogger(logging.LoggerAdapter):
    """Logger adapter that automatically adds request context"""
    
    def process(self, msg, kwargs):
        # Add request context to extra if not present
        extra = kwargs.get('extra', {})
        
        if 'request_id' not in extra:
            request_id = get_request_id()
            if request_id:
                extra['request_id'] = request_id
        
        if 'user_id' not in extra:
            user_id = get_user_id()
            if user_id:
                extra['user_id'] = user_id
        
        kwargs['extra'] = extra
        return msg, kwargs

def get_request_aware_logger(name: str) -> RequestAwareLogger:
    """Get a logger that automatically includes request context"""
    logger = logging.getLogger(name)
    return RequestAwareLogger(logger, {})
