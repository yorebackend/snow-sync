#!/usr/bin/env python3
"""
Create Snowflake TASKS for Automated MERGE Operations

This script creates Snowflake TASKS using environment variables from GitLab CI/CD.
It dynamically generates the tasks based on your configured variables.
"""

import os
import sys
import logging
import snowflake.connector
from snowflake.connector import Error as SnowflakeError
import base64
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_snowflake_connection() -> snowflake.connector.SnowflakeConnection:
    """Create Snowflake connection using environment variables"""
    account = os.environ.get('SNOWFLAKE_ACCOUNT')
    user = os.environ.get('SNOWFLAKE_USER')
    role = os.environ.get('SNOWFLAKE_ROLE')
    warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    private_key_b64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
    passphrase = ''
    if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
        passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
    elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
        passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']

    if not all([account, user, role, warehouse, private_key_b64]):
        raise ValueError("Missing required Snowflake environment variables")

    try:
        # Decode PEM from base64
        private_key_pem = base64.b64decode(private_key_b64).decode('utf-8')
        key = load_pem_private_key(
            private_key_pem.encode('utf-8'),
            password=passphrase.encode('utf-8') if passphrase else None
        )
        der_key = key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        private_key_b64_der = base64.b64encode(der_key).decode('utf-8')

        conn = snowflake.connector.connect(
            account=account,
            user=user,
            role=role,
            warehouse=warehouse,
            database=database,
            schema=schema,
            private_key=private_key_b64_der
        )
        logger.info(f"Connected to Snowflake: {account}/{database}/{schema}")
        return conn
    except Exception as e:
        logger.error(f"Failed to connect to Snowflake: {e}")
        raise

def create_asset_merge_task(conn: snowflake.connector.SnowflakeConnection, 
                            warehouse: str, 
                            database: str, 
                            schema: str,
                            schedule: str = "0 2 * * *") -> bool:
    """
    Create Snowflake TASK for asset data MERGE operation
    
    Args:
        conn: Snowflake connection
        warehouse: Warehouse name to use for task execution
        database: Database name
        schema: Schema name
        schedule: CRON schedule (default: daily at 2 AM PST)
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        cursor = conn.cursor()
        
        # Drop existing task if it exists (to allow recreation with new parameters)
        logger.info("Checking for existing TASK_MERGE_TENABLE_ASSET_DATA...")
        try:
            cursor.execute("ALTER TASK TASK_MERGE_TENABLE_ASSET_DATA SUSPEND")
            cursor.execute("DROP TASK IF EXISTS TASK_MERGE_TENABLE_ASSET_DATA")
            logger.info("Dropped existing task")
        except:
            pass  # Task doesn't exist, which is fine
        
        # Create the task
        create_task_sql = f"""
        CREATE TASK TASK_MERGE_TENABLE_ASSET_DATA
          WAREHOUSE = {warehouse}
          SCHEDULE = 'USING CRON {schedule} America/Los_Angeles'
          COMMENT = 'Automated task to merge Tenable asset data from variant table to cleaned table'
        AS
          CALL SP_MERGE_TENABLE_ASSET_DATA('{database}', '{schema}');
        """
        
        logger.info("Creating TASK_MERGE_TENABLE_ASSET_DATA...")
        logger.info(f"Configuration: warehouse={warehouse}, database={database}, schema={schema}, schedule={schedule}")
        cursor.execute(create_task_sql)
        
        logger.info("✓ Successfully created TASK_MERGE_TENABLE_ASSET_DATA")
        cursor.close()
        return True
        
    except SnowflakeError as e:
        logger.error(f"Snowflake error creating asset merge task: {e}")
        return False
    except Exception as e:
        logger.error(f"Error creating asset merge task: {e}")
        return False

def create_vuln_merge_task(conn: snowflake.connector.SnowflakeConnection, 
                           warehouse: str, 
                           database: str, 
                           schema: str,
                           schedule: str = "0 3 * * *") -> bool:
    """
    Create Snowflake TASK for vulnerability data MERGE operation
    
    Args:
        conn: Snowflake connection
        warehouse: Warehouse name to use for task execution
        database: Database name
        schema: Schema name
        schedule: CRON schedule (default: daily at 3 AM PST)
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        cursor = conn.cursor()
        
        # Drop existing task if it exists (to allow recreation with new parameters)
        logger.info("Checking for existing TASK_MERGE_TENABLE_VULN_DATA...")
        try:
            cursor.execute("ALTER TASK TASK_MERGE_TENABLE_VULN_DATA SUSPEND")
            cursor.execute("DROP TASK IF EXISTS TASK_MERGE_TENABLE_VULN_DATA")
            logger.info("Dropped existing task")
        except:
            pass  # Task doesn't exist, which is fine
        
        # Create the task
        create_task_sql = f"""
        CREATE TASK TASK_MERGE_TENABLE_VULN_DATA
          WAREHOUSE = {warehouse}
          SCHEDULE = 'USING CRON {schedule} America/Los_Angeles'
          COMMENT = 'Automated task to merge Tenable vulnerability data using composite key'
        AS
          CALL SP_MERGE_TENABLE_VULN_DATA('{database}', '{schema}');
        """
        
        logger.info("Creating TASK_MERGE_TENABLE_VULN_DATA...")
        logger.info(f"Configuration: warehouse={warehouse}, database={database}, schema={schema}, schedule={schedule}")
        cursor.execute(create_task_sql)
        
        logger.info("✓ Successfully created TASK_MERGE_TENABLE_VULN_DATA")
        cursor.close()
        return True
        
    except SnowflakeError as e:
        logger.error(f"Snowflake error creating vuln merge task: {e}")
        return False
    except Exception as e:
        logger.error(f"Error creating vuln merge task: {e}")
        return False

def enable_task(conn: snowflake.connector.SnowflakeConnection, task_name: str, enable: bool = False) -> bool:
    """
    Enable or suspend a Snowflake TASK
    
    Args:
        conn: Snowflake connection
        task_name: Name of the task
        enable: True to enable (RESUME), False to keep suspended
    
    Returns:
        bool: True if successful
    """
    try:
        cursor = conn.cursor()
        
        if enable:
            logger.info(f"Enabling task: {task_name}...")
            cursor.execute(f"ALTER TASK {task_name} RESUME")
            logger.info(f"✓ Task {task_name} is now ENABLED")
        else:
            logger.info(f"Task {task_name} created in SUSPENDED state (use --enable flag to activate)")
        
        cursor.close()
        return True
        
    except Exception as e:
        logger.error(f"Error managing task {task_name}: {e}")
        return False

def show_task_status(conn: snowflake.connector.SnowflakeConnection):
    """Display status of created tasks"""
    try:
        cursor = conn.cursor()
        
        logger.info("\n" + "="*80)
        logger.info("TASK STATUS")
        logger.info("="*80)
        
        cursor.execute("SHOW TASKS LIKE 'TASK_MERGE_TENABLE_%'")
        tasks = cursor.fetchall()
        
        if tasks:
            for task in tasks:
                # Show tasks returns: created_on, name, id, database_name, schema_name, owner, comment, warehouse, schedule, predecessors, state, definition, condition
                name = task[1]
                state = task[8]
                schedule = task[7]
                warehouse = task[6]
                logger.info(f"\nTask: {name}")
                logger.info(f"  State: {state}")
                logger.info(f"  Schedule: {schedule}")
                logger.info(f"  Warehouse: {warehouse}")
        else:
            logger.info("No tasks found matching 'TASK_MERGE_TENABLE_%'")
        
        logger.info("="*80 + "\n")
        cursor.close()
        
    except Exception as e:
        logger.error(f"Error showing task status: {e}")

def main():
    """Main function to create Snowflake tasks"""
    
    import argparse
    parser = argparse.ArgumentParser(description='Create Snowflake TASKS for automated MERGE operations')
    parser.add_argument('--enable', action='store_true', 
                       help='Enable tasks immediately after creation (default: create in suspended state)')
    parser.add_argument('--asset-schedule', type=str, default='0 2 * * *',
                       help='CRON schedule for asset merge (default: "0 2 * * *" = 2 AM daily)')
    parser.add_argument('--vuln-schedule', type=str, default='0 3 * * *',
                       help='CRON schedule for vuln merge (default: "0 3 * * *" = 3 AM daily)')
    parser.add_argument('--skip-asset', action='store_true', 
                       help='Skip creating asset merge task')
    parser.add_argument('--skip-vuln', action='store_true', 
                       help='Skip creating vulnerability merge task')
    
    args = parser.parse_args()
    
    try:
        # Get configuration from environment variables
        warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')
        
        if not warehouse:
            logger.error("SNOWFLAKE_WAREHOUSE environment variable is required")
            sys.exit(1)
        
        logger.info("="*80)
        logger.info("SNOWFLAKE TASK CREATION")
        logger.info("="*80)
        logger.info(f"Warehouse: {warehouse}")
        logger.info(f"Database: {database}")
        logger.info(f"Schema: {schema}")
        logger.info(f"Asset Schedule: {args.asset_schedule}")
        logger.info(f"Vuln Schedule: {args.vuln_schedule}")
        logger.info(f"Enable after creation: {args.enable}")
        logger.info("="*80 + "\n")
        
        # Connect to Snowflake
        conn = get_snowflake_connection()
        
        success_count = 0
        total_tasks = 0
        
        # Create asset merge task
        if not args.skip_asset:
            total_tasks += 1
            if create_asset_merge_task(conn, warehouse, database, schema, args.asset_schedule):
                success_count += 1
                if args.enable:
                    enable_task(conn, 'TASK_MERGE_TENABLE_ASSET_DATA', enable=True)
                else:
                    enable_task(conn, 'TASK_MERGE_TENABLE_ASSET_DATA', enable=False)
        
        # Create vuln merge task
        if not args.skip_vuln:
            total_tasks += 1
            if create_vuln_merge_task(conn, warehouse, database, schema, args.vuln_schedule):
                success_count += 1
                if args.enable:
                    enable_task(conn, 'TASK_MERGE_TENABLE_VULN_DATA', enable=True)
                else:
                    enable_task(conn, 'TASK_MERGE_TENABLE_VULN_DATA', enable=False)
        
        # Show status
        show_task_status(conn)
        
        # Close connection
        conn.close()
        
        # Summary
        logger.info(f"\n{'='*80}")
        logger.info(f"SUMMARY: Created {success_count}/{total_tasks} tasks successfully")
        if not args.enable and success_count > 0:
            logger.info("\nTo enable the tasks, run:")
            if not args.skip_asset:
                logger.info("  ALTER TASK TASK_MERGE_TENABLE_ASSET_DATA RESUME;")
            if not args.skip_vuln:
                logger.info("  ALTER TASK TASK_MERGE_TENABLE_VULN_DATA RESUME;")
        logger.info(f"{'='*80}\n")
        
        if success_count == total_tasks:
            logger.info("✓ All tasks created successfully!")
            sys.exit(0)
        else:
            logger.error("✗ Some tasks failed to create")
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Failed to create tasks: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

