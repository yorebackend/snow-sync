import os
import base64
import snowflake.connector
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization

def main():
    try:
        # Get plain-text passphrase (not base64 anymore)
        passphrase_var = 'SNOWFLAKE_PRIVATE_KEY_PASSPHRASE'
        if passphrase_var in os.environ:
            passphrase = os.environ[passphrase_var]
            # passphrase = base64.b64decode(passphrase_b64).decode('utf-8')  # ❌ unnecessary
        else:
            passphrase = ''

        # Get raw PEM private key (not base64-encoded)
        private_key_var = 'SNOWFLAKE_PRIVATE_KEY'
        if private_key_var in os.environ:
            private_key_pem = os.environ[private_key_var]
            # private_key_pem = base64.b64decode(private_key_b64).decode('utf-8')  # ❌ unnecessary
        else:
            raise ValueError('SNOWFLAKE_PRIVATE_KEY environment variable is required')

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

        # Connect to Snowflake using decrypted key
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
