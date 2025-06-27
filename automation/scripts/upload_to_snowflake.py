import os
import base64
import glob
import snowflake.connector
from cryptography.hazmat.primitives.serialization import load_pem_private_key
from cryptography.hazmat.primitives import serialization

def connect_to_snowflake():
    # Get plain-text passphrase (not base64)
    passphrase = os.getenv("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE", "")

    # Get raw PEM key
    pem = os.getenv("SNOWFLAKE_PRIVATE_KEY")
    if not pem:
        raise ValueError("SNOWFLAKE_PRIVATE_KEY is missing.")

    # Decrypt PEM to DER
    key = load_pem_private_key(
        pem.encode(),
        password=passphrase.encode() if passphrase else None
    )
    der = key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    # Connect to Snowflake
    return snowflake.connector.connect(
        user=os.environ["SNOWFLAKE_USER"],
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        private_key=base64.b64encode(der).decode()
    )

def upload_file(cs, file_path, stage, table):
    filename = os.path.basename(file_path)
    put_cmd = f"PUT file://{file_path} @{stage} AUTO_COMPRESS=TRUE OVERWRITE=TRUE"
    copy_cmd = f"COPY INTO {table} FROM @{stage}/{filename}.gz FILE_FORMAT=(TYPE=JSON) ON_ERROR='CONTINUE'"

    print(f"🔼 Uploading: {put_cmd}")
    cs.execute(put_cmd)
    print(f"📥 Loading: {copy_cmd}")
    cs.execute(copy_cmd)

def main():
    stage = "TENABLE_ASSET_STAGE"
    table = "TENABLE_ASSET_DATA"
    files = glob.glob("data/*.ndjson")

    if not files:
        print("⚠️ No .ndjson files found to upload.")
        return

    try:
        conn = connect_to_snowflake()
        cs = conn.cursor()
        
        # Explicitly set warehouse, database, and schema
        warehouse = os.environ["SNOWFLAKE_WAREHOUSE"]
        database = os.environ["SNOWFLAKE_DATABASE"]
        schema = os.environ["SNOWFLAKE_SCHEMA"]
        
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
        
        for file_path in files:
            upload_file(cs, file_path, stage, table)
        print("✅ All files uploaded and loaded successfully.")
    except Exception as e:
        print("❌ Upload failed:", e)
        exit(1)
    finally:
        try:
            cs.close()
            conn.close()
        except:
            pass

if __name__ == "__main__":
    main()
