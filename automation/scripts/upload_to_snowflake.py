#!/usr/bin/env python3
"""
Snowflake copy script for Tenable data
Handles connection to Snowflake and copying NDJSON files to Snowflake stage
Based on proven Bitsight implementation
"""

import snowflake.connector
import os
import base64
import sys
import glob
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization


def copy_file_to_snowflake(file_path, stage_name=None, table_name=None):
    """Copy a single NDJSON file to Snowflake stage"""
    print(f"Copying {file_path} to Snowflake...")
    
    # Determine stage and table if not provided
    if stage_name is None:
        file_type = get_file_type(os.path.basename(file_path))
        if file_type == 'assets':
            stage_name = os.environ.get('SNOWFLAKE_STAGE_ASSETS', 'TENABLE_ASSET_STAGE')
            table_name = os.environ.get('SNOWFLAKE_TABLE_ASSETS', 'TENABLE_ASSET_DATA')
        elif file_type == 'vulnerabilities':
            stage_name = os.environ.get('SNOWFLAKE_STAGE_VULNERABILITIES', 'TENABLE_VULNERABILITY_STAGE')
            table_name = os.environ.get('SNOWFLAKE_TABLE_VULNERABILITIES', 'TENABLE_VULNERABILITY_DATA')
        else:
            stage_name = 'TENABLE_DATA_STAGE'
            table_name = None
    
    # Get passphrase (try base64 encoded first, then plain text)
    passphrase = ''
    if 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64' in os.environ:
        passphrase_b64 = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE_BASE64']
        passphrase = base64.b64decode(passphrase_b64).decode('utf-8')
    elif 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE' in os.environ:
        passphrase = os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE']

    # Get private key (try base64 encoded first, then file path)
    private_key_pem = None
    if 'SNOWFLAKE_PRIVATE_KEY_BASE64' in os.environ:
        private_key_b64 = os.environ['SNOWFLAKE_PRIVATE_KEY_BASE64']
        private_key_pem = base64.b64decode(private_key_b64).decode('utf-8')
    elif 'SNOWFLAKE_PRIVATE_KEY_PATH' in os.environ:
        private_key_path = os.environ['SNOWFLAKE_PRIVATE_KEY_PATH']
        if os.path.exists(private_key_path):
            with open(private_key_path, 'r') as f:
                private_key_pem = f.read()
        else:
            raise ValueError(f'Private key file not found: {private_key_path}')
    else:
        raise ValueError('Either SNOWFLAKE_PRIVATE_KEY_BASE64 or SNOWFLAKE_PRIVATE_KEY_PATH environment variable is required')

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
        # Step 0: Ensure warehouse is active
        warehouse = os.environ['SNOWFLAKE_WAREHOUSE']
        use_warehouse_sql = f"USE WAREHOUSE {warehouse};"
        print('Executing USE WAREHOUSE command:', use_warehouse_sql)
        cs.execute(use_warehouse_sql)
        print('Warehouse activated successfully!')
        
        # Step 1: Upload file to Snowflake stage using PUT command
        put_sql = f"PUT file://{file_path} @{stage_name} AUTO_COMPRESS=FALSE OVERWRITE=TRUE;"
        print('Executing PUT command:', put_sql)
        cs.execute(put_sql)
        print('PUT command executed successfully!')
        
        # Step 2: Copy from stage to table (if table name is provided)
        if table_name:
            copy_sql = f"COPY INTO {table_name} FROM @{stage_name}/{os.path.basename(file_path)} FILE_FORMAT=(TYPE=JSON) ON_ERROR='CONTINUE';"
            print('Executing COPY command:', copy_sql)
            cs.execute(copy_sql)
            print('COPY command executed successfully!')
        else:
            print('Skipping COPY command - no table name specified')
        
    finally:
        cs.close()
        conn.close()


def get_file_type(filename):
    """Determine if file contains assets or vulnerabilities based on filename"""
    if 'assets' in filename.lower():
        return 'assets'
    elif 'vulnerabilities' in filename.lower() or 'vuln' in filename.lower():
        return 'vulnerabilities'
    else:
        return 'unknown'


def main():
    """Main function to process NDJSON files and upload to Snowflake"""
    # Configuration
    stages = {
        'assets': os.environ.get('SNOWFLAKE_STAGE_ASSETS', 'TENABLE_ASSET_STAGE'),
        'vulnerabilities': os.environ.get('SNOWFLAKE_STAGE_VULNERABILITIES', 'TENABLE_VULNERABILITY_STAGE')
    }
    
    tables = {
        'assets': os.environ.get('SNOWFLAKE_TABLE_ASSETS', 'TENABLE_ASSET_DATA'),
        'vulnerabilities': os.environ.get('SNOWFLAKE_TABLE_VULNERABILITIES', 'TENABLE_VULNERABILITY_DATA')
    }
    
    data_dir = os.environ.get('TENABLE_DATA_DIR', 'data')
    
    # Check if specific file path is provided as argument
    if len(sys.argv) == 2:
        # Single file mode (like Bitsight script)
        file_path = sys.argv[1]
        if not os.path.exists(file_path):
            print(f"Error: File {file_path} does not exist")
            sys.exit(1)
        
        filename = os.path.basename(file_path)
        file_type = get_file_type(filename)
        
        if file_type == 'unknown':
            print(f"Warning: Unknown file type for {filename}, using default stage")
            stage_name = 'TENABLE_DATA_STAGE'
            table_name = None
        else:
            stage_name = stages[file_type]
            table_name = tables[file_type]
        
        try:
            copy_file_to_snowflake(file_path, stage_name, table_name)
            print(f"✅ Successfully copied {file_path} to Snowflake")
        except Exception as e:
            print(f"Error copying file {file_path}: {e}")
            sys.exit(1)
    
    else:
        # Batch mode - process all files in data directory
        files = glob.glob(f"{data_dir}/*.ndjson")

        if not files:
            print("⚠️ No .ndjson files found to upload.")
            return

        print(f"🔍 Found {len(files)} files to process:")
        for file in files:
            print(f"  - {file}")

        # Process each file
        upload_stats = {
            'assets': {'files': 0, 'records': 0},
            'vulnerabilities': {'files': 0, 'records': 0}
        }
        
        for file_path in files:
            filename = os.path.basename(file_path)
            file_type = get_file_type(filename)
            
            if file_type == 'unknown':
                print(f"⚠️ Skipping unknown file type: {filename}")
                continue
            
            print(f"\n{'='*60}")
            print(f"📄 Processing {file_type}: {filename}")
            print(f"{'='*60}")
            
            stage_name = stages[file_type]
            table_name = tables[file_type]
            
            try:
                # Copy file to Snowflake
                copy_file_to_snowflake(file_path, stage_name, table_name)
                
                # Update stats
                with open(file_path, 'r') as f:
                    record_count = sum(1 for line in f)
                upload_stats[file_type]['files'] += 1
                upload_stats[file_type]['records'] += record_count
                
                print(f"✅ Successfully processed {file_type} file")
                
            except Exception as e:
                print(f"❌ Failed to process {file_type} file: {e}")
                continue
        
        # Print summary
        print(f"\n{'='*60}")
        print("📊 UPLOAD SUMMARY")
        print(f"{'='*60}")
        for data_type, stats in upload_stats.items():
            print(f"📁 {data_type.capitalize()}: {stats['files']} files, {stats['records']:,} records")
        print(f"{'='*60}")
        
        print("\n✅ All files processed successfully.")


if __name__ == "__main__":
    main()
