#!/usr/bin/env python3
"""
Tenable Data Transformation Script

This script transforms raw Tenable asset data from the staging table
into a cleaned format, replicating the Snowflake worksheet functionality.
"""

import os
import sys
import logging
from datetime import datetime
from typing import Dict, Any, Optional
import json

try:
    import snowflake.connector
    from snowflake.connector import DictCursor
except ImportError:
    print("❌ snowflake-connector-python not installed. Run: pip install snowflake-connector-python")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class TenableDataTransformer:
    """Handles transformation of raw Tenable data to cleaned format"""
    
    def __init__(self):
        """Initialize with Snowflake connection parameters from environment"""
        # Get environment variables
        account = os.getenv('SNOWFLAKE_ACCOUNT')
        user = os.getenv('SNOWFLAKE_USER')
        authenticator = os.getenv('SNOWFLAKE_AUTHENTICATOR', 'SNOWFLAKE_JWT')
        private_key = os.getenv('SNOWFLAKE_PRIVATE_KEY')
        private_key_passphrase = os.getenv('SNOWFLAKE_PRIVATE_KEY_PASSPHRASE')
        warehouse = os.getenv('SNOWFLAKE_WAREHOUSE')
        database = os.getenv('SNOWFLAKE_DATABASE')
        schema = os.getenv('SNOWFLAKE_SCHEMA')
        role = os.getenv('SNOWFLAKE_ROLE')
        
        # Validate required environment variables for JWT auth
        required_vars = {
            'account': account,
            'user': user,
            'warehouse': warehouse,
            'database': database,
            'schema': schema,
            'role': role
        }
        
        missing_vars = [k for k, v in required_vars.items() if not v]
        if missing_vars:
            raise ValueError(f"❌ Missing environment variables: {', '.join(missing_vars)}")
        
        # Setup connection config for JWT authentication
        self.config = {
            'account': account,
            'user': user,
            'authenticator': authenticator,
            'warehouse': warehouse,
            'database': database,
            'schema': schema,
            'role': role
        }
        
        # Handle private key for JWT authentication  
        if private_key:
            import tempfile
            import base64
            
            logger.info(f"🔑 Private key provided: {len(private_key)} chars")
            
            # Check if this looks like a valid private key
            if len(private_key) < 100:
                logger.error(f"❌ CRITICAL: Private key is too short ({len(private_key)} chars)")
                logger.error("❌ A valid RSA private key should be 1600+ characters")
                logger.error(f"❌ Current key content: '{private_key}'")
                logger.error("❌ Please check your SNOWFLAKE_PRIVATE_KEY variable in GitLab")
                raise ValueError("Private key appears to be invalid or truncated")
            
            # Handle different private key formats
            processed_key = private_key
            
            # Handle escaped newlines (\\n -> actual newlines)
            if '\\n' in processed_key:
                processed_key = processed_key.replace('\\n', '\n')
                logger.info("🔧 Converted \\n to actual newlines")
            
            # If it's base64 encoded, decode it
            if not processed_key.startswith('-----BEGIN'):
                try:
                    decoded = base64.b64decode(private_key).decode('utf-8')
                    if decoded.startswith('-----BEGIN'):
                        processed_key = decoded
                        logger.info("🔧 Successfully decoded base64 private key")
                    else:
                        logger.warning("⚠️ Base64 decode didn't produce valid PEM format")
                except Exception as e:
                    logger.debug(f"Private key is not base64 encoded: {e}")
            
            # Final validation
            if not processed_key.startswith('-----BEGIN'):
                logger.error("❌ Private key doesn't start with -----BEGIN")
                logger.error("❌ Expected format: -----BEGIN PRIVATE KEY-----")
                raise ValueError("Private key must be in PEM format starting with -----BEGIN")
            
            logger.info(f"🔧 Final processed key length: {len(processed_key)} chars")
            
            # Create temporary file for private key
            key_fd, key_path = tempfile.mkstemp(suffix='.p8', text=True)
            with open(key_path, 'w') as key_file:
                key_file.write(processed_key)
            
            self.config['private_key_file'] = key_path
            if private_key_passphrase:
                self.config['private_key_file_pwd'] = private_key_passphrase
        else:
            raise ValueError("❌ SNOWFLAKE_PRIVATE_KEY must be provided for JWT authentication")
        
        self.connection = None
    
    def connect(self) -> None:
        """Establish connection to Snowflake"""
        try:
            logger.info("🔌 Connecting to Snowflake...")
            self.connection = snowflake.connector.connect(**self.config)
            logger.info("✅ Successfully connected to Snowflake")
        except Exception as e:
            logger.error(f"❌ Failed to connect to Snowflake: {e}")
            raise
    
    def disconnect(self) -> None:
        """Close Snowflake connection and cleanup temporary files"""
        if self.connection:
            self.connection.close()
            logger.info("🔌 Disconnected from Snowflake")
        
        # Clean up temporary private key file
        if hasattr(self, 'config') and 'private_key_file' in self.config:
            try:
                import os
                os.remove(self.config['private_key_file'])
                logger.debug("🗑️ Cleaned up temporary private key file")
            except Exception as e:
                logger.warning(f"⚠️ Failed to cleanup temporary private key file: {e}")
    
    def safe_extract(self, data: Dict[str, Any], path: str, index: int = 0) -> Optional[str]:
        """
        Safely extract nested values from JSON data
        
        Args:
            data: JSON data dictionary
            path: Dot-separated path (e.g., 'ipv4s.0' or 'network_id')
            index: Array index to extract (default: 0)
        
        Returns:
            Extracted value or None if not found
        """
        try:
            keys = path.split('.')
            current = data
            
            for key in keys:
                if key.isdigit():
                    # Handle array index
                    current = current[int(key)] if isinstance(current, list) and len(current) > int(key) else None
                else:
                    # Handle object key
                    current = current.get(key) if isinstance(current, dict) else None
                
                if current is None:
                    return None
            
            # If we have an array and index is specified, extract the index
            if isinstance(current, list) and len(current) > index:
                return current[index]
            
            return current
        except (KeyError, IndexError, TypeError, AttributeError):
            return None
    
    def transform_asset_data(self) -> int:
        """
        Transform raw asset data to cleaned format
        
        Returns:
            Number of records processed
        """
        logger.info("🔄 Starting asset data transformation...")
        
        # SQL to read raw data and transform it
        transform_sql = """
        INSERT INTO RAW.TENABLE_ASSET_DATA_CLEANED (
            asset_id,
            ipv4,
            hostname,
            network_id,
            network_name,
            os,
            source_tool,
            source_type,
            first_scan_time,
            last_scan_time,
            last_licensed_scan_date,
            has_agent,
            has_plugin_results,
            system_type,
            created_at,
            updated_at,
            data_ingestion_time
        )
        SELECT 
            DATA:id::STRING as asset_id,
            DATA:ipv4s[0]::STRING as ipv4,
            DATA:hostnames[0]::STRING as hostname,
            DATA:network_id::STRING as network_id,
            DATA:network_name::STRING as network_name,
            DATA:operating_systems[0]::STRING as os,
            DATA:source_tool::STRING as source_tool,
            DATA:source_type::STRING as source_type,
            DATA:first_scan_time::STRING as first_scan_time,
            DATA:last_scan_time::STRING as last_scan_time,
            DATA:last_licensed_scan_date::STRING as last_licensed_scan_date,
            DATA:has_agent::BOOLEAN as has_agent,
            DATA:has_plugin_results::BOOLEAN as has_plugin_results,
            DATA:system_types[0]::STRING as system_type,
            DATA:created_at::STRING as created_at,
            DATA:updated_at::STRING as updated_at,
            CURRENT_TIMESTAMP() as data_ingestion_time
        FROM RAW.TENABLE_ASSET_DATA
        WHERE DATA IS NOT NULL
        """
        
        try:
            cursor = self.connection.cursor()
            
            # Clear existing cleaned data for today
            clear_sql = """
            DELETE FROM RAW.TENABLE_ASSET_DATA_CLEANED 
            WHERE DATE(data_ingestion_time) = CURRENT_DATE()
            """
            cursor.execute(clear_sql)
            cleared_count = cursor.rowcount
            logger.info(f"🗑️ Cleared {cleared_count} existing records for today")
            
            # Execute transformation
            cursor.execute(transform_sql)
            processed_count = cursor.rowcount
            
            # Commit the transaction
            self.connection.commit()
            
            logger.info(f"✅ Successfully transformed {processed_count} asset records")
            return processed_count
            
        except Exception as e:
            logger.error(f"❌ Error during asset transformation: {e}")
            self.connection.rollback()
            raise
        finally:
            cursor.close()
    
    def transform_vuln_data(self) -> int:
        """
        Transform raw vulnerability data to cleaned format
        
        Returns:
            Number of records processed
        """
        logger.info("🔄 Starting vulnerability data transformation...")
        
        # Create cleaned vulnerability table if it doesn't exist
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS RAW.TENABLE_VULN_DATA_CLEANED (
            asset_id STRING,
            plugin_id STRING,
            plugin_name STRING,
            plugin_family STRING,
            severity STRING,
            port STRING,
            protocol STRING,
            first_found STRING,
            last_found STRING,
            state STRING,
            source_tool STRING,
            source_type STRING,
            data_ingestion_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP()
        )
        """
        
        # SQL to transform vulnerability data
        transform_sql = """
        INSERT INTO RAW.TENABLE_VULN_DATA_CLEANED (
            asset_id,
            plugin_id,
            plugin_name,
            plugin_family,
            severity,
            port,
            protocol,
            first_found,
            last_found,
            state,
            source_tool,
            source_type,
            data_ingestion_time
        )
        SELECT 
            DATA:asset:id::STRING as asset_id,
            DATA:plugin:id::STRING as plugin_id,
            DATA:plugin:name::STRING as plugin_name,
            DATA:plugin:family::STRING as plugin_family,
            DATA:severity::STRING as severity,
            DATA:port:port::STRING as port,
            DATA:port:protocol::STRING as protocol,
            DATA:first_found::STRING as first_found,
            DATA:last_found::STRING as last_found,
            DATA:state::STRING as state,
            DATA:source_tool::STRING as source_tool,
            DATA:source_type::STRING as source_type,
            CURRENT_TIMESTAMP() as data_ingestion_time
        FROM RAW.TENABLE_VULN_DATA
        WHERE DATA IS NOT NULL
        """
        
        try:
            cursor = self.connection.cursor()
            
            # Create table if needed
            cursor.execute(create_table_sql)
            
            # Clear existing cleaned data for today
            clear_sql = """
            DELETE FROM RAW.TENABLE_VULN_DATA_CLEANED 
            WHERE DATE(data_ingestion_time) = CURRENT_DATE()
            """
            cursor.execute(clear_sql)
            cleared_count = cursor.rowcount
            logger.info(f"🗑️ Cleared {cleared_count} existing vulnerability records for today")
            
            # Execute transformation
            cursor.execute(transform_sql)
            processed_count = cursor.rowcount
            
            # Commit the transaction
            self.connection.commit()
            
            logger.info(f"✅ Successfully transformed {processed_count} vulnerability records")
            return processed_count
            
        except Exception as e:
            logger.error(f"❌ Error during vulnerability transformation: {e}")
            self.connection.rollback()
            raise
        finally:
            cursor.close()
    
    def get_transformation_summary(self) -> Dict[str, Any]:
        """Get summary of transformation results"""
        try:
            cursor = self.connection.cursor(DictCursor)
            
            # Get asset summary
            asset_summary_sql = """
            SELECT 
                COUNT(*) as total_assets,
                COUNT(DISTINCT asset_id) as unique_assets,
                MIN(data_ingestion_time) as earliest_ingestion,
                MAX(data_ingestion_time) as latest_ingestion
            FROM RAW.TENABLE_ASSET_DATA_CLEANED
            WHERE DATE(data_ingestion_time) = CURRENT_DATE()
            """
            
            cursor.execute(asset_summary_sql)
            asset_summary = cursor.fetchone()
            
            # Get vulnerability summary if table exists
            vuln_summary = {'total_vulns': 0, 'unique_plugins': 0}
            try:
                vuln_summary_sql = """
                SELECT 
                    COUNT(*) as total_vulns,
                    COUNT(DISTINCT plugin_id) as unique_plugins
                FROM RAW.TENABLE_VULN_DATA_CLEANED
                WHERE DATE(data_ingestion_time) = CURRENT_DATE()
                """
                cursor.execute(vuln_summary_sql)
                vuln_summary = cursor.fetchone()
            except:
                pass  # Table might not exist
            
            return {
                'assets': asset_summary,
                'vulnerabilities': vuln_summary,
                'transformation_time': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            logger.error(f"❌ Error getting transformation summary: {e}")
            return {}
        finally:
            cursor.close()

def main():
    """Main execution function"""
    transformer = None
    
    try:
        # Initialize transformer
        transformer = TenableDataTransformer()
        transformer.connect()
        
        # Transform asset data
        asset_count = transformer.transform_asset_data()
        
        # Transform vulnerability data (if available)
        vuln_count = 0
        try:
            vuln_count = transformer.transform_vuln_data()
        except Exception as e:
            logger.warning(f"⚠️ Vulnerability transformation failed (this is normal if no vuln data exists): {e}")
        
        # Get and display summary
        summary = transformer.get_transformation_summary()
        
        logger.info("📊 Transformation Summary:")
        logger.info(f"   Assets processed: {asset_count}")
        logger.info(f"   Vulnerabilities processed: {vuln_count}")
        if summary.get('assets'):
            logger.info(f"   Unique assets: {summary['assets'].get('unique_assets', 'N/A')}")
        if summary.get('vulnerabilities'):
            logger.info(f"   Unique plugins: {summary['vulnerabilities'].get('unique_plugins', 'N/A')}")
        
        logger.info("✅ Data transformation completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Transformation failed: {e}")
        sys.exit(1)
        
    finally:
        if transformer:
            transformer.disconnect()

if __name__ == "__main__":
    main() 