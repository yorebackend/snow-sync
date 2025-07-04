#!/usr/bin/env python3
"""
Test different Snowflake account identifier formats
"""

import os
import sys
from pathlib import Path

def test_account_format(account_id, user, private_key_b64_der):
    """Test a specific account format"""
    import snowflake.connector
    
    # Try different account URL formats
    account_formats = [
        account_id,  # Original format
        f"{account_id}.snowflakecomputing.com",  # Full URL
        f"{account_id}.aws",  # AWS region format
        f"{account_id.lower()}",  # Lowercase
        f"{account_id.lower()}.aws",  # Lowercase with AWS
    ]
    
    for format in account_formats:
        try:
            print(f"🔍 Testing account format: {format}")
            conn = snowflake.connector.connect(
                user=user,
                account=format,
                private_key=private_key_b64_der
            )
            cs = conn.cursor()
            cs.execute("SELECT CURRENT_USER();")
            user_result = cs.fetchone()[0]
            print(f"✅ SUCCESS! Account format: {format}")
            print(f"✅ Connected as: {user_result}")
            cs.close()
            conn.close()
            return format
        except Exception as e:
            print(f"❌ Failed: {e}")
            continue
    
    return None

def main():
    """Main function"""
    print("🔧 Testing Snowflake account identifier formats...")
    
    # Change to project root
    project_root = Path(__file__).parent.parent.parent
    os.chdir(project_root)
    
    # Load environment
    env_file = Path("tenable-go/.env")
    if not env_file.exists():
        print("❌ .env file not found")
        return
    
    # Read .env file
    env_vars = {}
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                key, value = line.split('=', 1)
                env_vars[key] = value
    
    # Read private key
    private_key_path = Path("tenable-go/avasec_key.p8")
    if not private_key_path.exists():
        print("❌ Private key file not found")
        return
    
    try:
        import base64
        from cryptography.hazmat.primitives.serialization import load_pem_private_key
        from cryptography.hazmat.primitives import serialization
        
        with open(private_key_path, 'r') as f:
            private_key_pem = f.read()
        
        passphrase = env_vars.get('SNOWFLAKE_PRIVATE_KEY_PASSPHRASE', '')
        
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
        
        # Test account formats
        account_id = env_vars.get('SNOWFLAKE_ACCOUNT', '')
        user = env_vars.get('SNOWFLAKE_USER', '')
        
        if not account_id or not user:
            print("❌ Missing SNOWFLAKE_ACCOUNT or SNOWFLAKE_USER")
            return
        
        print(f"🔍 Testing account: {account_id}")
        print(f"🔍 User: {user}")
        print()
        
        working_format = test_account_format(account_id, user, private_key_b64_der)
        
        if working_format:
            print(f"\n✅ Found working account format: {working_format}")
            print(f"📝 Update your .env file with: SNOWFLAKE_ACCOUNT={working_format}")
        else:
            print("\n❌ No working account format found")
            print("💡 Common Snowflake account formats:")
            print("   - For AWS: <account>.aws")
            print("   - For Azure: <account>.azure")
            print("   - For GCP: <account>.gcp")
            print("   - For other regions: <account>.<region>")
            
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    main() 