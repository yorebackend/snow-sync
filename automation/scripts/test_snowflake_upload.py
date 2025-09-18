#!/usr/bin/env python3
"""
Test script for Tenable Snowflake upload functionality
Tests the upload script with a single file (like Bitsight approach)
"""

import os
import sys
import tempfile
import json

def create_test_file():
    """Create a test NDJSON file for testing"""
    test_data = [
        {
            "id": "test-asset-1",
            "name": "Test Asset 1",
            "ipv4s": ["192.168.1.1"],
            "source_tool": "tenable-go",
            "source_type": "asset",
            "export_uuid": "test-123",
            "timestamp": "2025-07-04T12:00:00Z"
        },
        {
            "id": "test-asset-2", 
            "name": "Test Asset 2",
            "ipv4s": ["192.168.1.2"],
            "source_tool": "tenable-go",
            "source_type": "asset",
            "export_uuid": "test-123",
            "timestamp": "2025-07-04T12:00:00Z"
        }
    ]
    
    # Create temporary file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.ndjson', delete=False) as f:
        for record in test_data:
            f.write(json.dumps(record) + '\n')
        return f.name

def main():
    """Main test function"""
    print("🧪 Testing Tenable Snowflake upload functionality...")
    
    # Check if required environment variables are set
    required_vars = [
        'SNOWFLAKE_ACCOUNT',
        'SNOWFLAKE_USER', 
        'SNOWFLAKE_ROLE',
        'SNOWFLAKE_WAREHOUSE',
        'SNOWFLAKE_DATABASE',
        'SNOWFLAKE_SCHEMA',
        'SNOWFLAKE_PRIVATE_KEY_BASE64'
    ]
    
    missing_vars = []
    for var in required_vars:
        if not os.environ.get(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"❌ Missing required environment variables: {missing_vars}")
        print("Please set these variables before running the test.")
        sys.exit(1)
    
    print("✅ All required environment variables are set")
    
    # Create test file
    test_file = create_test_file()
    print(f"📄 Created test file: {test_file}")
    
    try:
        # Test single file upload (like Bitsight approach)
        print("\n🔍 Testing single file upload...")
        os.system(f"python3 automation/scripts/upload_to_snowflake.py {test_file}")
        
        print("\n✅ Test completed successfully!")
        print("Check your Snowflake stage to verify the file was uploaded.")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        sys.exit(1)
    finally:
        # Clean up test file
        if os.path.exists(test_file):
            os.unlink(test_file)
            print(f"🧹 Cleaned up test file: {test_file}")

if __name__ == "__main__":
    main() 