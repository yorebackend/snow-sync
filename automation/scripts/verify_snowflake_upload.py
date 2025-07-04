#!/usr/bin/env python3
"""
Snowflake upload verification script for Tenable data
Verifies that data was successfully uploaded to Snowflake tables
"""

import snowflake.connector
import os
import base64
import sys
import glob
from datetime import datetime, timedelta
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization


def connect_to_snowflake():
    """Connect to Snowflake with JWT authentication using base64 encoded private key"""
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


def setup_snowflake_context(cs):
    """Setup Snowflake context (role, warehouse, database, schema)"""
    # Set role first
    role = os.environ['SNOWFLAKE_ROLE']
    print(f"🔧 Setting role: {role}")
    try:
        if '-' in role or ' ' in role:
            cs.execute(f'USE ROLE "{role}"')
        else:
            cs.execute(f"USE ROLE {role}")
        print(f"✅ Role {role} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate role {role}: {e}")
        raise
    
    # Set warehouse
    warehouse = os.environ['SNOWFLAKE_WAREHOUSE']
    print(f"🔧 Setting warehouse: {warehouse}")
    try:
        cs.execute(f"USE WAREHOUSE {warehouse}")
        print(f"✅ Warehouse {warehouse} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate warehouse {warehouse}: {e}")
        raise
    
    # Set database
    database = os.environ['SNOWFLAKE_DATABASE']
    print(f"🔧 Setting database: {database}")
    try:
        cs.execute(f"USE DATABASE {database}")
        print(f"✅ Database {database} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate database {database}: {e}")
        raise
        
    # Set schema
    schema = os.environ['SNOWFLAKE_SCHEMA']
    print(f"🔧 Setting schema: {schema}")
    try:
        cs.execute(f"USE SCHEMA {schema}")
        print(f"✅ Schema {schema} activated successfully")
    except Exception as e:
        print(f"❌ Failed to activate schema {schema}: {e}")
        raise


def verify_table_data(cs, table_name, expected_min_records=0):
    """Verify that table has data and meets minimum record requirements"""
    print(f"🔍 Verifying table: {table_name}")
    
    # Get total record count
    count_query = f"SELECT COUNT(*) FROM {table_name}"
    try:
        cs.execute(count_query)
        result = cs.fetchone()
        record_count = result[0] if result else 0
        print(f"📊 Total records in {table_name}: {record_count:,}")
        
        if record_count < expected_min_records:
            print(f"⚠️ Warning: Table {table_name} has fewer records than expected minimum ({expected_min_records})")
            return False
        else:
            print(f"✅ Table {table_name} meets minimum record requirements")
            return True
            
    except Exception as e:
        print(f"❌ Failed to count records in {table_name}: {e}")
        return False


def verify_recent_data(cs, table_name, days_back=1):
    """Verify that table has recent data from the last N days"""
    print(f"🔍 Verifying recent data in: {table_name}")
    
    # Check for recent data based on timestamp field
    # Try different possible timestamp field names
    timestamp_fields = ['timestamp', 'created_at', 'updated_at', 'export_timestamp']
    
    for field in timestamp_fields:
        try:
            # Check if field exists
            desc_query = f"DESCRIBE TABLE {table_name}"
            cs.execute(desc_query)
            columns = [row[0].lower() for row in cs.fetchall()]
            
            if field in columns:
                # Query for recent data
                recent_query = f"""
                SELECT COUNT(*) 
                FROM {table_name} 
                WHERE {field} >= DATEADD(day, -{days_back}, CURRENT_TIMESTAMP())
                """
                cs.execute(recent_query)
                result = cs.fetchone()
                recent_count = result[0] if result else 0
                
                print(f"📊 Recent records (last {days_back} days) in {table_name}: {recent_count:,}")
                
                if recent_count > 0:
                    print(f"✅ Recent data found in {table_name} using field '{field}'")
                    return True
                else:
                    print(f"⚠️ No recent data found in {table_name} using field '{field}'")
                    
        except Exception as e:
            print(f"⚠️ Could not check field '{field}' in {table_name}: {e}")
            continue
    
    print(f"❌ No recent data found in {table_name} using any timestamp field")
    return False


def verify_data_quality(cs, table_name):
    """Verify data quality by checking for required fields and data types"""
    print(f"🔍 Verifying data quality in: {table_name}")
    
    try:
        # Get table structure
        desc_query = f"DESCRIBE TABLE {table_name}"
        cs.execute(desc_query)
        columns = cs.fetchall()
        
        print(f"📋 Table structure for {table_name}:")
        for col in columns:
            print(f"  - {col[0]}: {col[1]}")
        
        # Check for required metadata fields
        required_fields = ['source_tool', 'source_type']
        column_names = [col[0].lower() for col in columns]
        
        missing_fields = []
        for field in required_fields:
            if field not in column_names:
                missing_fields.append(field)
        
        if missing_fields:
            print(f"❌ Missing required fields in {table_name}: {missing_fields}")
            return False
        else:
            print(f"✅ All required fields present in {table_name}")
        
        # Check for data in required fields
        for field in required_fields:
            null_check_query = f"SELECT COUNT(*) FROM {table_name} WHERE {field} IS NULL"
            cs.execute(null_check_query)
            result = cs.fetchone()
            null_count = result[0] if result else 0
            
            if null_count > 0:
                print(f"⚠️ Warning: {null_count} records have NULL values in {field}")
            else:
                print(f"✅ No NULL values found in {field}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to verify data quality in {table_name}: {e}")
        return False


def main():
    """Main function to verify Snowflake upload"""
    # Configuration
    tables = {
        'assets': os.environ.get('SNOWFLAKE_TABLE_ASSETS', 'TENABLE_ASSET_DATA'),
        'vulnerabilities': os.environ.get('SNOWFLAKE_TABLE_VULNERABILITIES', 'TENABLE_VULNERABILITY_DATA')
    }
    
    # Expected minimum records (adjust based on your data volume)
    expected_min_records = {
        'assets': 100,
        'vulnerabilities': 1000
    }
    
    print("🔍 Starting Snowflake upload verification...")
    
    try:
        # Connect to Snowflake
        print("🔌 Connecting to Snowflake...")
        conn = connect_to_snowflake()
        cs = conn.cursor()
        
        # Setup context
        setup_snowflake_context(cs)
        
        # Verify each table
        verification_results = {}
        
        for data_type, table_name in tables.items():
            print(f"\n{'='*60}")
            print(f"🔍 VERIFYING {data_type.upper()}")
            print(f"{'='*60}")
            
            results = {}
            
            # Verify table exists and has data
            results['has_data'] = verify_table_data(cs, table_name, expected_min_records[data_type])
            
            # Verify recent data
            results['has_recent_data'] = verify_recent_data(cs, table_name, days_back=1)
            
            # Verify data quality
            results['data_quality'] = verify_data_quality(cs, table_name)
            
            verification_results[data_type] = results
            
            # Print summary for this table
            print(f"\n📊 {data_type.capitalize()} Verification Summary:")
            print(f"  - Has data: {'✅' if results['has_data'] else '❌'}")
            print(f"  - Has recent data: {'✅' if results['has_recent_data'] else '❌'}")
            print(f"  - Data quality: {'✅' if results['data_quality'] else '❌'}")
        
        # Overall verification summary
        print(f"\n{'='*60}")
        print("📊 OVERALL VERIFICATION SUMMARY")
        print(f"{'='*60}")
        
        all_passed = True
        for data_type, results in verification_results.items():
            passed = all(results.values())
            status = "✅ PASSED" if passed else "❌ FAILED"
            print(f"📁 {data_type.capitalize()}: {status}")
            all_passed = all_passed and passed
        
        print(f"{'='*60}")
        
        if all_passed:
            print("🎉 All verifications passed! Data upload was successful.")
        else:
            print("⚠️ Some verifications failed. Please check the details above.")
            sys.exit(1)
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        try:
            cs.close()
            conn.close()
        except:
            pass


if __name__ == "__main__":
    main() 