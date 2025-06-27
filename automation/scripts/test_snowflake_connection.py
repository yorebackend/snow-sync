import os
import base64
import snowflake.connector
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization

def main():
    try:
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
        print("✅ Connected as:", cs.fetchone()[0])

    except Exception as e:
        print("❌ Connection failed:", e)
        exit(1)
    finally:
        try:
            cs.close()
            conn.close()
        except:
            pass

if __name__ == "__main__":
    main()
