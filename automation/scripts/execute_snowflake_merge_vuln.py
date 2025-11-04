#!/usr/bin/env python3
"""
Snowflake MERGE Execution Script for Vulnerabilities

This script executes the MERGE operation to load data from the variant table
(TENABLE_VULN_DATA) to the structured table (TENABLE_VULN_DATA_CLEANED).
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
    """
    Execute the MERGE operation from variant table to structured table for vulnerabilities using stored procedure.
    
    IMPORTANT: This uses COMPOSITE KEY matching to support both:
    - Dashboard CSV exports (have 'id' but no vuln_id)
    - API exports (have 'vuln_id' but no 'id')
    
    Composite Key: asset_uuid + plugin_id + port + protocol
    """
    
    # Get database and schema from environment
    database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
    schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

    try:
        cursor = conn.cursor()
        
        # Execute the stored procedure
        logger.info("Starting MERGE operation with COMPOSITE KEY matching (asset_uuid + plugin_id + port + protocol)...")
        logger.info("This supports both Dashboard CSV exports (with 'id') and API exports (with 'vuln_id')")
        logger.info(f"Calling SP_MERGE_TENABLE_VULN_DATA with database={database}, schema={schema}")
        
        # Call the stored procedure
        cursor.execute("CALL SP_MERGE_TENABLE_VULN_DATA(?, ?)", (database, schema))
        
        # Get the result from stored procedure
        result = cursor.fetchone()
        if result:
            result_message = result[0]
            logger.info(f"Stored procedure returned: {result_message}")
        
        # Get the number of rows affected (Note: stored procedures don't return rowcount directly)
        # We'll use a separate query to get approximate count
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_VULN_DATA_CLEANED")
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

def main():
    """Main function to execute the MERGE operation for vulnerabilities"""
    try:
        # Connect to Snowflake
        conn = get_snowflake_connection()
        
        # Execute MERGE operation
        result = execute_merge_operation(conn)
        
        # Close connection
        conn.close()
        
        logger.info("MERGE operation completed successfully")
        return result
    except Exception as e:
        logger.error(f"MERGE operation failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 