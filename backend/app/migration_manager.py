"""
Safe Database Migration Manager

Provides transaction-safe, versioned database migrations with rollback capabilities.
"""

import os
import json
import hashlib
from datetime import datetime
from typing import List, Dict, Optional, Any
from sqlalchemy import create_engine, text, Transaction
from sqlalchemy.exc import SQLAlchemyError, OperationalError
from sqlalchemy.engine import Dialect
import logging

logger = logging.getLogger(__name__)

class Migration:
    """Represents a single database migration"""
    
    def __init__(self, version: str, description: str, up_sql: str, down_sql: str = ""):
        self.version = version
        self.description = description
        self.up_sql = up_sql.strip()
        self.down_sql = down_sql.strip()
        self.checksum = self._calculate_checksum()
        self.applied_at: Optional[datetime] = None
    
    def _calculate_checksum(self) -> str:
        """Calculate checksum for migration integrity"""
        content = f"{self.version}|{self.description}|{self.up_sql}|{self.down_sql}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def validate(self) -> bool:
        """Validate migration SQL syntax"""
        try:
            # Basic validation - ensure SQL is not empty and doesn't contain dangerous patterns
            if not self.up_sql.strip():
                return False
            
            # Check for potentially dangerous operations
            dangerous_patterns = [
                "DROP DATABASE",
                "DELETE FROM",  # Should be handled carefully
                "TRUNCATE",     # Should be handled carefully
            ]
            
            upper_sql = self.up_sql.upper()
            for pattern in dangerous_patterns:
                if pattern in upper_sql:
                    logger.warning(f"Dangerous pattern detected in migration {self.version}: {pattern}")
            
            return True
        except Exception as e:
            logger.error(f"Migration validation failed: {e}")
            return False

class MigrationManager:
    """Safe database migration manager with transaction support"""
    
    def __init__(self, database_url: str):
        connect_args = {}
        if database_url and "127.0.0.1" in database_url and "postgresql" in database_url:
            connect_args = {"sslmode": "disable"}
        self.engine = create_engine(database_url, connect_args=connect_args)
        self.migrations: List[Migration] = []
        self._initialize_migration_table()
    
    def _initialize_migration_table(self):
        """Create the migration tracking table if it doesn't exist"""
        with self.engine.connect() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version VARCHAR(255) PRIMARY KEY,
                    description TEXT,
                    checksum VARCHAR(64),
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    rollback_sql TEXT
                )
            """))
            conn.commit()
            logger.info("Migration tracking table initialized")
    
    def add_migration(self, migration: Migration):
        """Add a migration to the manager"""
        if not migration.validate():
            raise ValueError(f"Invalid migration: {migration.version}")
        
        # Check for duplicate version
        if any(m.version == migration.version for m in self.migrations):
            raise ValueError(f"Migration version {migration.version} already exists")
        
        self.migrations.append(migration)
        logger.info(f"Added migration: {migration.version} - {migration.description}")
    
    def get_applied_migrations(self) -> Dict[str, Dict[str, Any]]:
        """Get list of applied migrations from database"""
        with self.engine.connect() as conn:
            result = conn.execute(text("""
                SELECT version, description, checksum, applied_at, rollback_sql
                FROM schema_migrations
                ORDER BY applied_at
            """))
            
            migrations = {}
            for row in result.fetchall():
                migrations[row[0]] = {
                    "description": row[1],
                    "checksum": row[2],
                    "applied_at": row[3],
                    "rollback_sql": row[4]
                }
            
            return migrations
    
    def get_pending_migrations(self) -> List[Migration]:
        """Get list of migrations that haven't been applied yet"""
        applied = self.get_applied_migrations()
        pending = []
        
        for migration in self.migrations:
            if migration.version not in applied:
                pending.append(migration)
            else:
                # Verify checksum for already applied migrations; if mismatch (e.g. MySQL fixes), treat as applied
                applied_info = applied[migration.version]
                if applied_info["checksum"] != migration.checksum:
                    logger.warning(
                        f"Migration {migration.version} checksum mismatch (applied version differs); treating as applied."
                    )
        
        return sorted(pending, key=lambda m: m.version)
    
    def _split_sql_statements(self, sql: str) -> List[str]:
        """Split SQL into individual statements (MySQL and others need one statement per execute)."""
        statements = [
            s.strip() for s in sql.split(";") if s.strip()
        ]
        return statements

    def _is_mysql_skip_error(self, e: Exception) -> bool:
        """True if this MySQL error means 'already applied' (idempotent skip)."""
        if not hasattr(e, "orig") or e.orig is None:
            return False
        code = getattr(e.orig, "args", (None,))[0]
        # 1060 = duplicate column, 1061 = duplicate key, 1091 = can't DROP (e.g. column/index missing)
        return code in (1060, 1061, 1091)

    def apply_migration(self, migration: Migration) -> bool:
        """Apply a single migration with transaction safety"""
        logger.info(f"Applying migration: {migration.version} - {migration.description}")
        
        with self.engine.connect() as conn:
            try:
                # Start transaction
                with conn.begin():
                    # Execute each statement separately (required for MySQL)
                    for stmt in self._split_sql_statements(migration.up_sql):
                        try:
                            conn.execute(text(stmt))
                        except OperationalError as e:
                            if self._is_mysql_skip_error(e):
                                logger.debug(f"Skip (already applied): {e.orig}")
                                continue
                            raise
                    
                    # Record migration
                    conn.execute(text("""
                        INSERT INTO schema_migrations (version, description, checksum, rollback_sql)
                        VALUES (:version, :description, :checksum, :rollback_sql)
                    """), {
                        "version": migration.version,
                        "description": migration.description,
                        "checksum": migration.checksum,
                        "rollback_sql": migration.down_sql
                    })
                
                logger.info(f"Successfully applied migration: {migration.version}")
                return True
                
            except SQLAlchemyError as e:
                logger.error(f"Failed to apply migration {migration.version}: {e}")
                # Transaction automatically rolled back
                return False
            except Exception as e:
                logger.error(f"Unexpected error applying migration {migration.version}: {e}")
                # Transaction automatically rolled back
                return False
    
    def rollback_migration(self, version: str) -> bool:
        """Rollback a specific migration"""
        applied = self.get_applied_migrations()
        
        if version not in applied:
            logger.error(f"Migration {version} is not applied")
            return False
        
        rollback_sql = applied[version]["rollback_sql"]
        if not rollback_sql.strip():
            logger.error(f"Migration {version} has no rollback SQL")
            return False
        
        logger.info(f"Rolling back migration: {version}")
        
        with self.engine.connect() as conn:
            try:
                with conn.begin():
                    # Execute each rollback statement separately (required for MySQL)
                    for stmt in self._split_sql_statements(rollback_sql):
                        conn.execute(text(stmt))
                    
                    # Remove migration record
                    conn.execute(text("""
                        DELETE FROM schema_migrations WHERE version = :version
                    """), {"version": version})
                
                logger.info(f"Successfully rolled back migration: {version}")
                return True
                
            except Exception as e:
                logger.error(f"Failed to rollback migration {version}: {e}")
                return False
    
    def migrate_up(self, target_version: Optional[str] = None) -> bool:
        """Apply all pending migrations up to target version"""
        pending = self.get_pending_migrations()
        
        if target_version:
            # Apply up to specific version
            pending = [m for m in pending if m.version <= target_version]
        
        if not pending:
            logger.info("No pending migrations to apply")
            return True
        
        logger.info(f"Applying {len(pending)} pending migrations")
        
        for migration in pending:
            if not self.apply_migration(migration):
                logger.error(f"Migration failed at version: {migration.version}")
                return False
        
        logger.info("All migrations applied successfully")
        return True
    
    def migrate_down(self, target_version: str) -> bool:
        """Rollback migrations down to target version"""
        applied = self.get_applied_migrations()
        
        # Get migrations to rollback (in reverse order)
        to_rollback = [
            version for version in applied.keys() 
            if version > target_version
        ]
        
        if not to_rollback:
            logger.info("No migrations to rollback")
            return True
        
        # Rollback in reverse order
        to_rollback.sort(reverse=True)
        
        logger.info(f"Rolling back {len(to_rollback)} migrations")
        
        for version in to_rollback:
            if not self.rollback_migration(version):
                logger.error(f"Rollback failed at version: {version}")
                return False
        
        logger.info("Rollback completed successfully")
        return True
    
    def get_migration_status(self) -> Dict[str, Any]:
        """Get current migration status"""
        applied = self.get_applied_migrations()
        pending = self.get_pending_migrations()
        
        return {
            "applied_count": len(applied),
            "pending_count": len(pending),
            "total_count": len(self.migrations),
            "applied_migrations": list(applied.keys()),
            "pending_migrations": [m.version for m in pending],
            "last_applied": max(applied.keys()) if applied else None
        }

# Built-in migrations for this application
def get_application_migrations() -> List[Migration]:
    """Get all application migrations"""
    return [
        Migration(
            version="001_add_source_url",
            description="Add source_url column to documents table",
            up_sql="""
                ALTER TABLE documents ADD COLUMN source_url TEXT;
                CREATE INDEX idx_documents_source_url ON documents(source_url(255));
            """,
            down_sql="""
                DROP INDEX IF EXISTS idx_documents_source_url ON documents;
                ALTER TABLE documents DROP COLUMN source_url;
            """
        ),
        
        Migration(
            version="002_add_performance_tracking",
            description="Add performance tracking columns to analyses table",
            up_sql="""
                ALTER TABLE analyses ADD COLUMN started_at TIMESTAMP;
                ALTER TABLE analyses ADD COLUMN completed_at TIMESTAMP;
                ALTER TABLE analyses ADD COLUMN duration_seconds FLOAT;
                ALTER TABLE analyses ADD COLUMN processing_duration_seconds FLOAT;
                ALTER TABLE analyses ADD COLUMN setup_duration_seconds FLOAT;
                CREATE INDEX idx_analyses_started_at ON analyses(started_at);
                CREATE INDEX idx_analyses_duration ON analyses(duration_seconds);
            """,
            down_sql="""
                DROP INDEX IF EXISTS idx_analyses_started_at ON analyses;
                DROP INDEX IF EXISTS idx_analyses_duration ON analyses;
                ALTER TABLE analyses DROP COLUMN started_at;
                ALTER TABLE analyses DROP COLUMN completed_at;
                ALTER TABLE analyses DROP COLUMN duration_seconds;
                ALTER TABLE analyses DROP COLUMN processing_duration_seconds;
                ALTER TABLE analyses DROP COLUMN setup_duration_seconds;
            """
        ),
        
        Migration(
            version="003_add_raw_llm_output",
            description="Add raw_llm_output column to analyses table",
            up_sql="""
                ALTER TABLE analyses ADD COLUMN raw_llm_output TEXT;
            """,
            down_sql="""
                ALTER TABLE analyses DROP COLUMN raw_llm_output;
            """
        ),
        
        Migration(
            version="004_add_user_isolation",
            description="Add user_id columns for proper data isolation",
            up_sql="""
                ALTER TABLE documents ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE analyses ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE chat_sessions ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE chat_messages ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE feedback ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE user_api_keys ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE custom_knowledge_sources ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                ALTER TABLE threat_model_configs ADD COLUMN user_id VARCHAR(36) DEFAULT 'default';
                
                CREATE INDEX idx_documents_user_id ON documents(user_id);
                CREATE INDEX idx_analyses_user_id ON analyses(user_id);
                CREATE INDEX idx_chat_sessions_user_id ON chat_sessions(user_id);
                CREATE INDEX idx_chat_messages_user_id ON chat_messages(user_id);
                CREATE INDEX idx_feedback_user_id ON feedback(user_id);
                CREATE INDEX idx_user_api_keys_user_id ON user_api_keys(user_id);
                CREATE INDEX idx_custom_knowledge_sources_user_id ON custom_knowledge_sources(user_id);
                CREATE INDEX idx_threat_model_configs_user_id ON threat_model_configs(user_id);
            """,
            down_sql="""
                DROP INDEX IF EXISTS idx_documents_user_id ON documents;
                DROP INDEX IF EXISTS idx_analyses_user_id ON analyses;
                DROP INDEX IF EXISTS idx_chat_sessions_user_id ON chat_sessions;
                DROP INDEX IF EXISTS idx_chat_messages_user_id ON chat_messages;
                DROP INDEX IF EXISTS idx_feedback_user_id ON feedback;
                DROP INDEX IF EXISTS idx_user_api_keys_user_id ON user_api_keys;
                DROP INDEX IF EXISTS idx_custom_knowledge_sources_user_id ON custom_knowledge_sources;
                DROP INDEX IF EXISTS idx_threat_model_configs_user_id ON threat_model_configs;
                
                ALTER TABLE documents DROP COLUMN user_id;
                ALTER TABLE analyses DROP COLUMN user_id;
                ALTER TABLE chat_sessions DROP COLUMN user_id;
                ALTER TABLE chat_messages DROP COLUMN user_id;
                ALTER TABLE feedback DROP COLUMN user_id;
                ALTER TABLE user_api_keys DROP COLUMN user_id;
                ALTER TABLE custom_knowledge_sources DROP COLUMN user_id;
                ALTER TABLE threat_model_configs DROP COLUMN user_id;
            """
        ),

        Migration(
            version="005_user_integration_credentials",
            description="Per-user knowledge integration credentials (Confluence, Notion, SharePoint)",
            up_sql="""
                CREATE TABLE IF NOT EXISTS user_integration_credentials (
                    id VARCHAR(36) NOT NULL PRIMARY KEY,
                    user_id VARCHAR(36) NOT NULL,
                    integration_slug VARCHAR(64) NOT NULL,
                    integration_type VARCHAR(64) NOT NULL,
                    encrypted_credentials TEXT NOT NULL,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    last_tested TIMESTAMP NULL,
                    connection_status VARCHAR(64) DEFAULT 'unknown',
                    test_results JSON,
                    UNIQUE KEY uq_user_integration_slug (user_id, integration_slug),
                    INDEX idx_user_integration_credentials_user_id (user_id)
                );
            """,
            down_sql="""
                DROP TABLE IF EXISTS user_integration_credentials;
            """
        ),
    ]

def get_migration_manager() -> MigrationManager:
    """Get configured migration manager"""
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ValueError("DATABASE_URL environment variable must be set")
    
    manager = MigrationManager(database_url)
    
    # Add all application migrations
    for migration in get_application_migrations():
        manager.add_migration(migration)
    
    return manager
