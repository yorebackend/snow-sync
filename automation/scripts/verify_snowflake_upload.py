#!/usr/bin/env python3
"""
Verify Tenable data upload to Snowflake
Based on proven Bitsight implementation
"""

import snowflake.connector
import os
import base64
import sys
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization


def verify_snowflake_upload():
    """Verify that files were uploaded to Snowflake stage"""
    print("Verifying Tenable data upload to Snowflake...")
    
    # Decode base64-encoded passphrase
    passphrase_var = 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64'
    if passphrase_var in os.environ:
        passphrase_b64 = os.environ[passphrase_var]
        passphrase = base64.b64decode(passphrase_b64).decode('utf-8')
    else:
        passphrase = ''

    # Decode base64-encoded private key
    private_key_var = 'SNOWFLAKE_PRIVATE_KEY_BASE64'
    if private_key_var in os.environ:
        private_key_b64 = os.environ[private_key_var]
        private_key_pem = base64.b64decode(private_key_b64).decode('utf-8')
    else:
        raise ValueError('SNOWFLAKE_PRIVATE_KEY_BASE64 environment variable is required')

    # Decrypt and convert PEM to DER format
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

    # Connect to Snowflake
    conn = snowflake.connector.connect(
        user=os.environ['SNOWFLAKE_USER'],
        account=os.environ['SNOWFLAKE_ACCOUNT'],
        role=os.environ['SNOWFLAKE_ROLE'],
        warehouse=os.environ['SNOWFLAKE_WAREHOUSE'],
        database=os.environ['SNOWFLAKE_DATABASE'],
        schema=os.environ['SNOWFLAKE_SCHEMA'],
        private_key=private_key_b64_der
    )
    
    cs = conn.cursor()
    try:
        # List files in the stage
        list_sql = "LIST @TENABLE_ASSET_STAGE;"
        print('Executing LIST command:', list_sql)
        cs.execute(list_sql)
        
        files = cs.fetchall()
        print(f"Found {len(files)} files in TENABLE_ASSET_STAGE:")
        
        if not files:
            print("❌ No files found in stage")
            return False
        
        # Check for tenable files
        tenable_files = [f for f in files if 'tenable' in f[0].lower()]
        print(f"Found {len(tenable_files)} Tenable files:")
        
        for file_info in tenable_files:
            filename = file_info[0]
            size = file_info[1]
            modified = file_info[2]
            print(f"  📁 {filename} ({size} bytes, modified: {modified})")
        
        if len(tenable_files) == 0:
            print("❌ No Tenable files found in stage")
            return False
        
        print("✅ Verification successful - Tenable files found in Snowflake stage")
        return True
        
    finally:
        cs.close()
        conn.close()


def main():
    """Main function"""
    try:
        success = verify_snowflake_upload()
        if success:
            print("✅ Snowflake upload verification completed successfully")
            sys.exit(0)
        else:
            print("❌ Snowflake upload verification failed")
            sys.exit(1)
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main() 