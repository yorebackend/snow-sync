#!/usr/bin/env python3
"""
Snowflake MERGE Execution Script

This script executes the MERGE operation to load data from the variant table
(TENABLE_ASSET_DATA) to the structured table (TENABLE_ASSET_DATA_CLEANED).
"""

import os
import sys
import logging
import snowflake.connector
from snowflake.connector import Error as SnowflakeError
from typing import Dict, Any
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
    """Create Snowflake connection using environment variables (DER base64 key)"""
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

def execute_merge_operation(conn: snowflake.connector.SnowflakeConnection) -> Dict[str, Any]:
    """Execute the MERGE operation from variant table to structured table using stored procedure"""
    
    # Get database and schema from environment
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    try:
        cursor = conn.cursor()
        
        # Execute the stored procedure
        logger.info("Starting MERGE operation from variant table to structured table using stored procedure...")
        logger.info(f"Calling SP_MERGE_TENABLE_ASSET_DATA with database={database}, schema={schema}")
        
        # Call the stored procedure
        cursor.execute("CALL SP_MERGE_TENABLE_ASSET_DATA(?, ?)", (database, schema))
        
        # Get the result from stored procedure
        result = cursor.fetchone()
        if result:
            result_message = result[0]
            logger.info(f"Stored procedure returned: {result_message}")
        
        # Get the number of rows affected (Note: stored procedures don't return rowcount directly)
        # We'll use a separate query to get approximate count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED")
        total_rows = cursor.fetchone()[0]
        
        logger.info(f"MERGE operation completed successfully. Total rows in cleaned table: {total_rows}")
        
        cursor.close()
        
        return {
            'status': 'success',
            'message': 'MERGE operation completed successfully',
            'result_message': result_message if result else 'No return value',
            'total_rows_in_cleaned_table': total_rows
        }
        
    except SnowflakeError as e:
        logger.error(f"Snowflake error during MERGE operation: {e}")
        raise
    except Exception as e:
        logger.error(f"Error during MERGE operation: {e}")
        raise

def check_data_counts(conn: snowflake.connector.SnowflakeConnection) -> Dict[str, int]:
    """Check record counts in both tables"""
    
    try:
        cursor = conn.cursor()
        
        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        # Check variant table count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA")
        variant_count = cursor.fetchone()[0]
        
        # Check structured table count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED")
        structured_count = cursor.fetchone()[0]
        
        cursor.close()
        
        return {
            'variant_table_count': variant_count,
            'structured_table_count': structured_count
        }
        
    except Exception as e:
        logger.error(f"Error checking data counts: {e}")
        raise

def main():
    """Main function to execute the MERGE operation"""
    
    try:
        # Connect to Snowflake
        conn = get_snowflake_connection()
        
        # Check initial counts
        initial_counts = check_data_counts(conn)
        logger.info(f"Initial counts - Variant: {initial_counts['variant_table_count']}, Structured: {initial_counts['structured_table_count']}")
        
        # Execute MERGE operation
        result = execute_merge_operation(conn)
        
        # Check final counts
        final_counts = check_data_counts(conn)
        logger.info(f"Final counts - Variant: {final_counts['variant_table_count']}, Structured: {final_counts['structured_table_count']}")
        
        # Calculate changes
        structured_change = final_counts['structured_table_count'] - initial_counts['structured_table_count']
        logger.info(f"Records added/updated in structured table: {structured_change}")
        
        # Log results
        logger.info(f"MERGE operation result: {result}")
        
        # Close connection
        conn.close()
        
        return {
            **result,
            'initial_counts': initial_counts,
            'final_counts': final_counts,
            'structured_change': structured_change
        }
        
    except Exception as e:
        logger.error(f"MERGE operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 