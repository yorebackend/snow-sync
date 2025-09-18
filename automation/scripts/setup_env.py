#!/usr/bin/env python3
"""
Environment Setup Script for Tenable Data Ingestion
This script helps set up environment variables for Snowflake connection
"""

import os
import sys
from pathlib import Path

def setup_snowflake_env():
    """Set up Snowflake environment variables from .env file and private key"""
    
    # Load .env file
    env_file = Path("tenable-go/.env")
    if not env_file.exists():
        print("❌ .env file not found in tenable-go/ directory")
        return False
    
    # Read .env file
    env_vars = {}
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                env_vars[key] = value
    
    # Read private key file
    private_key_path = Path("tenable-go/avasec_key.p8")
    if not private_key_path.exists():
        print("❌ Private key file not found: tenable-go/avasec_key.p8")
        return False
    
    try:
        with open(private_key_path, 'r') as f:
            private_key_content = f.read()
        
        # Set environment variables
        os.environ['SNOWFLAKE_PRIVATE_KEY'] = private_key_content
        os.environ['SNOWFLAKE_PRIVATE_KEY_PASSPHRASE'] = env_vars.get('SNOWFLAKE_PRIVATE_KEY_PASSPHRASE', '')
        
        # Set other Snowflake variables
        for key, value in env_vars.items():
            if key.startswith('SNOWFLAKE_'):
                os.environ[key] = value
        
        # Set Tenable variables
        os.environ['TENABLE_ACCESS_KEY'] = env_vars.get('TENABLE_ACCESS_KEY', '')
        os.environ['TENABLE_SECRET_KEY'] = env_vars.get('TENABLE_SECRET_KEY', '')
        
        print("✅ Environment variables set successfully")
        print(f"✅ Private key loaded from: {private_key_path}")
        print(f"✅ Snowflake user: {env_vars.get('SNOWFLAKE_USER', 'Not set')}")
        print(f"✅ Snowflake account: {env_vars.get('SNOWFLAKE_ACCOUNT', 'Not set')}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error setting up environment: {e}")
        return False

def test_snowflake_connection():
    """Test Snowflake connection"""
    try:
        import snowflake.connector
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        
        # Get private key and passphrase
        private_key_pem = os.environ.get('SNOWFLAKE_PRIVATE_KEY')
        passphrase = os.environ.get('SNOWFLAKE_PRIVATE_KEY_PASSPHRASE', '')
        
        if not private_key_pem:
            print("❌ SNOWFLAKE_PRIVATE_KEY not set")
            return False
        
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
        cs.execute("SELECT CURRENT_USER();")
        user = cs.fetchone()[0]
        print(f"✅ Snowflake connection successful! Connected as: {user}")
        
        cs.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Snowflake connection failed: {e}")
        return False

def main():
    """Main function"""
    print("🔧 Setting up environment for Tenable Data Ingestion...")
    
    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)
    
    # Setup environment
    if not setup_snowflake_env():
        sys.exit(1)
    
    # Test connection
    print("\n🧪 Testing Snowflake connection...")
    if test_snowflake_connection():
        print("\n✅ All tests passed! Environment is ready for use.")
    else:
        print("\n❌ Connection test failed. Please check your configuration.")
        sys.exit(1)

if __name__ == "__main__":
    main() 