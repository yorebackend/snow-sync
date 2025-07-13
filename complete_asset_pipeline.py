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
        database = os.environ.get('SNOWFLAKE_DATABASE', 'AVASEC_VULNMGMT_DEV')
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
        
        # Check variant table
        cursor.execute("SELECT COUNT(*) FROM AVASEC_VULNMGMT_DEV.RAW.TENABLE_ASSET_DATA")
        variant_count = cursor.fetchone()[0]
        
        # Check structured table
        cursor.execute("SELECT COUNT(*) FROM AVASEC_VULNMGMT_DEV.RAW.TENABLE_ASSET_DATA_CLEANED")
        structured_count = cursor.fetchone()[0]
        
        # Check for duplicates in structured table
        cursor.execute("""
            SELECT 'id', COUNT(*) 
            FROM AVASEC_VULNMGMT_DEV.RAW.TENABLE_ASSET_DATA_CLEANED 
            GROUP BY 'id' 
            HAVING COUNT(*) > 1
        """)
        duplicates = cursor.fetchall()
        
        # Check recent records
        cursor.execute("""
            SELECT 'id', 'updated_at' 
            FROM AVASEC_VULNMGMT_DEV.RAW.TENABLE_ASSET_DATA_CLEANED 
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

def main():
    """Main pipeline function"""
    
    logger.info("🚀 Starting Complete Asset Pipeline")
    logger.info("=" * 60)
    logger.info("📋 Pipeline Steps:")
    logger.info("   1. Upload NDJSON files to Snowflake variant table")
    logger.info("   2. Execute MERGE operation to structured table")
    logger.info("   3. Validate pipeline results")
    logger.info("=" * 60)
    
    try:
        # Step 1: Upload to Snowflake
        upload_result = run_upload_to_snowflake()
        logger.info(f"✅ Upload completed: {upload_result['status']}")
        
        # Step 2: Execute MERGE operation
        merge_result = run_merge_operation()
        logger.info(f"✅ MERGE completed: {merge_result['status']}")
        
        # Step 3: Validate results
        validation_result = validate_pipeline_results()
        logger.info(f"✅ Validation completed")
        
        # Summary
        logger.info("=" * 60)
        logger.info("🎉 PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("=" * 60)
        logger.info(f"📊 Variant table records: {validation_result['variant_table_count']}")
        logger.info(f"📊 Structured table records: {validation_result['structured_table_count']}")
        logger.info(f"🔄 Records processed in MERGE: {merge_result.get('rows_affected', 'N/A')}")
        logger.info(f"⚠️  Duplicate records: {validation_result['duplicate_count']}")
        
        if validation_result['duplicate_count'] == 0:
            logger.info("✅ No duplicate records found - Data integrity maintained")
        
        return {
            'status': 'success',
            'upload_result': upload_result,
            'merge_result': merge_result,
            'validation_result': validation_result
        }
        
    except Exception as e:
        logger.error(f"❌ Pipeline failed: {e}")
        logger.error("Pipeline execution stopped due to error")
        sys.exit(1)

if __name__ == "__main__":
    main() 