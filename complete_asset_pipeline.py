#!/usr/bin/env python3
"""
Complete Asset Pipeline Script

This script uploads Tenable data to Snowflake variant tables:
1. Upload asset NDJSON files to TENABLE_ASSET_DATA
2. Upload vulnerability NDJSON files to TENABLE_VULN_DATA

Note: Transformation and loading to cleaned tables is handled by 
Snowflake tasks that run the stored procedures automatically.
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


def main():
    """Main pipeline function - Upload data to Snowflake variant tables"""
    logger.info("🚀 Starting Tenable Data Upload Pipeline")
    logger.info("=" * 80)
    logger.info("📋 Pipeline Responsibility:")
    logger.info("   • Upload asset NDJSON files → TENABLE_ASSET_DATA")
    logger.info("   • Upload vulnerability NDJSON files → TENABLE_VULN_DATA")
    logger.info("")
    logger.info("📌 Note: Data transformation is handled by Snowflake tasks that run")
    logger.info("   the stored procedures automatically on a schedule.")
    logger.info("=" * 80)
    
    try:
        # Step 1: Upload assets to Snowflake
        logger.info("\n📤 Step 1: Uploading assets to Snowflake...")
        upload_result = run_upload_to_snowflake()
        logger.info(f"✅ Asset upload completed: {upload_result['status']}")
        
        # Step 2: Upload vulnerabilities to Snowflake
        logger.info("\n📤 Step 2: Uploading vulnerabilities to Snowflake...")
        upload_vuln_result = run_upload_vuln_to_snowflake()
        logger.info(f"✅ Vulnerability upload completed: {upload_vuln_result['status']}")
        
        # Summary
        logger.info("\n" + "=" * 80)
        logger.info("🎉 UPLOAD PIPELINE COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info("✅ Data uploaded to:")
        logger.info("   • TENABLE_ASSET_DATA (variant table)")
        logger.info("   • TENABLE_VULN_DATA (variant table)")
        logger.info("")
        logger.info("⏳ Next steps (handled automatically by Snowflake tasks):")
        logger.info("   1. Transform data to *_CLEANED tables")
        logger.info("   2. Load data to AVA_VULN_MGMT_FINDINGS")
        logger.info("=" * 80)
        
        return {
            'status': 'success',
            'upload_result': upload_result,
            'upload_vuln_result': upload_vuln_result
        }
        
    except Exception as e:
        logger.error(f"\n❌ Upload pipeline failed: {e}")
        logger.error("Pipeline execution stopped due to error")
        sys.exit(1)

if __name__ == "__main__":
    main() 