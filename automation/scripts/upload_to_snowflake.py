#!/usr/bin/env python3
"""
Snowflake copy script for Tenable data
Handles connection to Snowflake and copying NDJSON files to Snowflake stage
"""

import snowflake.connector
import os
import base64
import sys
import glob
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization


def connect_to_snowflake():
    """Connect to Snowflake with JWT authentication"""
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
    return snowflake.connector.connect(
        user=os.environ['SNOWFLAKE_USER'],
        account=os.environ['SNOWFLAKE_ACCOUNT'],
        role=os.environ['SNOWFLAKE_ROLE'],
        warehouse=os.environ['SNOWFLAKE_WAREHOUSE'],
        database=os.environ['SNOWFLAKE_DATABASE'],
        schema=os.environ['SNOWFLAKE_SCHEMA'],
        private_key=private_key_b64_der
    )


def upload_file(cs, file_path, stage, table):
    """Upload a single NDJSON file to Snowflake stage and load into table"""
    filename = os.path.basename(file_path)
    
    # Set role first, then warehouse
    role = os.environ['SNOWFLAKE_ROLE']
    print(f"🔧 Setting role: {role}")
    try:
        # Quote the role name if it contains special characters
        if '-' in role or ' ' in role:
            cs.execute(f'USE ROLE "{role}"')
        else:
            cs.execute(f"USE ROLE {role}")
        print(f"✅ Role {role} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate role {role}: {e}")
        print("🔍 Checking available roles...")
        try:
            cs.execute("SHOW ROLES")
            roles = cs.fetchall()
            print("Available roles:")
            for role_row in roles:
                print(f"  - {role_row[1]}")
        except Exception as show_error:
            print(f"Could not list roles: {show_error}")
        raise
    
    warehouse = os.environ['SNOWFLAKE_WAREHOUSE']
    print(f"🔧 Setting warehouse: {warehouse}")
    try:
        cs.execute(f"USE WAREHOUSE {warehouse}")
        print(f"✅ Warehouse {warehouse} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate warehouse {warehouse}: {e}")
        print("🔍 Checking available warehouses...")
        try:
            cs.execute("SHOW WAREHOUSES")
            warehouses = cs.fetchall()
            print("Available warehouses:")
            for wh_row in warehouses:
                print(f"  - {wh_row[1]} (Status: {wh_row[2]})")
        except Exception as show_error:
            print(f"Could not list warehouses: {show_error}")
        raise
    
    # Step 1: Upload file to Snowflake stage using PUT command
    put_cmd = f"PUT file://{file_path} @{stage} AUTO_COMPRESS=TRUE OVERWRITE=TRUE"
    print(f"🔼 Uploading: {put_cmd}")
    cs.execute(put_cmd)
    print(f"✅ File uploaded to stage successfully")
    
    # Step 2: Copy from stage to table
    copy_cmd = f"COPY INTO {table} FROM @{stage}/{filename}.gz FILE_FORMAT=(TYPE=JSON) ON_ERROR='CONTINUE'"
    print(f"📥 Loading: {copy_cmd}")
    cs.execute(copy_cmd)
    print(f"✅ Data loaded into table successfully")


def validate_snowflake_objects(cs, warehouse, database, schema, stage, table):
    """Validate that all required Snowflake objects exist"""
    # Set role first
    role = os.environ["SNOWFLAKE_ROLE"]
    print(f"🔧 Setting role: {role}")
    try:
        cs.execute(f"USE ROLE {role}")
        print(f"✅ Role {role} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate role {role}: {e}")
        raise
    
    print(f"🔧 Setting warehouse: {warehouse}")
    try:
        cs.execute(f"USE WAREHOUSE {warehouse}")
        print(f"✅ Warehouse {warehouse} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate warehouse {warehouse}: {e}")
        raise
        
    print(f"🔧 Setting database: {database}")
    try:
        cs.execute(f"USE DATABASE {database}")
        print(f"✅ Database {database} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate database {database}: {e}")
        raise
        
    print(f"🔧 Setting schema: {schema}")
    try:
        cs.execute(f"USE SCHEMA {schema}")
        print(f"✅ Schema {schema} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate schema {schema}: {e}")
        raise
    
    # Check if stage exists
    print(f"🔍 Checking if stage {stage} exists...")
    try:
        cs.execute(f"DESCRIBE STAGE {stage}")
        print(f"✅ Stage {stage} exists")
    except Exception as e:
        print(f"❌ Stage {stage} does not exist or access denied: {e}")
        raise
        
    # Check if table exists
    print(f"🔍 Checking if table {table} exists...")
    try:
        cs.execute(f"DESCRIBE TABLE {table}")
        print(f"✅ Table {table} exists")
    except Exception as e:
        print(f"❌ Table {table} does not exist or access denied: {e}")
        raise


def main():
    """Main function to process NDJSON files and upload to Snowflake"""
    stage = "TENABLE_ASSET_STAGE"
    table = "TENABLE_ASSET_DATA"
    files = glob.glob("data/*.ndjson")

    if not files:
        print("⚠️ No .ndjson files found to upload.")
        return

    try:
        conn = connect_to_snowflake()
        cs = conn.cursor()
        
        # Get environment variables
        warehouse = os.environ["SNOWFLAKE_WAREHOUSE"]
        database = os.environ["SNOWFLAKE_DATABASE"]
        schema = os.environ["SNOWFLAKE_SCHEMA"]
        
        # Validate all required objects exist
        #validate_snowflake_objects(cs, warehouse, database, schema, stage, table)
        
        # Upload each file
        for file_path in files:
            print(f"\n📄 Processing: {file_path}")
            upload_file(cs, file_path, stage, table)
            
        print("\n✅ All files uploaded and loaded successfully.")
        
    except Exception as e:
        print(f"❌ Upload failed: {e}")
        sys.exit(1)
    finally:
        try:
            cs.close()
            conn.close()
        except:
            pass


if __name__ == "__main__":
    main()
