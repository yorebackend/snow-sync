#!/usr/bin/env python3
"""
Tenable Data Cleanup Script

This script cleans up old data from Snowflake tables to maintain optimal performance
and manage storage costs. It removes data older than a configurable retention period.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any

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

class TenableDataCleaner:
    """Handles cleanup of old Tenable data in Snowflake"""
    
    def __init__(self, retention_days: int = 90):
        """
        Initialize with Snowflake connection parameters and retention policy
        
        Args:
            retention_days: Number of days to retain data (default: 90)
        """
        self.retention_days = retention_days
        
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
        
        # Tables to clean up
        self.tables_to_clean = [
            'RAW.TENABLE_ASSET_DATA',
            'RAW.TENABLE_ASSET_DATA_CLEANED',
            'RAW.TENABLE_VULN_DATA',
            'RAW.TENABLE_VULN_DATA_CLEANED'
        ]
    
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
    
    def get_table_stats(self, table_name: str) -> Dict[str, Any]:
        """
        Get statistics for a table before cleanup
        
        Args:
            table_name: Name of the table to analyze
            
        Returns:
            Dictionary with table statistics
        """
        try:
            cursor = self.connection.cursor(DictCursor)
            
            # Check if table exists
            check_table_sql = f"""
            SELECT COUNT(*) as table_exists
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = 'RAW' 
            AND TABLE_NAME = '{table_name.split('.')[-1]}'
            """
            
            cursor.execute(check_table_sql)
            result = cursor.fetchone()
            
            if not result or result['TABLE_EXISTS'] == 0:
                return {'exists': False}
            
            # Get table statistics
            stats_sql = f"""
            SELECT 
                COUNT(*) as total_records,
                MIN(data_ingestion_time) as oldest_record,
                MAX(data_ingestion_time) as newest_record,
                COUNT(CASE WHEN data_ingestion_time < DATEADD(day, -{self.retention_days}, CURRENT_TIMESTAMP()) THEN 1 END) as old_records
            FROM {table_name}
            WHERE data_ingestion_time IS NOT NULL
            """
            
            cursor.execute(stats_sql)
            stats = cursor.fetchone()
            
            return {
                'exists': True,
                'total_records': stats['TOTAL_RECORDS'] or 0,
                'oldest_record': stats['OLDEST_RECORD'],
                'newest_record': stats['NEWEST_RECORD'],
                'old_records': stats['OLD_RECORDS'] or 0
            }
            
        except Exception as e:
            logger.warning(f"⚠️ Could not get stats for {table_name}: {e}")
            return {'exists': False}
        finally:
            cursor.close()
    
    def cleanup_table(self, table_name: str) -> int:
        """
        Clean up old records from a specific table
        
        Args:
            table_name: Name of the table to clean
            
        Returns:
            Number of records deleted
        """
        try:
            cursor = self.connection.cursor()
            
            # Delete old records
            cleanup_sql = f"""
            DELETE FROM {table_name}
            WHERE data_ingestion_time < DATEADD(day, -{self.retention_days}, CURRENT_TIMESTAMP())
            """
            
            cursor.execute(cleanup_sql)
            deleted_count = cursor.rowcount
            
            # Commit the transaction
            self.connection.commit()
            
            logger.info(f"🗑️ Deleted {deleted_count} old records from {table_name}")
            return deleted_count
            
        except Exception as e:
            logger.error(f"❌ Error cleaning up {table_name}: {e}")
            self.connection.rollback()
            raise
        finally:
            cursor.close()
    
    def cleanup_all_tables(self) -> Dict[str, int]:
        """
        Clean up all configured tables
        
        Returns:
            Dictionary with cleanup results for each table
        """
        results = {}
        cutoff_date = datetime.now() - timedelta(days=self.retention_days)
        
        logger.info(f"🧹 Starting cleanup of data older than {cutoff_date.strftime('%Y-%m-%d')} ({self.retention_days} days)")
        
        for table_name in self.tables_to_clean:
            try:
                # Get pre-cleanup stats
                stats = self.get_table_stats(table_name)
                
                if not stats.get('exists'):
                    logger.info(f"⏭️ Skipping {table_name} (table doesn't exist)")
                    results[table_name] = {'deleted': 0, 'status': 'skipped'}
                    continue
                
                logger.info(f"📊 {table_name} before cleanup:")
                logger.info(f"   Total records: {stats['total_records']}")
                logger.info(f"   Records to delete: {stats['old_records']}")
                
                if stats['old_records'] == 0:
                    logger.info(f"✅ {table_name} - No old records to delete")
                    results[table_name] = {'deleted': 0, 'status': 'no_old_data'}
                    continue
                
                # Perform cleanup
                deleted_count = self.cleanup_table(table_name)
                results[table_name] = {'deleted': deleted_count, 'status': 'cleaned'}
                
            except Exception as e:
                logger.error(f"❌ Failed to cleanup {table_name}: {e}")
                results[table_name] = {'deleted': 0, 'status': 'error', 'error': str(e)}
        
        return results
    
    def optimize_tables(self) -> None:
        """Run table optimization after cleanup"""
        logger.info("🔧 Running table optimization...")
        
        for table_name in self.tables_to_clean:
            try:
                cursor = self.connection.cursor()
                
                # Check if table exists before optimizing
                stats = self.get_table_stats(table_name)
                if not stats.get('exists'):
                    continue
                
                # Run ANALYZE TABLE (if supported) or similar optimization
                # Note: Snowflake automatically optimizes, but we can gather statistics
                analyze_sql = f"SELECT SYSTEM$CLUSTERING_INFORMATION('{table_name}')"
                
                try:
                    cursor.execute(analyze_sql)
                    logger.info(f"📈 Analyzed table {table_name}")
                except:
                    # Some tables might not support this
                    pass
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not optimize {table_name}: {e}")
            finally:
                cursor.close()
    
    def get_cleanup_summary(self, results: Dict[str, Dict]) -> Dict[str, Any]:
        """
        Generate a summary of cleanup operations
        
        Args:
            results: Results from cleanup_all_tables()
            
        Returns:
            Summary dictionary
        """
        total_deleted = sum(r.get('deleted', 0) for r in results.values())
        tables_cleaned = sum(1 for r in results.values() if r.get('status') == 'cleaned')
        tables_skipped = sum(1 for r in results.values() if r.get('status') == 'skipped')
        tables_with_errors = sum(1 for r in results.values() if r.get('status') == 'error')
        tables_no_old_data = sum(1 for r in results.values() if r.get('status') == 'no_old_data')
        
        return {
            'cleanup_date': datetime.utcnow().isoformat(),
            'retention_days': self.retention_days,
            'total_records_deleted': total_deleted,
            'tables_processed': len(results),
            'tables_cleaned': tables_cleaned,
            'tables_skipped': tables_skipped,
            'tables_with_errors': tables_with_errors,
            'tables_no_old_data': tables_no_old_data,
            'detailed_results': results
        }

def main():
    """Main execution function"""
    # Get retention period from environment or use default
    retention_days = int(os.getenv('DATA_RETENTION_DAYS', '90'))
    
    cleaner = None
    
    try:
        # Initialize cleaner
        cleaner = TenableDataCleaner(retention_days=retention_days)
        cleaner.connect()
        
        # Perform cleanup
        results = cleaner.cleanup_all_tables()
        
        # Optimize tables after cleanup
        cleaner.optimize_tables()
        
        # Generate and display summary
        summary = cleaner.get_cleanup_summary(results)
        
        logger.info("📊 Cleanup Summary:")
        logger.info(f"   Retention period: {summary['retention_days']} days")
        logger.info(f"   Total records deleted: {summary['total_records_deleted']}")
        logger.info(f"   Tables processed: {summary['tables_processed']}")
        logger.info(f"   Tables cleaned: {summary['tables_cleaned']}")
        logger.info(f"   Tables with no old data: {summary['tables_no_old_data']}")
        logger.info(f"   Tables skipped: {summary['tables_skipped']}")
        
        if summary['tables_with_errors'] > 0:
            logger.warning(f"   Tables with errors: {summary['tables_with_errors']}")
            for table, result in summary['detailed_results'].items():
                if result.get('status') == 'error':
                    logger.error(f"     {table}: {result.get('error', 'Unknown error')}")
        
        logger.info("✅ Data cleanup completed!")
        
    except Exception as e:
        logger.error(f"❌ Cleanup failed: {e}")
        sys.exit(1)
        
    finally:
        if cleaner:
            cleaner.disconnect()

if __name__ == "__main__":
    main() 