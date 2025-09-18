#!/usr/bin/env python3
"""
Pipeline Status Checker

This script provides a quick health check of the Tenable data ingestion pipeline
by checking recent data in Snowflake and providing status summaries.
"""

import os
import sys
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List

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

class PipelineStatusChecker:
    """Check the health and status of the Tenable data ingestion pipeline"""
    
    def __init__(self):
        """Initialize with Snowflake connection parameters"""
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
            logger.info(f"🔑 First 50 chars: {private_key[:50]}...")
            logger.info(f"🔑 Last 50 chars: ...{private_key[-50:]}")
            
            # Check if this looks like a valid private key
            if len(private_key) < 100:
                logger.error(f"❌ CRITICAL: Private key is too short ({len(private_key)} chars)")
                logger.error("❌ A valid RSA private key should be 1600+ characters")
                logger.error("❌ Current key content preview:")
                logger.error(f"❌ '{private_key}'")
                logger.error("❌ Please check your SNOWFLAKE_PRIVATE_KEY variable in GitLab:")
                logger.error("❌ 1. Go to Project Settings > CI/CD > Variables")
                logger.error("❌ 2. Check SNOWFLAKE_PRIVATE_KEY value")
                logger.error("❌ 3. Should start with -----BEGIN PRIVATE KEY-----")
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
                    # Try base64 decoding
                    decoded = base64.b64decode(private_key).decode('utf-8')
                    if decoded.startswith('-----BEGIN'):
                        processed_key = decoded
                        logger.info("🔧 Successfully decoded base64 private key")
                    else:
                        logger.warning("⚠️ Base64 decode didn't produce valid PEM format")
                except Exception as e:
                    logger.debug(f"Private key is not base64 encoded: {e}")
                    logger.info("🔧 Assuming private key is in plain text format")
            
            # Final validation
            if not processed_key.startswith('-----BEGIN'):
                logger.error("❌ Private key doesn't start with -----BEGIN")
                logger.error("❌ Expected format: -----BEGIN PRIVATE KEY----- or -----BEGIN RSA PRIVATE KEY-----")
                logger.error(f"❌ Current format starts with: {processed_key[:100]}...")
                raise ValueError("Private key must be in PEM format starting with -----BEGIN")
            
            logger.info(f"🔧 Final processed key length: {len(processed_key)} chars")
            logger.info("✅ Private key format validation passed")
            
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
    
    def check_recent_data(self, days: int = 7) -> Dict[str, Any]:
        """
        Check for recent data in all tables
        
        Args:
            days: Number of days to look back (default: 7)
            
        Returns:
            Dictionary with data status for each table
        """
        tables = {
            'RAW.TENABLE_ASSET_DATA': 'LOAD_TIMESTAMP',
            'RAW.TENABLE_ASSET_DATA_CLEANED': 'data_ingestion_time',
            'RAW.TENABLE_VULN_DATA': 'LOAD_TIMESTAMP',
            'RAW.TENABLE_VULN_DATA_CLEANED': 'data_ingestion_time'
        }
        
        results = {}
        cutoff_date = datetime.now() - timedelta(days=days)
        
        for table_name, timestamp_col in tables.items():
            try:
                cursor = self.connection.cursor(DictCursor)
                
                # Check if table exists
                check_sql = f"""
                SELECT COUNT(*) as table_exists
                FROM INFORMATION_SCHEMA.TABLES 
                WHERE TABLE_SCHEMA = 'RAW' 
                AND TABLE_NAME = '{table_name.split('.')[-1]}'
                """
                
                cursor.execute(check_sql)
                exists_result = cursor.fetchone()
                
                if not exists_result or exists_result['TABLE_EXISTS'] == 0:
                    results[table_name] = {
                        'exists': False,
                        'status': 'missing'
                    }
                    continue
                
                # Get recent data stats
                stats_sql = f"""
                SELECT 
                    COUNT(*) as total_records,
                    COUNT(CASE WHEN {timestamp_col} >= DATEADD(day, -{days}, CURRENT_TIMESTAMP()) THEN 1 END) as recent_records,
                    MAX({timestamp_col}) as latest_record,
                    MIN({timestamp_col}) as oldest_record
                FROM {table_name}
                WHERE {timestamp_col} IS NOT NULL
                """
                
                cursor.execute(stats_sql)
                stats = cursor.fetchone()
                
                # Determine status
                status = 'healthy'
                if not stats['RECENT_RECORDS'] or stats['RECENT_RECORDS'] == 0:
                    status = 'stale'
                elif stats['LATEST_RECORD'] and stats['LATEST_RECORD'] < cutoff_date:
                    status = 'stale'
                
                results[table_name] = {
                    'exists': True,
                    'status': status,
                    'total_records': stats['TOTAL_RECORDS'],
                    'recent_records': stats['RECENT_RECORDS'],
                    'latest_record': stats['LATEST_RECORD'],
                    'oldest_record': stats['OLDEST_RECORD']
                }
                
            except Exception as e:
                results[table_name] = {
                    'exists': False,
                    'status': 'error',
                    'error': str(e)
                }
            finally:
                cursor.close()
        
        return results
    
    def check_daily_ingestion_health(self, days: int = 7) -> Dict[str, Any]:
        """
        Check if data is being ingested daily as expected
        
        Args:
            days: Number of days to analyze (default: 7)
            
        Returns:
            Dictionary with daily ingestion health status
        """
        try:
            cursor = self.connection.cursor(DictCursor)
            
            # Check daily ingestion pattern
            health_sql = f"""
            SELECT 
                DATE(data_ingestion_time) as ingestion_date,
                COUNT(DISTINCT asset_id) as asset_count,
                COUNT(*) as total_records
            FROM RAW.TENABLE_ASSET_DATA_CLEANED
            WHERE data_ingestion_time >= DATEADD(day, -{days}, CURRENT_TIMESTAMP())
            GROUP BY DATE(data_ingestion_time)
            ORDER BY ingestion_date DESC
            """
            
            cursor.execute(health_sql)
            daily_data = cursor.fetchall()
            
            # Analyze the pattern
            expected_days = days
            actual_days = len(daily_data)
            missing_days = expected_days - actual_days
            
            # Check for consistency
            avg_records = sum(d['TOTAL_RECORDS'] for d in daily_data) / len(daily_data) if daily_data else 0
            outliers = [d for d in daily_data if abs(d['TOTAL_RECORDS'] - avg_records) > avg_records * 0.5]
            
            return {
                'expected_days': expected_days,
                'actual_days': actual_days,
                'missing_days': missing_days,
                'daily_data': daily_data,
                'average_records_per_day': avg_records,
                'outlier_days': outliers,
                'health_score': max(0, 100 - (missing_days * 20) - (len(outliers) * 10))
            }
            
        except Exception as e:
            return {
                'error': str(e),
                'health_score': 0
            }
        finally:
            cursor.close()
    
    def get_data_freshness(self) -> Dict[str, Any]:
        """Check how fresh the latest data is"""
        try:
            cursor = self.connection.cursor(DictCursor)
            
            freshness_sql = """
            SELECT 
                'assets' as data_type,
                MAX(data_ingestion_time) as latest_ingestion,
                COUNT(*) as record_count
            FROM RAW.TENABLE_ASSET_DATA_CLEANED
            WHERE DATE(data_ingestion_time) = CURRENT_DATE()
            
            UNION ALL
            
            SELECT 
                'vulnerabilities' as data_type,  
                MAX(data_ingestion_time) as latest_ingestion,
                COUNT(*) as record_count
            FROM RAW.TENABLE_VULN_DATA_CLEANED
            WHERE DATE(data_ingestion_time) = CURRENT_DATE()
            """
            
            cursor.execute(freshness_sql)
            results = cursor.fetchall()
            
            freshness_data = {}
            for row in results:
                hours_old = None
                if row['LATEST_INGESTION']:
                    time_diff = datetime.now() - row['LATEST_INGESTION'].replace(tzinfo=None)
                    hours_old = time_diff.total_seconds() / 3600
                
                freshness_data[row['DATA_TYPE']] = {
                    'latest_ingestion': row['LATEST_INGESTION'],
                    'hours_old': hours_old,
                    'today_record_count': row['RECORD_COUNT'],
                    'status': 'fresh' if hours_old and hours_old < 25 else 'stale' if hours_old else 'no_data'
                }
            
            return freshness_data
            
        except Exception as e:
            return {'error': str(e)}
        finally:
            cursor.close()
    
    def generate_status_report(self) -> Dict[str, Any]:
        """Generate a comprehensive status report"""
        logger.info("📊 Generating pipeline status report...")
        
        report = {
            'report_time': datetime.utcnow().isoformat(),
            'overall_status': 'unknown'
        }
        
        try:
            # Check recent data
            recent_data = self.check_recent_data(7)
            report['recent_data_status'] = recent_data
            
            # Check daily ingestion health
            ingestion_health = self.check_daily_ingestion_health(7)
            report['ingestion_health'] = ingestion_health
            
            # Check data freshness
            freshness = self.get_data_freshness()
            report['data_freshness'] = freshness
            
            # Determine overall status
            healthy_tables = sum(1 for status in recent_data.values() if status.get('status') == 'healthy')
            total_tables = len(recent_data)
            health_score = ingestion_health.get('health_score', 0)
            
            if healthy_tables == total_tables and health_score > 80:
                report['overall_status'] = 'healthy'
            elif healthy_tables >= total_tables // 2 and health_score > 50:
                report['overall_status'] = 'warning'
            else:
                report['overall_status'] = 'critical'
                
        except Exception as e:
            report['error'] = str(e)
            report['overall_status'] = 'error'
        
        return report
    
    def print_status_report(self, report: Dict[str, Any]) -> None:
        """Print a formatted status report"""
        print("\n" + "="*60)
        print("🔍 TENABLE DATA INGESTION PIPELINE STATUS")
        print("="*60)
        
        # Overall Status
        status_emoji = {
            'healthy': '✅',
            'warning': '⚠️',
            'critical': '❌',
            'error': '💥',
            'unknown': '❓'
        }
        
        overall_status = report.get('overall_status', 'unknown')
        print(f"\n{status_emoji[overall_status]} Overall Status: {overall_status.upper()}")
        print(f"📅 Report Generated: {report.get('report_time', 'Unknown')}")
        
        # Recent Data Status
        if 'recent_data_status' in report:
            print(f"\n📊 TABLE STATUS (Last 7 Days)")
            print("-" * 40)
            for table, status in report['recent_data_status'].items():
                table_short = table.split('.')[-1]
                if status.get('exists'):
                    status_icon = '✅' if status['status'] == 'healthy' else '⚠️'
                    print(f"{status_icon} {table_short}: {status.get('recent_records', 0):,} recent records")
                else:
                    print(f"❌ {table_short}: Table missing or error")
        
        # Ingestion Health
        if 'ingestion_health' in report:
            health = report['ingestion_health']
            print(f"\n📈 DAILY INGESTION HEALTH")
            print("-" * 40)
            print(f"Health Score: {health.get('health_score', 0):.0f}/100")
            print(f"Days with Data: {health.get('actual_days', 0)}/{health.get('expected_days', 7)}")
            if health.get('daily_data'):
                print(f"Avg Records/Day: {health.get('average_records_per_day', 0):,.0f}")
        
        # Data Freshness
        if 'data_freshness' in report:
            print(f"\n🕐 DATA FRESHNESS (Today)")
            print("-" * 40)
            for data_type, freshness in report['data_freshness'].items():
                if 'error' not in freshness:
                    status = freshness.get('status', 'unknown')
                    hours = freshness.get('hours_old', 0)
                    count = freshness.get('today_record_count', 0)
                    
                    if status == 'fresh':
                        print(f"✅ {data_type.title()}: {count:,} records ({hours:.1f}h old)")
                    elif status == 'stale':
                        print(f"⚠️ {data_type.title()}: {count:,} records ({hours:.1f}h old)")
                    else:
                        print(f"❌ {data_type.title()}: No data today")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS")
        print("-" * 40)
        if overall_status == 'healthy':
            print("• Pipeline is running smoothly")
            print("• Continue monitoring daily")
        elif overall_status == 'warning':
            print("• Check for missing or inconsistent data")
            print("• Review recent pipeline logs")
        else:
            print("• URGENT: Pipeline needs attention")
            print("• Check GitLab CI/CD pipeline status")
            print("• Verify environment variables and credentials")
            print("• Review error logs immediately")
        
        print("\n" + "="*60)

def main():
    """Main execution function"""
    checker = None
    
    try:
        # Initialize checker
        checker = PipelineStatusChecker()
        checker.connect()
        
        # Generate and display report
        report = checker.generate_status_report()
        checker.print_status_report(report)
        
        # Exit with appropriate code
        overall_status = report.get('overall_status', 'unknown')
        if overall_status == 'healthy':
            sys.exit(0)
        elif overall_status == 'warning':
            sys.exit(1)
        else:
            sys.exit(2)
        
    except Exception as e:
        logger.error(f"❌ Status check failed: {e}")
        sys.exit(3)
        
    finally:
        if checker:
            checker.disconnect()

if __name__ == "__main__":
    main() 