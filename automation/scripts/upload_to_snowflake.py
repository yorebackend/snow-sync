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


def get_snowflake_connection():
    """Create and return a Snowflake connection with proper authentication"""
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
    return snowflake.connector.connect(
        user=os.environ['SNOWFLAKE_USER'],
        account=os.environ['SNOWFLAKE_ACCOUNT'],
        role=os.environ['SNOWFLAKE_ROLE'],
        warehouse=os.environ['SNOWFLAKE_WAREHOUSE'],
        database=os.environ['SNOWFLAKE_DATABASE'],
        schema=os.environ['SNOWFLAKE_SCHEMA'],
        private_key=private_key_b64_der
    )


def copy_file_to_snowflake(file_path, stage_name, table_name):
    """Copy a single NDJSON file to Snowflake stage and table"""
    print(f"Copying {file_path} to Snowflake...")
    
    conn = get_snowflake_connection()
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
        
        # Step 2: Copy from stage to table
        copy_sql = f"COPY INTO {table_name} FROM @{stage_name}/{os.path.basename(file_path)} FILE_FORMAT=(TYPE=JSON) ON_ERROR='CONTINUE';"
        print('Executing COPY command:', copy_sql)
        cs.execute(copy_sql)
        print('COPY command executed successfully!')
        
    finally:
        cs.close()
        conn.close()


def upload_assets(data_dir='data'):
    """Upload all asset files to Snowflake"""
    print(f"\n{'='*60}")
    print("📊 UPLOADING ASSETS TO SNOWFLAKE")
    print(f"{'='*60}")
    
    # Configuration for assets
    stage_name = os.environ.get('SNOWFLAKE_STAGE_ASSETS', 'TENABLE_ASSET_STAGE')
    table_name = os.environ.get('SNOWFLAKE_TABLE_ASSETS', 'TENABLE_ASSET_DATA')
    
    # Find all asset files
    asset_files = glob.glob(f"{data_dir}/*assets*.ndjson")
    
    if not asset_files:
        print("⚠️ No asset files found to upload.")
        return {'files': 0, 'records': 0}
    
    print(f"🔍 Found {len(asset_files)} asset files:")
    for file in asset_files:
        print(f"  - {file}")
    
    # Process each asset file
    upload_stats = {'files': 0, 'records': 0}
    
    for file_path in asset_files:
        filename = os.path.basename(file_path)
        print(f"\n📄 Processing asset file: {filename}")
        
        try:
            # Copy file to Snowflake
            copy_file_to_snowflake(file_path, stage_name, table_name)
            
            # Update stats
            with open(file_path, 'r') as f:
                record_count = sum(1 for line in f)
            upload_stats['files'] += 1
            upload_stats['records'] += record_count
            
            print(f"✅ Successfully processed asset file: {filename}")
            
        except Exception as e:
            print(f"❌ Failed to process asset file {filename}: {e}")
            continue
    
    print(f"\n📊 Asset upload summary: {upload_stats['files']} files, {upload_stats['records']:,} records")
    return upload_stats


def upload_vulnerabilities(data_dir='data'):
    """Upload all vulnerability files to Snowflake"""
    print(f"\n{'='*60}")
    print("🔍 UPLOADING VULNERABILITIES TO SNOWFLAKE")
    print(f"{'='*60}")
    
    # Configuration for vulnerabilities
    stage_name = os.environ.get('SNOWFLAKE_STAGE_VULNERABILITIES', 'TENABLE_VULNERABILITY_STAGE')
    table_name = os.environ.get('SNOWFLAKE_TABLE_VULNERABILITIES', 'TENABLE_VULNERABILITY_DATA')
    
    # Find all vulnerability files
    vuln_files = glob.glob(f"{data_dir}/*vulnerabilities*.ndjson")
    
    if not vuln_files:
        print("⚠️ No vulnerability files found to upload.")
        return {'files': 0, 'records': 0}
    
    print(f"🔍 Found {len(vuln_files)} vulnerability files:")
    for file in vuln_files:
        print(f"  - {file}")
    
    # Process each vulnerability file
    upload_stats = {'files': 0, 'records': 0}
    
    for file_path in vuln_files:
        filename = os.path.basename(file_path)
        print(f"\n📄 Processing vulnerability file: {filename}")
        
        try:
            # Copy file to Snowflake
            copy_file_to_snowflake(file_path, stage_name, table_name)
            
            # Update stats
            with open(file_path, 'r') as f:
                record_count = sum(1 for line in f)
            upload_stats['files'] += 1
            upload_stats['records'] += record_count
            
            print(f"✅ Successfully processed vulnerability file: {filename}")
            
        except Exception as e:
            print(f"❌ Failed to process vulnerability file {filename}: {e}")
            continue
    
    print(f"\n📊 Vulnerability upload summary: {upload_stats['files']} files, {upload_stats['records']:,} records")
    return upload_stats


def upload_single_file(file_path):
    """Upload a single file to Snowflake (legacy function for backward compatibility)"""
    print(f"Uploading single file: {file_path}")
    
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} does not exist")
        sys.exit(1)
    
    filename = os.path.basename(file_path)
    file_type = get_file_type(filename)
    
    # Determine stage and table based on file type
    if file_type == 'assets':
        stage_name = os.environ.get('SNOWFLAKE_STAGE_ASSETS', 'TENABLE_ASSET_STAGE')
        table_name = os.environ.get('SNOWFLAKE_TABLE_ASSETS', 'TENABLE_ASSET_DATA')
    elif file_type == 'vulnerabilities':
        stage_name = os.environ.get('SNOWFLAKE_STAGE_VULNERABILITIES', 'TENABLE_VULNERABILITY_STAGE')
        table_name = os.environ.get('SNOWFLAKE_TABLE_VULNERABILITIES', 'TENABLE_VULNERABILITY_DATA')
    else:
        print(f"Warning: Unknown file type for {filename}")
        return
    
    try:
        copy_file_to_snowflake(file_path, stage_name, table_name)
        print(f"✅ Successfully copied {file_path} to Snowflake")
    except Exception as e:
        print(f"Error copying file {file_path}: {e}")
        sys.exit(1)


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
    data_dir = os.environ.get('TENABLE_DATA_DIR', 'data')
    
    # Debug: Print command line arguments
    print(f"🔍 Command line arguments: {sys.argv}")
    
    # Check for specific data type flags first
    upload_assets_only = '--assets-only' in sys.argv
    upload_vulns_only = '--vulnerabilities-only' in sys.argv or '--vulns-only' in sys.argv
    
    print(f"🔍 Flags detected - Assets only: {upload_assets_only}, Vulnerabilities only: {upload_vulns_only}")
    
    # Check command line arguments (single file mode)
    if len(sys.argv) == 2 and not upload_assets_only and not upload_vulns_only:
        # Single file mode (only if not a flag)
        print(f"📄 Single file mode detected: {sys.argv[1]}")
        upload_single_file(sys.argv[1])
        return
    
    if upload_assets_only:
        print("🚀 Uploading assets only...")
        upload_assets(data_dir)
    elif upload_vulns_only:
        print("🚀 Uploading vulnerabilities only...")
        upload_vulnerabilities(data_dir)
    else:
        # Default: upload both assets and vulnerabilities
        print("🚀 Uploading both assets and vulnerabilities...")
        asset_stats = upload_assets(data_dir)
        vuln_stats = upload_vulnerabilities(data_dir)
        
        # Print overall summary
        print(f"\n{'='*60}")
        print("📊 OVERALL UPLOAD SUMMARY")
        print(f"{'='*60}")
        print(f"📁 Assets: {asset_stats['files']} files, {asset_stats['records']:,} records")
        print(f"🔍 Vulnerabilities: {vuln_stats['files']} files, {vuln_stats['records']:,} records")
        total_files = asset_stats['files'] + vuln_stats['files']
        total_records = asset_stats['records'] + vuln_stats['records']
        print(f"📈 Total: {total_files} files, {total_records:,} records")
        print(f"{'='*60}")
        
        print("\n✅ All files processed successfully.")


if __name__ == "__main__":
    main()
