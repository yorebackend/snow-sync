#!/usr/bin/env python3
"""
Complete Asset Pipeline Script

This script runs the complete asset data pipeline:
1. Upload NDJSON files to Snowflake stage and variant table
2. Execute MERGE operation to load data into structured table
3. Validate pipeline results
"""

import os
import sys
import logging
import subprocess
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def run_upload_to_snowflake() -> Dict[str, Any]:
    """Run the upload_to_snowflake.py script"""
    
    logger.info("Step 1: Starting upload to Snowflake...")
    
    try:
        # Run the upload script
        result = subprocess.run([
            sys.executable, 
            "automation/scripts/upload_to_snowflake.py",
            "--assets-only"
        ], capture_output=True, text=True, check=True)
        
        logger.info("Upload to Snowflake completed successfully")
        logger.info(f"Output: {result.stdout}")
        
        return {
            'status': 'success',
            'message': 'Upload to Snowflake completed',
            'output': result.stdout
        }
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Upload to Snowflake failed: {e}")
        logger.error(f"Error output: {e.stderr}")
        raise
    except Exception as e:
        logger.error(f"Error running upload script: {e}")
        raise

def run_merge_operation() -> Dict[str, Any]:
    """Run the MERGE operation script"""
    
    logger.info("Step 2: Starting MERGE operation...")
    
    try:
        # Import and run the merge script
        sys.path.append('automation/scripts')
        from execute_snowflake_merge import main as merge_main
        result = merge_main()
        
        logger.info("MERGE operation completed successfully")
        
        return result
        
    except Exception as e:
        logger.error(f"MERGE operation failed: {e}")
        raise

def validate_pipeline_results() -> Dict[str, Any]:
    """Validate the pipeline results"""
    
    logger.info("Step 3: Validating pipeline results...")
    
    try:
        import snowflake.connector
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        
        # Get connection
        account = os.environ.get('SNOWFLAKE_ACCOUNT')
        user = os.environ.get('SNOWFLAKE_USER')
        role = os.environ.get('SNOWFLAKE_ROLE')
        warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')
        
        # Private key authentication (DER base64)
        private_key_base64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
        passphrase = ''
        if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
            passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
        elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
            passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']
        private_key_pem = base64.b64decode(private_key_base64).decode('utf-8')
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
        
        cursor = conn.cursor()
        
        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        # Check variant table
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA")
        variant_count = cursor.fetchone()[0]
        
        # Check structured table
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED")
        structured_count = cursor.fetchone()[0]
        
        # Check for duplicates in structured table
        cursor.execute(f"""
            SELECT 'id', COUNT(*) 
            FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED 
            GROUP BY 'id' 
            HAVING COUNT(*) > 1
        """)
        duplicates = cursor.fetchall()
        
        # Check recent records
        cursor.execute(f"""
            SELECT 'id', 'updated_at' 
            FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED 
            ORDER BY 'updated_at' DESC 
            LIMIT 5
        """)
        recent_records = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        validation_result = {
            'variant_table_count': variant_count,
            'structured_table_count': structured_count,
            'duplicate_count': len(duplicates),
            'recent_records': recent_records
        }
        
        logger.info(f"Validation results: {validation_result}")
        
        # Check for issues
        if len(duplicates) > 0:
            logger.warning(f"Found {len(duplicates)} duplicate records in structured table")
        
        if structured_count == 0:
            logger.error("No records found in structured table")
            raise Exception("No records in structured table")
        
        return validation_result
        
    except Exception as e:
        logger.error(f"Validation failed: {e}")
        raise

def run_upload_vuln_to_snowflake() -> Dict[str, Any]:
    """Run the upload_to_snowflake.py script for vulnerabilities"""
    logger.info("Step 1b: Starting vulnerability upload to Snowflake...")
    try:
        result = subprocess.run([
            sys.executable,
            "automation/scripts/upload_to_snowflake.py",
            "--vulnerabilities-only"
        ], capture_output=True, text=True, check=True)
        logger.info("Vulnerability upload to Snowflake completed successfully")
        logger.info(f"Output: {result.stdout}")
        return {
            'status': 'success',
            'message': 'Vulnerability upload to Snowflake completed',
            'output': result.stdout
        }
    except subprocess.CalledProcessError as e:
        logger.error(f"Vulnerability upload to Snowflake failed: {e}")
        logger.error(f"Error output: {e.stderr}")
        raise
    except Exception as e:
        logger.error(f"Error running vulnerability upload script: {e}")
        raise

def run_merge_vuln_operation() -> Dict[str, Any]:
    """Run the MERGE operation script for vulnerabilities"""
    logger.info("Step 2b: Starting vulnerability MERGE operation...")
    try:
        sys.path.append('automation/scripts')
        from execute_snowflake_merge_vuln import main as merge_vuln_main
        result = merge_vuln_main()
        logger.info("Vulnerability MERGE operation completed successfully")
        return result
    except Exception as e:
        logger.error(f"Vulnerability MERGE operation failed: {e}")
        raise

def validate_vuln_pipeline_results() -> Dict[str, Any]:
    """Validate the vulnerability pipeline results"""
    logger.info("Step 3b: Validating vulnerability pipeline results...")
    try:
        import snowflake.connector
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        account = os.environ.get('SNOWFLAKE_ACCOUNT')
        user = os.environ.get('SNOWFLAKE_USER')
        role = os.environ.get('SNOWFLAKE_ROLE')
        warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')
        private_key_base64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
        passphrase = ''
        if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
            passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
        elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
            passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']
        private_key_pem = base64.b64decode(private_key_base64).decode('utf-8')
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
        cursor = conn.cursor()

        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_VULN_DATA")
        variant_count = cursor.fetchone()[0]
        cursor.execute(f"SELECT COUNT(*) FROM {database}.{schema}.TENABLE_VULN_DATA_CLEANED")
        structured_count = cursor.fetchone()[0]
        cursor.execute(f"""
            SELECT 'id', COUNT(*) 
            FROM {database}.{schema}.TENABLE_VULN_DATA_CLEANED 
            GROUP BY 'id' 
            HAVING COUNT(*) > 1
        """)
        duplicates = cursor.fetchall()
        cursor.execute(f"""
            SELECT 'id', 'last_found' 
            FROM {database}.{schema}.TENABLE_VULN_DATA_CLEANED
            ORDER BY 'last_found' DESC 
            LIMIT 5
        """)
        recent_records = cursor.fetchall()
        cursor.close()
        conn.close()
        validation_result = {
            'variant_table_count': variant_count,
            'structured_table_count': structured_count,
            'duplicate_count': len(duplicates),
            'recent_records': recent_records
        }
        logger.info(f"Vulnerability validation results: {validation_result}")
        if len(duplicates) > 0:
            logger.warning(f"Found {len(duplicates)} duplicate records in vuln structured table")
        if structured_count == 0:
            logger.error("No records found in vuln structured table")
            raise Exception("No records in vuln structured table")
        return validation_result
    except Exception as e:
        logger.error(f"Vulnerability validation failed: {e}")
        raise

def load_asset_data_to_variant() -> Dict[str, Any]:
    """Load data from cleaned asset table to variant table"""
    logger.info("Step 4: Loading asset data from cleaned table to variant table...")
    try:
        import snowflake.connector
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        
        # Get connection
        account = os.environ.get('SNOWFLAKE_ACCOUNT')
        user = os.environ.get('SNOWFLAKE_USER')
        role = os.environ.get('SNOWFLAKE_ROLE')
        warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')
        
        # Private key authentication (DER base64)
        private_key_base64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
        passphrase = ''
        if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
            passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
        elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
            passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']
        private_key_pem = base64.b64decode(private_key_base64).decode('utf-8')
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
        
        cursor = conn.cursor()
        
        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        # Load asset data from cleaned table to variant table
        cursor.execute(f"""
            INSERT INTO {database}.{schema}.AVA_VULN_MGMT_FINDINGS (
                SOURCE_TOOL,
                INGESTION_TIME,
                RAW_SOURCE_JSON
            )
            SELECT
                'tenable-asset' AS SOURCE_TOOL,
                CURRENT_TIMESTAMP() AS INGESTION_TIME,
                OBJECT_CONSTRUCT(*)
            FROM {database}.{schema}.TENABLE_ASSET_DATA_CLEANED
        """)
        
        rows_affected = cursor.rowcount
        cursor.close()
        conn.close()
        
        logger.info(f"Asset data loaded to variant table: {rows_affected} rows")
        
        return {
            'status': 'success',
            'message': f'Asset data loaded to variant table: {rows_affected} rows',
            'rows_affected': rows_affected
        }
        
    except Exception as e:
        logger.error(f"Failed to load asset data to variant table: {e}")
        raise

def load_vuln_data_to_variant() -> Dict[str, Any]:
    """Load data from cleaned vulnerability table to variant table"""
    logger.info("Step 4b: Loading vulnerability data from cleaned table to variant table...")
    try:
        import snowflake.connector
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        
        # Get connection
        account = os.environ.get('SNOWFLAKE_ACCOUNT')
        user = os.environ.get('SNOWFLAKE_USER')
        role = os.environ.get('SNOWFLAKE_ROLE')
        warehouse = os.environ.get('SNOWFLAKE_WAREHOUSE')
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')
        
        # Private key authentication (DER base64)
        private_key_base64 = os.environ.get('SNOWFLAKE_PRIVATE_KEY_BASE64')
        passphrase = ''
        if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
            passphrase = base64.b64decode(os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']).decode('utf-8')
        elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
            passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']
        private_key_pem = base64.b64decode(private_key_base64).decode('utf-8')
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
        
        cursor = conn.cursor()
        
        # Get database and schema from environment
        database = os.environ.get('SNOWFLAKE_DATABASE', 'SECDATA_DEV')
        schema = os.environ.get('SNOWFLAKE_SCHEMA', 'RAW')

        # Load vulnerability data from cleaned table to variant table
        cursor.execute(f"""
            INSERT INTO {database}.{schema}.AVA_VULN_MGMT_FINDINGS (
                SOURCE_TOOL,
                INGESTION_TIME,
                RAW_SOURCE_JSON
            )
            SELECT
                'tenable-vuln' AS SOURCE_TOOL,
                CURRENT_TIMESTAMP() AS INGESTION_TIME,
                OBJECT_CONSTRUCT(*)
            FROM {database}.{schema}.TENABLE_VULN_DATA_CLEANED
        """)
        
        rows_affected = cursor.rowcount
        cursor.close()
        conn.close()
        
        logger.info(f"Vulnerability data loaded to variant table: {rows_affected} rows")
        
        return {
            'status': 'success',
            'message': f'Vulnerability data loaded to variant table: {rows_affected} rows',
            'rows_affected': rows_affected
        }
        
    except Exception as e:
        logger.error(f"Failed to load vulnerability data to variant table: {e}")
        raise

def main():
    """Main pipeline function"""
    logger.info("🚀 Starting Complete Asset & Vulnerability Pipeline")
    logger.info("=" * 60)
    logger.info("📋 Pipeline Steps:")
    logger.info("   1. Upload NDJSON files to Snowflake variant table (assets & vulns)")
    logger.info("   2. Execute MERGE operation to structured table (assets & vulns)")
    logger.info("   3. Validate pipeline results (assets & vulns)")
    logger.info("   4. Load data from cleaned tables to variant table (assets & vulns)")
    logger.info("=" * 60)
    try:
        # Step 1: Upload to Snowflake (assets)
        upload_result = run_upload_to_snowflake()
        logger.info(f"✅ Asset upload completed: {upload_result['status']}")
        # Step 1b: Upload vulnerabilities
        upload_vuln_result = run_upload_vuln_to_snowflake()
        logger.info(f"✅ Vulnerability upload completed: {upload_vuln_result['status']}")
        # Step 2: Execute MERGE operation (assets)
        merge_result = run_merge_operation()
        logger.info(f"✅ Asset MERGE completed: {merge_result['status']}")
        # Step 2b: Execute MERGE operation (vulns)
        merge_vuln_result = run_merge_vuln_operation()
        logger.info(f"✅ Vulnerability MERGE completed: {merge_vuln_result['status']}")
        # Step 3: Validate results (assets)
        validation_result = validate_pipeline_results()
        logger.info(f"✅ Asset validation completed")
        # Step 3b: Validate results (vulns)
        validation_vuln_result = validate_vuln_pipeline_results()
        logger.info(f"✅ Vulnerability validation completed")
        
        # Step 4: Load asset data to variant table
        load_asset_result = load_asset_data_to_variant()
        logger.info(f"✅ Asset data loaded to variant table: {load_asset_result['rows_affected']} rows")
        
        # Step 4b: Load vulnerability data to variant table
        load_vuln_result = load_vuln_data_to_variant()
        logger.info(f"✅ Vulnerability data loaded to variant table: {load_vuln_result['rows_affected']} rows")
        
        # Summary
        logger.info("=" * 60)
        logger.info("🎉 PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info(f"📊 Asset variant table records: {validation_result['variant_table_count']}")
        logger.info(f"📊 Asset structured table records: {validation_result['structured_table_count']}")
        logger.info(f"⚠️  Asset duplicate records: {validation_result['duplicate_count']}")
        logger.info(f"📊 Vulnerability variant table records: {validation_vuln_result['variant_table_count']}")
        logger.info(f"📊 Vulnerability structured table records: {validation_vuln_result['structured_table_count']}")
        logger.info(f"⚠️  Vulnerability duplicate records: {validation_vuln_result['duplicate_count']}")
        logger.info(f"📊 Asset data loaded to variant: {load_asset_result['rows_affected']} rows")
        logger.info(f"📊 Vulnerability data loaded to variant: {load_vuln_result['rows_affected']} rows")
        return {
            'status': 'success',
            'upload_result': upload_result,
            'upload_vuln_result': upload_vuln_result,
            'merge_result': merge_result,
            'merge_vuln_result': merge_vuln_result,
            'validation_result': validation_result,
            'validation_vuln_result': validation_vuln_result,
            'load_asset_result': load_asset_result,
            'load_vuln_result': load_vuln_result
        }
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
        logger.error("Pipeline execution stopped due to error")
        sys.exit(1)

if __name__ == "__main__":
    main() 