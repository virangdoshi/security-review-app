#!/usr/bin/env python3
"""
Safe Database Migration Script

Replaces unsafe migration scripts with a transaction-safe, versioned system.
"""

import sys
import argparse
import os
from typing import Optional

# Add the parent directory to the path so we can import from app
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.migration_manager import get_migration_manager
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def migrate_up(target_version: Optional[str] = None) -> bool:
    """Apply pending migrations up to target version"""
    try:
        manager = get_migration_manager()
        
        # Show current status
        status = manager.get_migration_status()
        logger.info(f"Current migration status:")
        logger.info(f"  Applied: {status['applied_count']}")
        logger.info(f"  Pending: {status['pending_count']}")
        logger.info(f"  Total: {status['total_count']}")
        
        if status['pending_count'] == 0:
            logger.info("✅ No pending migrations to apply")
            return True
        
        if target_version:
            logger.info(f"Applying migrations up to version: {target_version}")
        else:
            logger.info("Applying all pending migrations")
        
        # Apply migrations
        success = manager.migrate_up(target_version)
        
        if success:
            logger.info("🎉 Migration completed successfully!")
            
            # Show final status
            final_status = manager.get_migration_status()
            logger.info(f"Final status: {final_status['applied_count']}/{final_status['total_count']} migrations applied")
        else:
            logger.error("❌ Migration failed!")
        
        return success
        
    except Exception as e:
        logger.error(f"Migration failed with error: {e}")
        return False

def migrate_down(target_version: str) -> bool:
    """Rollback migrations down to target version"""
    try:
        manager = get_migration_manager()
        
        # Show current status
        status = manager.get_migration_status()
        logger.info(f"Current migration status:")
        logger.info(f"  Applied: {status['applied_count']}")
        logger.info(f"  Last applied: {status['last_applied']}")
        
        logger.info(f"Rolling back to version: {target_version}")
        
        # Rollback migrations
        success = manager.migrate_down(target_version)
        
        if success:
            logger.info("🎉 Rollback completed successfully!")
            
            # Show final status
            final_status = manager.get_migration_status()
            logger.info(f"Final status: {final_status['applied_count']}/{final_status['total_count']} migrations applied")
        else:
            logger.error("❌ Rollback failed!")
        
        return success
        
    except Exception as e:
        logger.error(f"Rollback failed with error: {e}")
        return False

def show_status() -> bool:
    """Show current migration status"""
    try:
        manager = get_migration_manager()
        status = manager.get_migration_status()
        
        print("\n" + "="*50)
        print("DATABASE MIGRATION STATUS")
        print("="*50)
        
        print(f"Total migrations: {status['total_count']}")
        print(f"Applied migrations: {status['applied_count']}")
        print(f"Pending migrations: {status['pending_count']}")
        
        if status['applied_migrations']:
            print(f"\n✅ Applied migrations:")
            for version in status['applied_migrations']:
                print(f"  • {version}")
        
        if status['pending_migrations']:
            print(f"\n⏳ Pending migrations:")
            for version in status['pending_migrations']:
                print(f"  • {version}")
        
        if status['last_applied']:
            print(f"\n📅 Last applied: {status['last_applied']}")
        
        print("="*50)
        return True
        
    except Exception as e:
        logger.error(f"Failed to get migration status: {e}")
        return False

def validate_migrations() -> bool:
    """Validate all migrations"""
    try:
        manager = get_migration_manager()
        
        print("Validating migrations...")
        
        for migration in manager.migrations:
            if migration.validate():
                print(f"✅ {migration.version}: {migration.description}")
            else:
                print(f"❌ {migration.version}: Invalid migration")
                return False
        
        print("All migrations are valid!")
        return True
        
    except Exception as e:
        logger.error(f"Migration validation failed: {e}")
        return False

def main():
    """Main migration CLI"""
    parser = argparse.ArgumentParser(description="Safe Database Migration Tool")
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Up command
    up_parser = subparsers.add_parser('up', help='Apply pending migrations')
    up_parser.add_argument('--to', help='Target version to migrate to')
    
    # Down command
    down_parser = subparsers.add_parser('down', help='Rollback migrations')
    down_parser.add_argument('version', help='Target version to rollback to')
    
    # Status command
    subparsers.add_parser('status', help='Show migration status')
    
    # Validate command
    subparsers.add_parser('validate', help='Validate migrations')
    
    # Parse arguments
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Execute command
    success = False
    
    if args.command == 'up':
        success = migrate_up(args.to)
    elif args.command == 'down':
        success = migrate_down(args.version)
    elif args.command == 'status':
        success = show_status()
    elif args.command == 'validate':
        success = validate_migrations()
    else:
        logger.error(f"Unknown command: {args.command}")
        return 1
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
