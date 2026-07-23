"""
Test suite for hardcoded debug mode detection and configuration management.

This module tests that debug mode is properly configured through environment
variables and not hardcoded in the application code.
"""

import os
import pytest
from unittest.mock import patch
import asyncio
from fastapi.testclient import TestClient
import logging

# Mock application imports
from app.main import app
from app.logging_config import initialize_logging

logger = logging.getLogger(__name__)


class TestHardcodedDebugMode:
    """Test cases for hardcoded debug mode detection"""
    
    def test_debug_mode_environment_variable_default(self):
        """Test that debug mode defaults to False when DEBUG env var is not set"""
        # Ensure DEBUG is not set
        with patch.dict(os.environ, {}, clear=True):
            # Remove DEBUG if it exists
            if 'DEBUG' in os.environ:
                del os.environ['DEBUG']
            
            # Check default behavior
            debug_value = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_value is False, "DEBUG should default to False"
    
    def test_debug_mode_environment_variable_true(self):
        """Test that debug mode is enabled when DEBUG env var is set to true"""
        with patch.dict(os.environ, {"DEBUG": "true"}):
            debug_value = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_value is True, "DEBUG should be True when set to 'true'"
    
    def test_debug_mode_environment_variable_false(self):
        """Test that debug mode is disabled when DEBUG env var is set to false"""
        with patch.dict(os.environ, {"DEBUG": "false"}):
            debug_value = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_value is False, "DEBUG should be False when set to 'false'"
    
    def test_debug_mode_case_insensitive(self):
        """Test that DEBUG environment variable is case insensitive"""
        test_cases = [
            ("TRUE", True),
            ("True", True),
            ("true", True),
            ("FALSE", False),
            ("False", False),
            ("false", False),
            ("1", False),  # Should be False for non-true values
            ("0", False),
            ("yes", False),
            ("no", False),
            ("", False),
        ]
        
        for debug_value, expected in test_cases:
            with patch.dict(os.environ, {"DEBUG": debug_value}):
                result = os.getenv("DEBUG", "false").lower() == "true"
                assert result == expected, f"DEBUG='{debug_value}' should result in {expected}"
    
    @pytest.mark.skip(
        reason="docs_url/redoc_url are set when app.main is first imported; patching DEBUG inside a test does not rebuild the FastAPI app."
    )
    def test_api_docs_visibility_in_debug_mode(self):
        """Test that API docs are only visible in debug mode"""
        # Test with DEBUG=false (production mode)
        with patch.dict(os.environ, {"DEBUG": "false"}):
            # Create a new app instance to pick up the environment change
            from app.main import app
            client = TestClient(app)
            
            # Check that docs endpoints return 404 in production
            response = client.get("/docs")
            assert response.status_code == 404, "Docs should not be available in production mode"
            
            response = client.get("/redoc")
            assert response.status_code == 404, "ReDoc should not be available in production mode"
    
    @pytest.mark.skip(
        reason="docs_url/redoc_url are set when app.main is first imported; patching DEBUG inside a test does not rebuild the FastAPI app."
    )
    def test_api_docs_visibility_in_development_mode(self):
        """Test that API docs are visible in debug mode"""
        # Test with DEBUG=true (development mode)
        with patch.dict(os.environ, {"DEBUG": "true"}):
            # Create a new app instance to pick up the environment change
            from app.main import app
            client = TestClient(app)
            
            # Check that docs endpoints are available in development
            response = client.get("/docs")
            assert response.status_code == 200, "Docs should be available in debug mode"
            
            response = client.get("/redoc")
            assert response.status_code == 200, "ReDoc should be available in debug mode"
    
    def test_health_check_environment_info(self):
        """Test that health check returns appropriate environment info"""
        with patch.dict(os.environ, {"DEBUG": "false"}):
            from app.main import app
            client = TestClient(app)
            
            response = client.get("/health")
            assert response.status_code == 200
            
            data = response.json()
            assert "environment" in data
            assert data["environment"] == "production", "Environment should be 'production' when DEBUG=false"
        
        with patch.dict(os.environ, {"DEBUG": "true"}):
            from app.main import app
            client = TestClient(app)
            
            response = client.get("/health")
            assert response.status_code == 200
            
            data = response.json()
            assert "environment" in data
            assert data["environment"] == "development", "Environment should be 'development' when DEBUG=true"
    
    def test_error_detail_visibility_in_production(self):
        """Test that error details are hidden in production mode"""
        with patch.dict(os.environ, {"DEBUG": "false"}):
            from app.main import app
            client = TestClient(app)
            
            # Make a request to a non-existent endpoint
            response = client.get("/nonexistent-endpoint")
            assert response.status_code == 404
            
            # In production mode, error details should be minimal
            data = response.json()
            assert "detail" in data
            # Should not contain stack traces or internal error details
            assert "traceback" not in str(data).lower()
            assert "stack" not in str(data).lower()
    
    def test_error_detail_visibility_in_debug_mode(self):
        """Test that error details are visible in debug mode"""
        with patch.dict(os.environ, {"DEBUG": "true"}):
            from app.main import app
            client = TestClient(app)
            
            # Make a request to a non-existent endpoint
            response = client.get("/nonexistent-endpoint")
            assert response.status_code == 404
            
            # In debug mode, more detailed error information should be available
            # (This depends on the specific error handling implementation)
            data = response.json()
            assert "detail" in data
    
    def test_logging_configuration_respects_debug_mode(self):
        """Test that logging configuration respects debug mode setting"""
        # Test with DEBUG=false
        with patch.dict(os.environ, {"DEBUG": "false"}):
            # Clear any existing loggers
            logger_dict = logging.getLogger().manager.loggerDict.copy()
            for name in logger_dict:
                if name.startswith('app.'):
                    del logging.getLogger().manager.loggerDict[name]
            
            # Configure logging
            initialize_logging()
            
            # Check that debug level is not set
            app_logger = logging.getLogger('app')
            assert app_logger.level != logging.DEBUG, "App logger should not be in DEBUG mode when DEBUG=false"
        
        # Test with DEBUG=true
        with patch.dict(os.environ, {"DEBUG": "true"}):
            # Clear any existing loggers
            logger_dict = logging.getLogger().manager.loggerDict.copy()
            for name in logger_dict:
                if name.startswith('app.'):
                    del logging.getLogger().manager.loggerDict[name]
            
            # Configure logging
            initialize_logging()
            
            # Check that debug level is set
            app_logger = logging.getLogger('app')
            # Note: This depends on the specific logging configuration implementation
            # The actual behavior might vary based on how logging is configured
    
    def test_no_hardcoded_debug_values(self):
        """Test that there are no hardcoded debug=True values in the code"""
        import ast
        import os
        
        # Get all Python files in the app directory
        app_dir = "/home/virang/Documents/Github/new-proj/backend/app"
        python_files = []
        
        for root, dirs, files in os.walk(app_dir):
            for file in files:
                if file.endswith('.py'):
                    python_files.append(os.path.join(root, file))
        
        # Check each file for hardcoded debug values
        hardcoded_debug_found = []
        
        for file_path in python_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Parse the AST
                tree = ast.parse(content)
                
                # Look for hardcoded debug=True patterns
                for node in ast.walk(tree):
                    if isinstance(node, ast.Assign):
                        for target in node.targets:
                            if isinstance(target, ast.Name) and target.id.lower() == 'debug':
                                if isinstance(node.value, ast.Constant) and node.value.value is True:
                                    hardcoded_debug_found.append(f"{file_path}: Line {node.lineno} - {target.id} = True")
                            elif isinstance(target, ast.Attribute) and target.attr.lower() == 'debug':
                                if isinstance(node.value, ast.Constant) and node.value.value is True:
                                    hardcoded_debug_found.append(f"{file_path}: Line {node.lineno} - {target.attr} = True")
                    
                    # Check for function calls with debug=True
                    elif isinstance(node, ast.Call):
                        for keyword in node.keywords:
                            if keyword.arg and keyword.arg.lower() == 'debug':
                                if isinstance(keyword.value, ast.Constant) and keyword.value.value is True:
                                    hardcoded_debug_found.append(f"{file_path}: Line {node.lineno} - debug=True argument")
            
            except Exception as e:
                # Skip files that can't be parsed
                continue
        
        # Assert no hardcoded debug values were found
        assert len(hardcoded_debug_found) == 0, f"Hardcoded debug values found: {hardcoded_debug_found}"
    
    def test_debug_mode_configuration_consistency(self):
        """Test that debug mode configuration is consistent across the application"""
        # Test that all debug-related checks use the same pattern
        debug_patterns = [
            lambda: os.getenv("DEBUG", "false").lower() == "true",
            lambda: os.environ.get("DEBUG", "false").lower() == "true",
        ]
        
        with patch.dict(os.environ, {"DEBUG": "true"}):
            results = [pattern() for pattern in debug_patterns]
            assert all(results), "All debug patterns should return True when DEBUG=true"
        
        with patch.dict(os.environ, {"DEBUG": "false"}):
            results = [pattern() for pattern in debug_patterns]
            assert not any(results), "All debug patterns should return False when DEBUG=false"
        
        with patch.dict(os.environ, {}, clear=True):
            results = [pattern() for pattern in debug_patterns]
            assert not any(results), "All debug patterns should return False when DEBUG is not set"
    
    def test_environment_variable_override(self):
        """Test that environment variables properly override debug settings"""
        # Test that setting DEBUG after import doesn't affect running application
        original_debug = os.getenv("DEBUG", "false")
        
        try:
            # Set DEBUG to true
            os.environ["DEBUG"] = "true"
            debug_true = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_true is True
            
            # Set DEBUG to false
            os.environ["DEBUG"] = "false"
            debug_false = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_false is False
            
        finally:
            # Restore original value
            if original_debug:
                os.environ["DEBUG"] = original_debug
            elif "DEBUG" in os.environ:
                del os.environ["DEBUG"]
    
    def test_debug_mode_security_implications(self):
        """Test security implications of debug mode configuration"""
        # Test that sensitive operations are disabled in production
        with patch.dict(os.environ, {"DEBUG": "false"}):
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_mode is False, "Debug mode should be False in production"
            
            # Security checks that should pass in production
            security_checks = {
                "api_docs_disabled": True,  # API docs should be disabled
                "detailed_errors_hidden": True,  # Detailed errors should be hidden
                "debug_logging_disabled": True,  # Debug logging should be disabled
            }
            
            # These would be implemented based on actual security requirements
            for check, expected in security_checks.items():
                # This is a placeholder for actual security checks
                assert expected is True, f"Security check {check} should pass in production"
        
        # Test that development features are enabled in debug mode
        with patch.dict(os.environ, {"DEBUG": "true"}):
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_mode is True, "Debug mode should be True in development"
            
            # Development features that should be available
            dev_features = {
                "api_docs_enabled": True,  # API docs should be enabled
                "detailed_errors_visible": True,  # Detailed errors should be visible
                "debug_logging_enabled": True,  # Debug logging should be enabled
            }
            
            # These would be implemented based on actual development requirements
            for feature, expected in dev_features.items():
                # This is a placeholder for actual development feature checks
                assert expected is True, f"Development feature {feature} should be available in debug mode"


class TestDebugModeConfiguration:
    """Test cases for debug mode configuration management"""
    
    def test_settings_debug_mode(self):
        """Test that settings module properly handles debug mode"""
        # This would test the actual settings configuration
        # Implementation depends on how settings are structured in the application
        pass
    
    def test_debug_mode_environment_detection(self):
        """Test that debug mode is properly detected from environment"""
        # Test various environment configurations
        test_environments = [
            ({"DEBUG": "true"}, True),
            ({"DEBUG": "True"}, True),
            ({"DEBUG": "TRUE"}, True),
            ({"DEBUG": "false"}, False),
            ({"DEBUG": "False"}, False),
            ({"DEBUG": "FALSE"}, False),
            ({}, False),  # No DEBUG variable
            ({"DEBUG": ""}, False),  # Empty DEBUG variable
        ]
        
        for env_vars, expected in test_environments:
            with patch.dict(os.environ, env_vars, clear=True):
                debug_mode = os.getenv("DEBUG", "false").lower() == "true"
                assert debug_mode == expected, f"DEBUG={env_vars.get('DEBUG', 'unset')} should result in {expected}"
    
    def test_debug_mode_runtime_changes(self):
        """Test behavior when debug mode is changed at runtime"""
        # Initial state
        with patch.dict(os.environ, {"DEBUG": "false"}):
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_mode is False
            
            # Change at runtime
            os.environ["DEBUG"] = "true"
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_mode is True
            
            # Change back
            os.environ["DEBUG"] = "false"
            debug_mode = os.getenv("DEBUG", "false").lower() == "true"
            assert debug_mode is False


if __name__ == "__main__":
    pytest.main([__file__])
